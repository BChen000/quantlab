from __future__ import annotations

import json
import re
import shutil
import time
import sqlite3
import unicodedata
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .canon import canonical_json, sha256_text, utc_now
from .db import log_event, next_id
from .paths import Paths

MAX_FILE_BYTES = 5_000_000
MAX_DEPTH = 12
DEFAULT_AGENT = "openai-dot"
BATCH_FILES = (".json", ".jsonl", ".md", ".txt")
SETTLE_SECONDS = 2.0
UNAVAILABLE_DATA = {
    "intraday_prices": "minute history is free only for Bitcoin",
    "order_book": "order book history is not free",
    "options": "options history is not free",
    "fundamentals": "point-in-time fundamentals are not free",
    "news": "timestamped news history is not free",
    "social_media": "timestamped social media history is not free",
    "index_membership_history": "point-in-time index membership is not loaded",
}
SLOW_BARS = ("daily", "weekly", "monthly", "unspecified")
SUSPICIOUS = re.compile(
    r"(ignore|disregard)\s+(all|any|the|previous|prior)|system prompt|developer message|"
    r"<\s*script|javascript:|rm\s+-rf|curl\s+http|wget\s+http|powershell|"
    r"api[ _-]?key|private key|seed phrase|you are (now|chatgpt|claude|codex)|"
    r"(run|execute) (this|the following) (code|command|script)",
    re.IGNORECASE,
)


class IntakeError(ValueError):
    pass


def load_schema(name: str) -> dict[str, Any]:
    text = resources.files("quantlab").joinpath("schemas", f"{name}.schema.json").read_text("utf-8")
    return json.loads(text)


def schema_problems(name: str, payload: Any, limit: int = 12) -> list[str]:
    found = sorted(Draft202012Validator(load_schema(name)).iter_errors(payload), key=lambda e: list(map(str, e.path)))
    return [f"{'/'.join(map(str, e.path)) or 'top level'}: {e.message[:240]}" for e in found[:limit]]


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    kept = [c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co")]
    return "".join(kept).strip()


def clean(value: Any, depth: int = 0) -> Any:
    if depth > MAX_DEPTH:
        raise IntakeError("The file is nested too deeply.")
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, list):
        return [clean(v, depth + 1) for v in value]
    if isinstance(value, dict):
        return {clean_text(k): clean(v, depth + 1) for k, v in value.items()}
    return value


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise IntakeError(f"The key {key!r} appears twice in one object.")
        out[key] = value
    return out


def _no_constants(name: str) -> None:
    raise IntakeError(f"{name} is not allowed; use null.")


