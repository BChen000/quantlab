from __future__ import annotations

import io
import re
import sqlite3
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from .canon import canonical_json, sha256_bytes, sha256_text, utc_now
from .db import log_event, next_id
from .intake import (
    MAX_FILE_BYTES,
    IntakeError,
    _archive,
    clean_text,
    parse_untrusted_json,
    schema_problems,
    settled,
)
from .paths import Paths

MAX_ARCHIVE_BYTES = 50_000_000
MAX_ARCHIVE_FILES = 500
KEPT_TYPES = (".json", ".md", ".txt", ".csv", ".py", ".html", ".log")
SEVERITIES = {
    "critical": "blocker",
    "high": "major",
    "medium": "minor",
    "moderate": "minor",
    "low": "note",
    "info": "note",
    "informational": "note",
}
VERDICTS = {
    "approved": "approve",
    "accept": "approve",
    "accepted": "approve",
    "pass": "approve",
    "changes_requested": "request_changes",
    "needs_changes": "request_changes",
    "revise": "request_changes",
    "rejected": "reject",
    "fail": "reject",
}


def _word(value: Any) -> Any:
    return re.sub(r"[\s-]+", "_", value.strip().lower()) if isinstance(value, str) else value


def normalise_review(payload: Any) -> tuple[dict[str, Any], list[str]]:
    if not isinstance(payload, dict):
        raise IntakeError("A review must be one JSON object.")
    changes: list[str] = []
    out = dict(payload)
    schema_keys = {
        "schema_version", "reviewer", "run_id", "result_sha256", "verdict", "reproduced",
        "reproduction_method", "summary", "findings",
    }
    finding_keys = {"severity", "category", "location", "statement", "evidence"}
    categories = {
        "lookahead", "data", "costs", "statistics", "code", "interpretation", "reproducibility", "other",
    }
    for key in [k for k in out if k not in schema_keys]:
        out.pop(key)
        changes.append(f"kept but not used: {key}")
    if isinstance(out.get("reviewer"), str):
        out["reviewer"] = _word(out["reviewer"])
    if isinstance(out.get("result_sha256"), str):
        out["result_sha256"] = out["result_sha256"].strip().lower().removeprefix("sha256:")
    verdict = _word(out.get("verdict"))
    if verdict != out.get("verdict") or verdict in VERDICTS:
        out["verdict"] = VERDICTS.get(verdict, verdict)
        changes.append(f"verdict read as {out['verdict']}")
    if isinstance(out.get("findings"), list):
        cleaned = []
        for number, item in enumerate(out["findings"], start=1):
            if not isinstance(item, dict):
                cleaned.append(item)
                continue
            entry = {k: v for k, v in item.items() if k in finding_keys}
            extra = sorted(set(item) - finding_keys)
            if extra:
                changes.append(f"finding {number}, kept but not used: {', '.join(extra)}")
            level = _word(entry.get("severity"))
            entry["severity"] = SEVERITIES.get(level, level)
            if entry["severity"] != item.get("severity"):
                changes.append(f"finding {number} severity read as {entry['severity']}")
            kind = _word(entry.get("category"))
            entry["category"] = kind if kind in categories else "other"
            if entry["category"] != item.get("category"):
                changes.append(f"finding {number} category read as {entry['category']}")
            cleaned.append(entry)
        out["findings"] = cleaned
    return out, changes


