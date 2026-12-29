from __future__ import annotations

import json
import sqlite3
from typing import Any

from .canon import canonical_json, sha256_text, utc_now
from .db import log_event, next_id
from .intake import IntakeError, _similarity, schema_problems

PRIMARY = "sharpe_difference_vs_buy_and_hold"
OVERLAP = 0.45


def _ideas(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM hypotheses ORDER BY id").fetchall()


def _text(row: sqlite3.Row) -> str:
    payload = json.loads(row["payload_json"])
    return f"{payload['claim']} {payload['signal']['definition']}"


def _overlaps(row: sqlite3.Row, ideas: list[sqlite3.Row]) -> list[str]:
    mine = set(json.loads(row["payload_json"])["universe"]["symbols"])
    found = []
    for other in ideas:
        if other["id"] == row["id"]:
            continue
        shared = mine & set(json.loads(other["payload_json"])["universe"]["symbols"])
        if shared and (other["family"] == row["family"] or _similarity(_text(row), _text(other)) >= OVERLAP):
            found.append(other["id"])
    return found


def draft_plan(con: sqlite3.Connection, name: str, alpha: float = 0.05) -> dict[str, Any]:
    ideas = _ideas(con)
    if not ideas:
        raise IntakeError("There are no ideas to plan yet.")
    items = []
    for row in ideas:
        action, reason = "test", None
        if row["duplicate_of"]:
            action, reason = "duplicate", f"same idea as {row['duplicate_of']}"
        elif row["status"] == "blocked":
            action, reason = "skip", row["status_reason"]
        items.append(
            {
                "id": row["id"],
                "external_id": row["external_id"],
                "title": row["title"],
                "action": action,
                "reason": reason,
                "overlaps_with": _overlaps(row, ideas),
            }
        )
    return {
        "schema_version": "1.0",
        "name": name,
        "alpha": alpha,
        "primary_comparison": PRIMARY,
        "ideas": items,
    }


def freeze_plan_file(con: sqlite3.Connection, plan: Any) -> dict[str, Any]:
    problems = schema_problems("test_plan", plan)
    if problems:
        raise IntakeError("; ".join(problems))
    ideas = {row["id"]: row for row in _ideas(con)}
    listed = [item["id"] for item in plan["ideas"]]
    if len(set(listed)) != len(listed):
        raise IntakeError("An idea is listed twice.")
    missing = sorted(set(ideas) - set(listed))
    unknown = sorted(set(listed) - set(ideas))
    if missing or unknown:
        raise IntakeError(
            "The plan must list every idea. "
            + (f"Missing: {', '.join(missing[:10])}. " if missing else "")
            + (f"Unknown: {', '.join(unknown[:10])}." if unknown else "")
        )
    for item in plan["ideas"]:
        row = ideas[item["id"]]
        if item["external_id"] != row["external_id"]:
            raise IntakeError(f"{item['id']} belongs to {row['external_id']}, not {item['external_id']}.")
        if item["action"] != "test" and not (item["reason"] or "").strip():
            raise IntakeError(f"{item['id']} needs a reason for {item['action']}.")
        if set(item["overlaps_with"]) - set(ideas) or item["id"] in item["overlaps_with"]:
            raise IntakeError(f"{item['id']} has an unknown overlap.")
    body = canonical_json(plan)
    digest = sha256_text(body)
    known = con.execute("SELECT id FROM test_plans WHERE payload_sha256 = ?", (digest,)).fetchone()
    if known:
        return {"id": known["id"], "new": False}
    plan_id = next_id(con, "test_plans", "P")
    con.execute(
        "INSERT INTO test_plans VALUES (?, ?, ?, ?, ?, ?)",
        (plan_id, plan["name"], plan["alpha"], body, digest, utc_now()),
    )
    tested = {
        r["hypothesis_id"]
        for r in con.execute(
            "SELECT DISTINCT e.hypothesis_id FROM runs r JOIN experiments e ON e.id = r.experiment_id "
            "WHERE r.status = 'completed'"
        )
    }
    for item in plan["ideas"]:
        con.execute(
            "INSERT INTO test_plan_items VALUES (?, ?, ?, ?, ?, ?)",
            (
                plan_id,
                item["id"],
                item["action"],
                item["reason"],
                canonical_json(sorted(item["overlaps_with"])),
                int(item["id"] in tested),
            ),
        )
    log_event(con, "plan_frozen", plan_id, {"sha256": digest, "ideas": len(listed)})
    con.commit()
    return {"id": plan_id, "new": True}


def latest_plan(con: sqlite3.Connection) -> dict[str, Any] | None:
    row = con.execute("SELECT * FROM test_plans ORDER BY rowid DESC LIMIT 1").fetchone()
    if row is None:
        return None
    items = {
        r["hypothesis_id"]: dict(r)
        for r in con.execute("SELECT * FROM test_plan_items WHERE plan_id = ?", (row["id"],))
    }
    unplanned = [
        r["id"] for r in con.execute("SELECT id FROM hypotheses ORDER BY id") if r["id"] not in items
    ]
    counts = {a: sum(i["action"] == a for i in items.values()) for a in ("test", "skip", "duplicate")}
    return {
        "id": row["id"],
        "name": row["name"],
        "alpha": row["alpha"],
        "created_at": row["created_at"],
        "items": items,
        "unplanned": unplanned,
        **counts,
    }


def plan_problem(con: sqlite3.Connection, hypothesis_id: str, alpha: float) -> str | None:
    plan = latest_plan(con)
    if plan is None:
        return "There is no frozen test plan. Run quantlab plan draft, edit it, then quantlab plan freeze."
    item = plan["items"].get(hypothesis_id)
    if item is None:
        return f"{hypothesis_id} is not in test plan {plan['id']}. Freeze a new plan that lists it."
    if item["action"] != "test":
        return f"Test plan {plan['id']} says to {item['action']} {hypothesis_id}: {item['reason']}."
    if abs(alpha - plan["alpha"]) > 1e-12:
        return f"Test plan {plan['id']} fixes alpha at {plan['alpha']}, not {alpha}."
    return None
