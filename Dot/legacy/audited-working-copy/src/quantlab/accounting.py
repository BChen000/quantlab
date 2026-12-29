from __future__ import annotations

import csv
import json
import sqlite3
from typing import Any

import numpy as np

from .canon import canonical_json, utc_now
from .data.store import dataset_row
from .db import log_event
from .instruments import classify
from .paths import Paths
from .stats.multiple import benjamini_hochberg, bonferroni, holm
from .strategies.registry import STRATEGIES


def directional_p(two_sided: float, greater: float, estimate: float) -> float:
    return min(1.0, max(two_sided, 2 * greater)) if estimate > 0 else 1.0


def _p_value(con: sqlite3.Connection, run_id: str) -> float:
    test = con.execute("SELECT * FROM run_tests WHERE run_id = ?", (run_id,)).fetchone()
    if test:
        return directional_p(test["p_two_sided"], test["p_greater"], test["estimate"])
    halved = con.execute(
        "SELECT p_value FROM trials WHERE run_id = ? AND is_primary = 1", (run_id,)
    ).fetchone()["p_value"]
    return directional_p(2 * min(halved, 1 - halved), halved, 0.5 - halved)


def normalised_params(strategy: str, params: dict[str, Any]) -> str:
    if "walk_forward" in params or strategy not in STRATEGIES:
        return canonical_json(params)
    return canonical_json(STRATEGIES[strategy].normalise(params))


FLAG_TEXT = {
    "capacity_unverified": "its orders took more of the traded volume than one real account could get",
    "withdrawn": "it was withdrawn",
}


def flag_run(con: sqlite3.Connection, run_id: str, flag: str, reason: str, finding: str | None = None) -> None:
    reason = reason.strip()
    if flag not in FLAG_TEXT or not reason:
        raise ValueError(f"Give a reason and one of these flags: {', '.join(FLAG_TEXT)}.")
    run = con.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None or run["status"] != "completed":
        raise ValueError(f"There is no completed run {run_id}.")
    if con.execute("SELECT 1 FROM run_flags WHERE run_id = ? AND flag = ?", (run_id, flag)).fetchone():
        raise ValueError(f"{run_id} already has this flag.")
    if finding and con.execute("SELECT 1 FROM findings WHERE id = ?", (finding,)).fetchone() is None:
        raise ValueError(f"There is no finding {finding}.")
    con.execute(
        "INSERT INTO run_flags (run_id, flag, reason, finding_id, created_at) VALUES (?, ?, ?, ?, ?)",
        (run_id, flag, reason, finding, utc_now()),
    )
    log_event(con, "run_flagged", run_id, {"flag": flag, "reason": reason, "finding": finding})
    con.commit()


def run_label(con: sqlite3.Connection, run_id: str) -> dict[str, str]:
    label = _stored_label(con, run_id)
    flag = con.execute("SELECT flag FROM run_flags WHERE run_id = ? ORDER BY id", (run_id,)).fetchone()
    if flag and label["track"] == "executable":
        return {**label, "track": "reference", "track_reason": FLAG_TEXT[flag["flag"]]}
    return label


def _stored_label(con: sqlite3.Connection, run_id: str) -> dict[str, str]:
    row = con.execute("SELECT * FROM run_labels WHERE run_id = ?", (run_id,)).fetchone()
    if row:
        return {k: row[k] for k in ("track", "track_reason", "evidence_grade", "grade_reason")}
    old = con.execute(
        "SELECT e.* FROM runs r JOIN experiments e ON e.id = r.experiment_id WHERE r.id = ?", (run_id,)
    ).fetchone()
    spec = json.loads(old["spec_json"])
    digest = spec["frozen"]["asset_sha256"]
    meta = dataset_row(con, digest)["meta"] if digest else None
    track, reason = classify(spec, meta)
    return {
        "track": track,
        "track_reason": reason,
        "evidence_grade": old["evidence_grade"],
        "grade_reason": old["grade_reason"],
    }