def import_review(con: sqlite3.Connection, raw: bytes, name: str) -> dict[str, Any]:
    original = parse_untrusted_json(raw)
    payload, changes = normalise_review(original)
    problems = schema_problems("review", payload)
    if problems:
        raise IntakeError("; ".join(problems))
    run = con.execute("SELECT result_sha256 FROM runs WHERE id = ?", (payload["run_id"],)).fetchone()
    if run is None:
        raise IntakeError(f"There is no run {payload['run_id']}.")
    if run["result_sha256"] != payload["result_sha256"]:
        raise IntakeError(
            f"The review names result {payload['result_sha256'][:12]}, but {payload['run_id']} "
            f"has result {(run['result_sha256'] or 'none')[:12]}."
        )
    body = canonical_json(original)
    digest = sha256_text(body)
    outcome = {"file": name, "accepted": True, "run": payload["run_id"], "verdict": payload["verdict"], "changes": changes}
    if con.execute("SELECT 1 FROM reviews WHERE payload_sha256 = ?", (digest,)).fetchone():
        return {**outcome, "new": False, "findings": 0}
    now = utc_now()
    con.execute(
        "INSERT INTO reviews (run_id, reviewer, verdict, reproduced, payload_json, payload_sha256, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (payload["run_id"], payload["reviewer"], payload["verdict"], int(payload["reproduced"]), body, digest, now),
    )
    review_id = con.execute("SELECT id FROM reviews WHERE payload_sha256 = ?", (digest,)).fetchone()["id"]
    for position, item in enumerate(payload["findings"], start=1):
        con.execute(
            "INSERT INTO findings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                next_id(con, "findings", "F"),
                review_id,
                position,
                item["severity"],
                item["category"],
                item.get("location"),
                item["statement"],
                item["evidence"],
                now,
            ),
        )
    log_event(con, "review_added", payload["run_id"], {"sha256": digest, "findings": len(payload["findings"])})
    con.commit()
    return {**outcome, "new": True, "findings": len(payload["findings"])}


def _looks_like_review(raw: bytes) -> bool:
    try:
        payload = parse_untrusted_json(raw)
    except IntakeError:
        return False
    return isinstance(payload, dict) and "run_id" in payload and ("verdict" in payload or "findings" in payload)


def _safe_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    members = [m for m in archive.infolist() if not m.is_dir()]
    if len(members) > MAX_ARCHIVE_FILES or sum(m.file_size for m in members) > MAX_ARCHIVE_BYTES:
        raise IntakeError("The archive is too large.")
    safe = []
    for member in members:
        path = PurePosixPath(member.filename.replace("\\", "/"))
        link = (member.external_attr >> 16) & 0o170000 == 0o120000
        if path.is_absolute() or ".." in path.parts or link or member.flag_bits & 1:
            raise IntakeError(f"The archive has an unsafe entry: {member.filename[:80]}")
        if path.parts[0] == "__MACOSX" or path.name.startswith("."):
            continue
        safe.append(member)
    return safe