def parse_untrusted_json(raw: bytes) -> Any:
    if len(raw) > MAX_FILE_BYTES:
        raise IntakeError(f"The file is larger than {MAX_FILE_BYTES} bytes.")
    try:
        text = raw.decode("utf-8-sig")
        payload = json.loads(
            text, object_pairs_hook=_no_duplicate_keys, parse_constant=_no_constants
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise IntakeError(f"Not valid UTF-8 JSON: {error}") from error
    return clean(payload)


def read_untrusted_json(path: Path) -> Any:
    if path.stat().st_size > MAX_FILE_BYTES:
        raise IntakeError(f"The file is larger than {MAX_FILE_BYTES} bytes.")
    return parse_untrusted_json(path.read_bytes())


def read_batch(path: Path) -> Any:
    if path.stat().st_size > MAX_FILE_BYTES:
        raise IntakeError(f"The file is larger than {MAX_FILE_BYTES} bytes.")
    raw = path.read_bytes()
    kind = path.suffix.lower()
    if kind == ".jsonl":
        items = [parse_untrusted_json(line) for line in raw.splitlines() if line.strip()]
        payload: Any = items
    else:
        fences = re.findall(rb"```(?:json)?[^\S\n]*\n(.*?)\n[^\S\n]*```", raw, re.DOTALL)
        if len(fences) > 1:
            raise IntakeError("The file has more than one code block. Send one JSON object.")
        payload = parse_untrusted_json(fences[0] if fences else raw)
    if isinstance(payload, list):
        payload = {"schema_version": "1.1", "submitted_by": DEFAULT_AGENT, "hypotheses": payload}
    return payload


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _similarity(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    return len(a & b) / len(a | b) if a | b else 0.0


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    return []


def _flags(item: dict[str, Any]) -> list[str]:
    flags = []
    if any(SUSPICIOUS.search(text) for text in _strings(item)):
        flags.append("suspicious_text")
    if "mechanism" not in item:
        flags.append("no_mechanism")
    if not any("published_at" in s for s in item["sources"]) and "first_public_date" not in item:
        flags.append("no_dated_source")
    if any(not p["stated_by_source"] for p in item["signal"]["parameters"]):
        flags.append("parameters_guessed")
    if item.get("claimed_performance", {}).get("after_costs") is not True:
        flags.append("claims_not_after_costs")
    return flags


def _first_public(item: dict[str, Any]) -> str | None:
    dates = [s["published_at"] for s in item["sources"] if "published_at" in s]
    if "first_public_date" in item:
        dates.append(item["first_public_date"])
    return min(dates) if dates else None


def _could_be_bitcoin(item: dict[str, Any]) -> bool:
    symbols = item["universe"]["symbols"]
    if symbols:
        return all(s.upper().startswith(("BTC", "XBT")) for s in symbols)
    return item["universe"]["kind"] == "unspecified" and item["asset_class"] in ("crypto", "other")


def _triage(item: dict[str, Any], flags: list[str]) -> tuple[str, str | None]:
    if "suspicious_text" in flags:
        return "blocked", "contains text aimed at an AI or a command; a person must read it first"
    if item["universe"]["kind"] == "todays_stock_list":
        return "blocked", "a list of today's stocks has survivorship bias"
    unspecified = item["universe"]["kind"] == "unspecified"
    missing = {n: UNAVAILABLE_DATA[n] for n in item["data_needed"] if n in UNAVAILABLE_DATA}
    notes = []
    if "intraday_prices" in missing:
        if item["bar_frequency"] in SLOW_BARS and "daily_prices" in item["data_needed"]:
            missing.pop("intraday_prices")
            notes.append("the exact rule needs minute prices, which are free only for Bitcoin; daily prices can test a version of it")
        elif _could_be_bitcoin(item):
            missing.pop("intraday_prices")
            notes.append("minute history is free only for Bitcoin, so the test has to use Bitcoin")
    if unspecified:
        notes.insert(0, "no universe given")
    if missing:
        return "blocked", "; ".join(list(missing.values()) + notes)
    return "needs_formulation", "; ".join(notes) or "no strategy in the code is linked yet"


def _find_duplicate(con: sqlite3.Connection, item: dict[str, Any]) -> tuple[str, float] | None:
    text = item["claim"] + " " + item["signal"]["definition"]
    best: tuple[str, float] | None = None
    for row in con.execute(
        "SELECT id, payload_json FROM hypotheses WHERE family = ? AND duplicate_of IS NULL",
        (item["family"],),
    ):
        other = json.loads(row["payload_json"])
        if sorted(other["universe"]["symbols"]) != sorted(item["universe"]["symbols"]):
            continue
        score = _similarity(text, other["claim"] + " " + other["signal"]["definition"])
        if score >= 0.8 and (best is None or score > best[1]):
            best = (row["id"], score)
    return best


def _item_problems(item: Any) -> list[str]:
    schema = load_schema("hypothesis_batch")
    rule = {**schema["$defs"]["hypothesis"], "$defs": schema["$defs"]}
    found = sorted(Draft202012Validator(rule).iter_errors(item), key=lambda e: list(map(str, e.path)))
    return [f"{'/'.join(map(str, e.path)) or 'idea'}: {e.message[:240]}" for e in found[:8]]


def _envelope_problems(batch: Any) -> list[str]:
    schema = load_schema("hypothesis_batch")
    schema["properties"]["hypotheses"] = {"type": "array", "minItems": 1, "maxItems": 200}
    return [
        f"{'/'.join(map(str, e.path)) or 'top level'}: {e.message[:240]}"
        for e in Draft202012Validator(schema).iter_errors(batch)
    ][:8]


def _add_sources(con: sqlite3.Connection, hypothesis_id: str, sources: list[dict[str, Any]], now: str) -> None:
    linked = set()
    for source in sources:
        row = con.execute("SELECT id FROM sources WHERE url = ?", (source["url"],)).fetchone()
        if row is None:
            con.execute(
                "INSERT INTO sources (url, kind, title, author, published_at, accessed_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    source["url"],
                    source["kind"],
                    source["title"],
                    source.get("author"),
                    source.get("published_at"),
                    source.get("accessed_at"),
                    now,
                ),
            )
            row = con.execute("SELECT id FROM sources WHERE url = ?", (source["url"],)).fetchone()
        if row["id"] not in linked:
            linked.add(row["id"])
            con.execute(
                "INSERT INTO hypothesis_sources VALUES (?, ?, ?, ?)",
                (hypothesis_id, row["id"], source.get("locator"), source.get("summary")),
            )


def _add_idea(con: sqlite3.Connection, author: str, item: dict[str, Any], now: str) -> dict[str, Any]:
    body = canonical_json(item)
    digest = sha256_text(body)
    flags = _flags(item)
    status, reason = _triage(item, flags)
    duplicate = _find_duplicate(con, item)
    if duplicate and "suspicious_text" not in flags:
        status, reason = "duplicate", f"{duplicate[1]:.0%} word overlap with {duplicate[0]}"
    new_id = next_id(con, "hypotheses", "H")
    con.execute(
        "INSERT INTO hypotheses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            new_id,
            author,
            item["external_id"],
            item["title"],
            item["claim"],
            item["family"],
            item["universe"]["kind"],
            _first_public(item),
            status,
            reason,
            duplicate[0] if duplicate else None,
            canonical_json(flags),
            body,
            digest,
            now,
        ),
    )
    con.execute(
        "INSERT INTO formulations (hypothesis_id, version, definition, parameters_json, "
        "strategy_key, created_at) VALUES (?, 1, ?, ?, NULL, ?)",
        (new_id, item["signal"]["definition"], canonical_json(item["signal"]["parameters"]), now),
    )
    _add_sources(con, new_id, item["sources"], now)
    log_event(con, "hypothesis_added", new_id, {"by": author, "sha256": digest})
    return {"id": new_id, "external_id": item["external_id"], "status": status, "reason": reason}