def latest_runs(con: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = con.execute(
        "SELECT r.id, r.experiment_id, r.verdict, r.finished_at, r.result_sha256, e.hypothesis_id, "
        "e.name, e.stage, e.spec_json FROM runs r JOIN experiments e ON e.id = r.experiment_id "
        "WHERE r.status = 'completed' AND r.rowid = (SELECT MAX(r2.rowid) FROM runs r2 "
        "WHERE r2.experiment_id = r.experiment_id AND r2.status = 'completed') ORDER BY r.rowid"
    ).fetchall()
    out = []
    for row in rows:
        record = {k: row[k] for k in row.keys() if k != "spec_json"}
        spec = json.loads(row["spec_json"])
        record["strategy"] = spec["strategy"]["key"]
        record["about_events"] = spec["inference"].get("primary_metric") == "event_return_difference"
        record["p_value"] = _p_value(con, row["id"])
        stored = _stored_label(con, row["id"])
        growth = con.execute(
            "SELECT value FROM results WHERE run_id = ? AND portfolio = 'strategy' AND metric = 'cagr'", (row["id"],)
        ).fetchone()
        record["cagr"] = growth["value"] if growth else None
        record["attempt"] = stored["track"] == "executable" or "ignore order size" in stored["track_reason"]
        out.append({**record, **run_label(con, row["id"])})
    return out


def _decisions(paths: Paths, run_id: str) -> dict[str, float]:
    source = paths.reports / run_id / "decisions.csv"
    if not source.exists():
        return {}
    with source.open(newline="", encoding="utf-8") as handle:
        return {row["decision_date"]: float(row["target_weight"]) for row in csv.DictReader(handle)}


def near_copies(con: sqlite3.Connection, paths: Paths, share: float = 0.95) -> list[dict[str, Any]]:
    runs = [r for r in latest_runs(con) if r["track"] == "executable"]
    markets = {
        r["id"]: json.loads(
            con.execute("SELECT spec_json FROM experiments WHERE id = ?", (r["experiment_id"],)).fetchone()["spec_json"]
        )["data"]["asset"]["symbol"]
        for r in runs
    }
    choices = {r["id"]: _decisions(paths, r["id"]) for r in runs}
    out = []
    for place, left in enumerate(runs):
        for right in runs[place + 1 :]:
            if markets[left["id"]] != markets[right["id"]]:
                continue
            mine, theirs = choices[left["id"]], choices[right["id"]]
            days = mine.keys() & theirs.keys()
            if len(days) < 24 or len(days) < 0.5 * max(len(mine), len(theirs)):
                continue
            same = sum(abs(mine[d] - theirs[d]) < 1e-9 for d in days)
            if same >= share * len(days):
                out.append({"first": left["id"], "second": right["id"], "same": same, "compared": len(days)})
    return out


def overlap_notes(pairs: list[dict[str, Any]]) -> list[str]:
    groups: list[set[str]] = []
    for pair in pairs:
        together = {pair["first"], pair["second"]}
        for group in [g for g in groups if g & together]:
            together |= group
            groups.remove(group)
        groups.append(together)
    notes = []
    for group in sorted(sorted(g) for g in groups):
        share = min(p["same"] / p["compared"] for p in pairs if p["first"] in group)
        names = f"{', '.join(group[:-1])} and {group[-1]}"
        often = "every" if share == 1 else f"at least {int(share * 100)}% of the"
        notes.append(f"{names} make the same decision {often} time. Count them as one piece of evidence.")
    return notes


def rules_tried(con: sqlite3.Connection) -> list[dict[str, Any]]:
    current = {r["id"]: r for r in latest_runs(con)}
    out = []
    for run_id, run in current.items():
        seen: dict[str, dict[str, Any]] = {}
        for row in con.execute("SELECT * FROM trials WHERE run_id = ? ORDER BY is_primary DESC, id", (run_id,)):
            key = normalised_params(run["strategy"], json.loads(row["params_json"]))
            seen.setdefault(key, {"experiment": run["experiment_id"], "params": key, "is_primary": bool(row["is_primary"])})
        out.extend(seen.values())
    return out


def idea_counts(con: sqlite3.Connection) -> dict[str, int]:
    received = con.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0]
    duplicates = con.execute("SELECT COUNT(*) FROM hypotheses WHERE duplicate_of IS NOT NULL").fetchone()[0]
    unreadable = con.execute(
        "SELECT COUNT(DISTINCT submitted_by || '/' || external_id) FROM intake_rejections r "
        "WHERE NOT EXISTS (SELECT 1 FROM hypotheses h WHERE h.submitted_by = r.submitted_by "
        "AND h.external_id = r.external_id)"
    ).fetchone()[0]
    missing = 0
    for row in con.execute(
        "SELECT submitted_by, MAX(total_collected) AS declared FROM intake_batches GROUP BY submitted_by"
    ).fetchall():
        if row["declared"] is None:
            continue
        have = con.execute(
            "SELECT COUNT(*) FROM hypotheses WHERE submitted_by = ?", (row["submitted_by"],)
        ).fetchone()[0]
        refused = con.execute(
            "SELECT COUNT(DISTINCT external_id) FROM intake_rejections r WHERE submitted_by = ? "
            "AND NOT EXISTS (SELECT 1 FROM hypotheses h WHERE h.submitted_by = r.submitted_by "
            "AND h.external_id = r.external_id)",
            (row["submitted_by"],),
        ).fetchone()[0]
        missing += max(row["declared"] - have - refused, 0)
    return {
        "received": received,
        "duplicates": duplicates,
        "unreadable": unreadable,
        "declared_but_missing": missing,
        "total": received - duplicates + unreadable + missing,
    }