def import_archive(con: sqlite3.Connection, paths: Paths, path: Path) -> list[dict[str, Any]]:
    if path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise IntakeError("The archive is too large.")
    raw = path.read_bytes()
    digest = sha256_bytes(raw)
    outcomes: list[dict[str, Any]] = []
    contents = []
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files = {m.filename: archive.read(m) for m in _safe_members(archive) if m.file_size <= MAX_FILE_BYTES}
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise IntakeError(f"Not a readable zip file: {error}") from error
    folder = paths.audits / digest[:12]
    folder.mkdir(parents=True, exist_ok=True)
    for name, body in sorted(files.items()):
        kept = Path(name).suffix.lower() in KEPT_TYPES
        if kept:
            target = folder / Path(*PurePosixPath(name.replace("\\", "/")).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        entry: dict[str, Any] = {"name": clean_text(name), "sha256": sha256_bytes(body), "bytes": len(body), "kept": kept}
        if name.lower().endswith(".json") and _looks_like_review(body):
            try:
                outcome = import_review(con, body, name)
            except IntakeError as error:
                con.rollback()
                outcome = {"file": name, "accepted": False, "problem": str(error)}
            entry["review"] = "imported" if outcome["accepted"] else outcome["problem"]
            outcomes.append(outcome)
        contents.append(entry)
    if con.execute("SELECT 1 FROM audits WHERE sha256 = ?", (digest,)).fetchone() is None:
        con.execute(
            "INSERT INTO audits (file_name, sha256, contents_json, created_at) VALUES (?, ?, ?, ?)",
            (path.name, digest, canonical_json(contents), utc_now()),
        )
        log_event(con, "audit_received", digest[:12], {"file": path.name, "sha256": digest})
        con.commit()
    if not outcomes:
        outcomes.append({"file": path.name, "accepted": False, "problem": "no review JSON inside; the other files were kept"})
    return outcomes


def ingest_reviews(
    con: sqlite3.Connection, paths: Paths, only_settled: bool = False
) -> list[dict[str, Any]]:
    outcomes = []
    for path in sorted(p for p in paths.reviews.iterdir() if p.suffix.lower() in (".json", ".zip")):
        if path.is_symlink() or not path.is_file() or (only_settled and not settled(path)):
            continue
        try:
            if path.suffix.lower() == ".zip":
                found = import_archive(con, paths, path)
            else:
                if path.stat().st_size > MAX_FILE_BYTES:
                    raise IntakeError(f"The file is larger than {MAX_FILE_BYTES} bytes.")
                found = [import_review(con, path.read_bytes(), path.name)]
        except IntakeError as error:
            con.rollback()
            found = [{"file": path.name, "accepted": False, "problem": str(error)}]
        good = any(f["accepted"] for f in found)
        moved = _archive(path, paths.reviews / ("accepted" if good else "rejected"))
        failures = [f"{f['file']}: {f['problem']}" for f in found if not f["accepted"]]
        if failures:
            moved.with_name(moved.name + ".reason.txt").write_text("\n".join(failures) + "\n", encoding="utf-8")
        outcomes.extend(found)
    return outcomes


def list_findings(con: sqlite3.Connection) -> list[dict[str, Any]]:
    out = []
    for row in con.execute(
        "SELECT f.*, v.run_id, v.reviewer FROM findings f JOIN reviews v ON v.id = f.review_id ORDER BY f.id"
    ):
        answer = con.execute(
            "SELECT * FROM finding_responses WHERE finding_id = ? ORDER BY id DESC LIMIT 1", (row["id"],)
        ).fetchone()
        out.append(
            {
                **{k: row[k] for k in ("id", "run_id", "reviewer", "severity", "category", "location", "statement", "evidence")},
                "decision": answer["decision"] if answer else "open",
                "response": answer["response"] if answer else None,
                "git_commit": answer["git_commit"] if answer else None,
            }
        )
    return out


def respond(
    con: sqlite3.Connection, finding_id: str, decision: str, response: str, commit: str | None = None
) -> None:
    if con.execute("SELECT 1 FROM findings WHERE id = ?", (finding_id,)).fetchone() is None:
        raise IntakeError(f"There is no finding {finding_id}.")
    if decision not in ("fixed", "accepted", "disputed", "deferred"):
        raise IntakeError("The decision must be fixed, accepted, disputed or deferred.")
    if len(response.strip()) < 5:
        raise IntakeError("Explain the decision.")
    con.execute(
        "INSERT INTO finding_responses (finding_id, decision, response, git_commit, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (finding_id, decision, clean_text(response), commit, utc_now()),
    )
    log_event(con, "finding_answered", finding_id, {"decision": decision})
    con.commit()


def respond_from_file(con: sqlite3.Connection, answers: Any, skip_missing: bool = False) -> int:
    if not isinstance(answers, list):
        raise IntakeError("The answers file must hold a list.")
    added = 0
    for answer in answers:
        row = con.execute(
            "SELECT f.id FROM findings f JOIN reviews v ON v.id = f.review_id "
            "WHERE v.payload_sha256 = ? AND f.position = ?",
            (answer["review_sha256"], answer["position"]),
        ).fetchone()
        if row is None and skip_missing:
            continue
        if row is None:
            raise IntakeError(f"Finding {answer['position']} of review {answer['review_sha256'][:12]} is not here.")
        known = con.execute(
            "SELECT 1 FROM finding_responses WHERE finding_id = ? AND decision = ? AND response = ?",
            (row["id"], answer["decision"], clean_text(answer["response"])),
        ).fetchone()
        if known is None:
            respond(con, row["id"], answer["decision"], answer["response"], answer.get("git_commit"))
            added += 1
    return added


def runs_waiting_for_review(con: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in con.execute(
            "SELECT r.id, r.experiment_id, e.name, r.finished_at FROM runs r "
            "JOIN experiments e ON e.id = r.experiment_id WHERE r.status = 'completed' "
            "AND r.rowid = (SELECT MAX(r2.rowid) FROM runs r2 WHERE r2.experiment_id = r.experiment_id "
            "AND r2.status = 'completed') AND NOT EXISTS (SELECT 1 FROM reviews v WHERE v.run_id = r.id) "
            "ORDER BY r.rowid"
        )
    ]