def submit(
    con: sqlite3.Connection, batch: Any, file_name: str = "direct"
) -> dict[str, list[dict[str, Any]]]:
    problems = _envelope_problems(batch)
    if problems:
        raise IntakeError("; ".join(problems))
    author = batch["submitted_by"]
    report: dict[str, list[dict[str, Any]]] = {
        "added": [],
        "unchanged": [],
        "conflicts": [],
        "rejected": [],
    }
    now = utc_now()
    taken: set[str] = set()
    refused = []
    for number, item in enumerate(batch["hypotheses"], start=1):
        name = item.get("external_id") if isinstance(item, dict) else None
        name = name if isinstance(name, str) and name else f"item-{number}"
        found = _item_problems(item)
        if not found and name in taken:
            found = ["external_id: used twice in this file"]
        if found:
            report["rejected"].append({"external_id": name, "problem": "; ".join(found)})
            refused.append((name[:200], "; ".join(found), canonical_json(item)))
            continue
        taken.add(name)
        known = con.execute(
            "SELECT id, payload_sha256 FROM hypotheses WHERE submitted_by = ? AND external_id = ?",
            (author, name),
        ).fetchone()
        if known:
            same = known["payload_sha256"] == sha256_text(canonical_json(item))
            report["unchanged" if same else "conflicts"].append({"id": known["id"], "external_id": name})
            continue
        report["added"].append(_add_idea(con, author, item, now))
    con.execute(
        "INSERT INTO intake_batches (file_name, payload_sha256, submitted_by, batch_id, total_collected, "
        "received, added, unchanged, rejected, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            file_name,
            sha256_text(canonical_json(batch)),
            author,
            batch.get("batch_id"),
            batch.get("total_collected"),
            len(batch["hypotheses"]),
            len(report["added"]),
            len(report["unchanged"]) + len(report["conflicts"]),
            len(report["rejected"]),
            now,
        ),
    )
    number = con.execute("SELECT MAX(id) FROM intake_batches").fetchone()[0]
    for name, problem, body in refused:
        con.execute(
            "INSERT INTO intake_rejections (batch, submitted_by, external_id, problem, payload_json, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (number, author, name, problem, body, now),
        )
    log_event(
        con,
        "batch_received",
        str(number),
        {k: len(v) for k, v in report.items()} | {"total_collected": batch.get("total_collected")},
    )
    con.commit()
    return report