def _event_conclusion(stage: str, grade: str, verdict: str, survives: bool, cagr: float | None) -> str:
    if verdict == "inconclusive":
        text = "No proven pattern"
    elif not survives:
        text = "A price pattern" if verdict == "supported" else "The opposite price pattern"
        text += ", but it could be luck given all the ideas tried"
    elif stage == "confirmatory" and grade in ("A", "B"):
        text = "Price pattern confirmed on fresh data"
    else:
        text = "Price pattern on old data, needs a forward test"
    return text + (". Trading it lost money" if cagr is not None and cagr < 0 else "")


def conclusion(
    track: str,
    stage: str,
    grade: str,
    verdict: str,
    survives: bool,
    cagr: float | None = None,
    about_events: bool = False,
) -> str:
    if track == "reference":
        return "Reference history only"
    if about_events:
        return _event_conclusion(stage, grade, verdict, survives, cagr)
    if cagr is not None and cagr < 0:
        tail = {"contradicted": "worse than its benchmark", "supported": "but less than its benchmark"}
        return f"Lost money, {tail.get(verdict, 'no proven difference')}"
    if verdict == "contradicted":
        return "Did worse than its benchmark"
    if verdict != "supported":
        return "No proven difference"
    if not survives:
        return "Could be luck, given all the ideas tried"
    if stage == "confirmatory" and grade in ("A", "B"):
        return "Confirmed on fresh data"
    return "Promising on old data, needs a forward test"


def _stage_rows(
    con: sqlite3.Connection, runs: list[dict[str, Any]], stage: str, total: int, alpha: float
) -> list[dict[str, Any]]:
    ideas: dict[str, list[dict[str, Any]]] = {}
    attempts: dict[str, int] = {}
    for run in runs:
        if run["stage"] == stage and run["attempt"]:
            attempts[run["hypothesis_id"]] = attempts.get(run["hypothesis_id"], 0) + 1
        if run["stage"] == stage and run["track"] == "executable":
            ideas.setdefault(run["hypothesis_id"], []).append(run)
    rows = []
    for hypothesis, tests in ideas.items():
        best = min(tests, key=lambda r: r["p_value"])
        title = con.execute("SELECT title FROM hypotheses WHERE id = ?", (hypothesis,)).fetchone()
        rows.append(
            {
                "hypothesis": hypothesis,
                "title": title["title"],
                "stage": stage,
                "tests": attempts[hypothesis],
                "best_run": best["id"],
                "evidence_grade": best["evidence_grade"],
                "verdict": best["verdict"],
                "cagr": best.get("cagr"),
                "about_events": best.get("about_events", False),
                "p_value": min(1.0, best["p_value"] * attempts[hypothesis]),
            }
        )
    if not rows:
        return rows
    padded = np.array([r["p_value"] for r in rows] + [1.0] * (total - len(rows)))
    corrected = {
        "bh": benjamini_hochberg(padded),
        "by": benjamini_hochberg(padded, any_dependence=True),
        "holm": holm(padded),
        "bonferroni": bonferroni(padded),
    }
    for number, row in enumerate(rows):
        row.update({name: float(values[number]) for name, values in corrected.items()})
        row["survives"] = bool(row["by"] <= alpha)
        row["conclusion"] = conclusion(
            "executable", stage, row["evidence_grade"], row["verdict"], row["survives"], row.pop("cagr"), row.pop("about_events")
        )
    return rows


def idea_report(con: sqlite3.Connection, alpha: float | None = None) -> dict[str, Any]:
    if alpha is None:
        plan = con.execute("SELECT alpha FROM test_plans ORDER BY rowid DESC LIMIT 1").fetchone()
        alpha = plan["alpha"] if plan else 0.05
    counts = idea_counts(con)
    runs = latest_runs(con)
    executable = [r for r in runs if r["track"] == "executable"]
    tested = {r["hypothesis_id"] for r in executable}
    total = max(counts["total"], len(tested))
    rows = [
        row
        for stage in ("confirmatory", "exploratory")
        for row in _stage_rows(con, runs, stage, total, alpha)
    ]
    tried = rules_tried(con)
    return {
        "alpha": alpha,
        "counts": counts,
        "ideas_corrected_for": total,
        "tested_ideas": len(tested),
        "rule_and_market_combinations": len(tried),
        "distinct_rules": len({t["params"] for t in tried}),
        "failed_runs": con.execute("SELECT COUNT(*) FROM runs WHERE status = 'failed'").fetchone()[0],
        "ideas": rows,
        "reference_runs": [r for r in runs if r["track"] == "reference"],
    }