def clear_flag(con: sqlite3.Connection, hypothesis_id: str, reason: str) -> dict[str, Any]:
    row = con.execute("SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)).fetchone()
    if row is None:
        raise IntakeError(f"There is no hypothesis {hypothesis_id}.")
    flags = json.loads(row["flags_json"])
    if row["status"] != "blocked" or "suspicious_text" not in flags:
        raise IntakeError(f"{hypothesis_id} is not waiting for a person to read it.")
    if len(reason.strip()) < 5:
        raise IntakeError("Say why the text is harmless.")
    remaining = [f for f in flags if f != "suspicious_text"]
    status, why = _triage(json.loads(row["payload_json"]), remaining)
    if row["duplicate_of"]:
        status, why = "duplicate", f"same idea as {row['duplicate_of']}"
    now = utc_now()
    con.execute(
        "INSERT INTO clearances (hypothesis_id, reason, created_at) VALUES (?, ?, ?)",
        (hypothesis_id, clean_text(reason), now),
    )
    con.execute(
        "UPDATE hypotheses SET status = ?, status_reason = ?, flags_json = ? WHERE id = ?",
        (status, why, canonical_json(remaining), hypothesis_id),
    )
    log_event(con, "text_cleared", hypothesis_id, {"reason": clean_text(reason)})
    con.commit()
    return {"id": hypothesis_id, "status": status, "reason": why}


def _archive(path: Path, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = utc_now().replace(":", "").replace("-", "")
    target = folder / f"{stamp}_{path.name}"
    counter = 1
    while target.exists():
        target = folder / f"{stamp}_{counter}_{path.name}"
        counter += 1
    shutil.move(str(path), target)
    return target


def settled(path: Path) -> bool:
    return time.time() - path.stat().st_mtime >= SETTLE_SECONDS


def _write_fix_request(paths: Paths, name: str, rejected: list[dict[str, Any]]) -> Path:
    paths.outbox.mkdir(parents=True, exist_ok=True)
    stamp = utc_now().replace(":", "").replace("-", "")
    target = paths.outbox / f"{stamp}_fix_{Path(name).stem}.md"
    lines = [
        "Some ideas in your last QuantLab file did not match the format. Send only these again,",
        "corrected, in a new file. Keep the same external_id for each. Do not invent missing values.",
        "",
    ]
    lines += [f"- {r['external_id']}: {r['problem']}" for r in rejected]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def ingest_inbox(
    con: sqlite3.Connection, paths: Paths, only_settled: bool = False
) -> list[dict[str, Any]]:
    outcomes = []
    files = sorted(p for p in paths.inbox.iterdir() if p.suffix.lower() in BATCH_FILES)
    for path in files:
        if path.is_symlink() or not path.is_file():
            outcomes.append({"file": path.name, "accepted": False, "problem": "only plain files are read"})
            continue
        if only_settled and not settled(path):
            continue
        try:
            report = submit(con, read_batch(path), path.name)
            _archive(path, paths.inbox / "accepted")
            outcome: dict[str, Any] = {"file": path.name, "accepted": True, **report}
            if report["rejected"]:
                outcome["fix_request"] = str(_write_fix_request(paths, path.name, report["rejected"]))
            outcomes.append(outcome)
        except IntakeError as error:
            con.rollback()
            moved = _archive(path, paths.inbox / "rejected")
            moved.with_name(moved.name + ".reason.txt").write_text(str(error) + "\n", encoding="utf-8")
            outcomes.append({"file": path.name, "accepted": False, "problem": str(error)})
    return outcomes
