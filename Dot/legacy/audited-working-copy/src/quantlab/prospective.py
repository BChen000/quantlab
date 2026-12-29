from __future__ import annotations

import json
import sqlite3
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from .canon import sha256_json, utc_now
from .data.calendar import is_nyse_session
from .data.market import MarketData
from .data.store import build_market, dataset_row, fetch
from .db import log_event
from .instruments import LIVE_PROVIDERS, LIVE_TWIN
from .paths import Paths
from .strategies.registry import get_strategy

MINIMUM_MONTHS = 36
ON_TIME_SHARE = 0.9
NEW_YORK = ZoneInfo("America/New_York")


class NotReady(RuntimeError):
    pass


def is_prospective(spec: dict[str, Any]) -> bool:
    return bool(spec.get("frozen", {}).get("prospective"))


def _session(day: date, calendar: str) -> bool:
    return calendar == "24x7" or is_nyse_session(day)


def month_end_sessions(first: str, last: str, calendar: str) -> list[date]:
    start, stop = date.fromisoformat(first), date.fromisoformat(last)
    out = []
    year, month = start.year, start.month
    while (year, month) <= (stop.year, stop.month):
        day = date(year, month, monthrange(year, month)[1])
        while not _session(day, calendar):
            day -= timedelta(days=1)
        if start <= day <= stop:
            out.append(day)
        year, month = year + month // 12, month % 12 + 1
    return out


def _plan_dates(spec: dict[str, Any], calendar: str) -> tuple[list[date], date]:
    ends = month_end_sessions(spec["window"]["start"], spec["window"]["end"], calendar)
    return ends[:-1], ends[-1]


def _months_done(spec: dict[str, Any], finished: date) -> int:
    planned, closing = _plan_dates(spec, spec["frozen"]["calendar"])
    return max(len([d for d in [*planned, closing] if d <= finished]) - 1, 0)


def last_finished_session(now: datetime, calendar: str) -> date:
    if calendar == "24x7":
        return now.astimezone(timezone.utc).date() - timedelta(days=1)
    local = now.astimezone(NEW_YORK)
    day = local.date() if local.hour >= 18 else local.date() - timedelta(days=1)
    while not _session(day, calendar):
        day -= timedelta(days=1)
    return day


def execution_deadline(decision: date, fill: str, calendar: str) -> datetime:
    day = decision + timedelta(days=1)
    if calendar == "24x7":
        return datetime.combine(day, time(23, 59), timezone.utc)
    while not _session(day, calendar):
        day += timedelta(days=1)
    clock = time(9, 30) if fill == "next_open" else time(16, 0)
    return datetime.combine(day, clock, NEW_YORK).astimezone(timezone.utc)


def _decisions(spec: dict[str, Any], market: MarketData) -> dict[str, float]:
    definition = get_strategy(spec["strategy"]["key"])
    targets = definition.decide(market, definition.normalise(spec["strategy"]["params"]))[:, 0]
    rows = np.flatnonzero(~np.isnan(targets))
    return {str(market.dates[r]): float(targets[r]) for r in rows}


def rule_sha256(
    con: sqlite3.Connection, paths: Paths, spec: dict[str, Any], asset: str, cash: str
) -> str:
    market, _ = build_market(con, paths, asset, cash)
    return sha256_json(sorted(_decisions(spec, market).items()))


def check_plan(spec: dict[str, Any]) -> None:
    window = spec["window"]
    if window["end"] is None:
        raise ValueError("A prospective experiment needs an end date, fixed now.")
    months = max(len(month_end_sessions(window["start"], window["end"], "NYSE")) - 1, 0)
    if months < MINIMUM_MONTHS:
        raise ValueError(
            f"A prospective window needs at least {MINIMUM_MONTHS} months of returns after its first "
            f"month-end decision. This one has {months}."
        )
    if "liquidity" in spec:
        raise ValueError("Forward tests do not support the order engine yet.")
    if get_strategy(spec["strategy"]["key"]).decides != "monthly":
        raise ValueError("Forward tests record month-end decisions only. This rule decides every day.")
    for role in ("asset", "cash"):
        provider = spec["data"][role]["provider"]
        if provider not in LIVE_PROVIDERS:
            raise ValueError(f"{provider} never receives new data. Use {LIVE_TWIN.get(provider, 'yahoo')}.")


def freeze_plan(con: sqlite3.Connection, paths: Paths, spec: dict[str, Any]) -> dict[str, Any]:
    history = {
        role: fetch(con, paths, spec["data"][role]["provider"], spec["data"][role]["symbol"], refresh=True)
        for role in ("asset", "cash")
    }
    asset = spec["data"]["asset"]
    return {
        "asset_sha256": None,
        "cash_sha256": None,
        "prospective": True,
        "history_asset_sha256": history["asset"],
        "history_cash_sha256": history["cash"],
        "rule_sha256": rule_sha256(con, paths, spec, history["asset"], history["cash"]),
        "calendar": dataset_row(con, history["asset"], asset["provider"], asset["symbol"])["meta"]["calendar"],
    }


def forward_spec(spec: dict[str, Any], months: int, today: date) -> dict[str, Any]:
    if months < MINIMUM_MONTHS:
        raise ValueError(f"Use at least {MINIMUM_MONTHS} months.")
    horizon = date(today.year + 1, 12, 31).isoformat()
    start = month_end_sessions((today + timedelta(days=1)).isoformat(), horizon, "NYSE")[0]
    total = start.year * 12 + start.month - 1 + months
    year, month = total // 12, total % 12 + 1
    end = date(year, month, monthrange(year, month)[1])
    out = json.loads(json.dumps(spec))
    out.pop("walk_forward", None)
    for role in ("asset", "cash"):
        out["data"][role]["provider"] = LIVE_TWIN.get(
            out["data"][role]["provider"], out["data"][role]["provider"]
        )
    out["name"] = f"Forward test {start.isoformat()} to {end.isoformat()}: {spec['strategy']['key']} on {spec['data']['asset']['symbol']}"[:120]
    out["stage"] = "confirmatory"
    out["window"] = {"start": start.isoformat(), "end": end.isoformat()}
    out["sensitivity"] = {}
    out["notes"] = [
        "Registered before the test window began. The rule, costs, benchmarks, dates and test cannot change.",
        "Results stay hidden until the end date, so nobody can stop early on a lucky stretch.",
    ] + [n for n in spec["notes"] if "Yahoo" in n or "Taxes" in n or "Dividends" in n or "Treasury" in n]
    return out


def _open_plans(con: sqlite3.Connection) -> list[tuple[str, dict[str, Any]]]:
    plans = []
    for row in con.execute("SELECT id, spec_json FROM experiments ORDER BY id"):
        spec = json.loads(row["spec_json"])
        if is_prospective(spec):
            plans.append((row["id"], spec))
    return plans


def _frozen(con: sqlite3.Connection, experiment_id: str) -> sqlite3.Row | None:
    return con.execute(
        "SELECT * FROM experiment_data WHERE experiment_id = ?", (experiment_id,)
    ).fetchone()


def _recorded(con: sqlite3.Connection, experiment_id: str) -> dict[str, sqlite3.Row]:
    return {
        row["decision_date"]: row
        for row in con.execute(
            "SELECT * FROM prospective_decisions WHERE experiment_id = ? ORDER BY decision_date",
            (experiment_id,),
        )
    }


def _due_dates(spec: dict[str, Any], now: datetime) -> list[date]:
    calendar = spec["frozen"]["calendar"]
    finished = last_finished_session(now, calendar)
    return [d for d in _plan_dates(spec, calendar)[0] if d <= finished]


def record_decisions(
    con: sqlite3.Connection, paths: Paths, now: datetime | None = None
) -> list[dict[str, Any]]:
    now = now or datetime.now(timezone.utc)
    out = []
    for experiment_id, spec in _open_plans(con):
        if _frozen(con, experiment_id):
            continue
        done = _recorded(con, experiment_id)
        waiting = [d for d in _due_dates(spec, now) if d.isoformat() not in done]
        if not waiting:
            continue
        data = spec["data"]
        asset = fetch(con, paths, data["asset"]["provider"], data["asset"]["symbol"], refresh=True)
        cash = fetch(con, paths, data["cash"]["provider"], data["cash"]["symbol"], refresh=True)
        market, _ = build_market(con, paths, asset, cash)
        current = _decisions(spec, market)
        stamp = now.astimezone(timezone.utc)
        for day in waiting:
            if day.isoformat() not in current:
                continue
            deadline = execution_deadline(day, spec["execution"]["fill"], spec["frozen"]["calendar"])
            record = {
                "experiment": experiment_id,
                "date": day.isoformat(),
                "target": current[day.isoformat()],
                "on_time": stamp < deadline,
            }
            con.execute(
                "INSERT INTO prospective_decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    experiment_id,
                    record["date"],
                    record["target"],
                    asset,
                    stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    deadline.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    int(record["on_time"]),
                ),
            )
            log_event(con, "decision_recorded", experiment_id, record)
            out.append(record)
        con.commit()
    return out


def freeze_final_data(
    con: sqlite3.Connection, paths: Paths, experiment_id: str, spec: dict[str, Any], now: datetime
) -> sqlite3.Row:
    known = _frozen(con, experiment_id)
    if known:
        return known
    window = spec["window"]
    calendar = spec["frozen"]["calendar"]
    planned, closing = _plan_dates(spec, calendar)
    finished = last_finished_session(now, calendar)
    if finished < closing:
        gone = _months_done(spec, finished)
        total = len(planned)
        raise NotReady(
            f"{experiment_id} opens after {closing.isoformat()}. {gone} of {total} months are done, "
            "and results stay hidden until then."
        )
    data = spec["data"]
    asset = fetch(con, paths, data["asset"]["provider"], data["asset"]["symbol"], refresh=True)
    cash = fetch(con, paths, data["cash"]["provider"], data["cash"]["symbol"], refresh=True)
    if dataset_row(con, asset)["last_date"] < closing.isoformat():
        raise NotReady(f"Prices do not reach {closing.isoformat()} yet.")
    if dataset_row(con, cash)["last_date"][:7] < window["end"][:7]:
        raise NotReady(f"The Treasury bill return for {window['end'][:7]} is not published yet.")
    con.execute(
        "INSERT INTO experiment_data VALUES (?, ?, ?, ?)", (experiment_id, asset, cash, utc_now())
    )
    log_event(con, "final_data_frozen", experiment_id, {"asset": asset, "cash": cash})
    con.commit()
    return _frozen(con, experiment_id)


def check_against_plan(
    con: sqlite3.Connection, paths: Paths, experiment_id: str, spec: dict[str, Any]
) -> dict[str, Any]:
    frozen = spec["frozen"]
    final = _frozen(con, experiment_id)
    same_rule = (
        rule_sha256(con, paths, spec, frozen["history_asset_sha256"], frozen["history_cash_sha256"])
        == frozen["rule_sha256"]
    )
    market, _ = build_market(con, paths, final["asset_sha256"], final["cash_sha256"])
    current = _decisions(spec, market)
    planned = [d.isoformat() for d in _plan_dates(spec, frozen["calendar"])[0]]
    recorded = _recorded(con, experiment_id)
    on_time = [d for d in planned if d in recorded and recorded[d]["on_time"]]
    changed = [d for d in recorded if d in current and recorded[d]["target"] != current[d]]
    if not same_rule:
        grade, reason = "D", "the strategy code no longer makes the decisions it made at registration"
    elif changed:
        grade, reason = "C", f"{len(changed)} recorded decisions changed after a data revision"
    elif len(on_time) < ON_TIME_SHARE * len(planned):
        grade, reason = "B", f"only {len(on_time)} of {len(planned)} decisions were recorded before the trade"
    else:
        grade, reason = "A", "registered in advance, with decisions recorded before each trade"
    return {
        "planned_decisions": len(planned),
        "recorded_on_time": len(on_time),
        "recorded_late": len(recorded) - len(on_time),
        "never_recorded": len([d for d in planned if d not in recorded]),
        "changed_after_revision": changed,
        "rule_unchanged": same_rule,
        "grade": grade,
        "grade_reason": reason,
    }


def _detectable(con: sqlite3.Connection, hypothesis_id: str, months: int, paths: Paths) -> float | None:
    row = con.execute(
        "SELECT r.id FROM runs r JOIN experiments e ON e.id = r.experiment_id "
        "WHERE e.hypothesis_id = ? AND r.status = 'completed' ORDER BY r.rowid DESC LIMIT 1",
        (hypothesis_id,),
    ).fetchone()
    if row is None:
        return None
    target = paths.reports / row["id"] / "report.json"
    if not target.exists():
        return None
    power = json.loads(target.read_text(encoding="utf-8"))["result"]["inference"]["power"]
    return float(power["smallest_detectable_difference"] * np.sqrt(power["years_available"] * 12 / months))


def progress(
    con: sqlite3.Connection, paths: Paths, now: datetime | None = None
) -> list[dict[str, Any]]:
    now = now or datetime.now(timezone.utc)
    out = []
    for experiment_id, spec in _open_plans(con):
        window = spec["window"]
        planned, closing = _plan_dates(spec, spec["frozen"]["calendar"])
        finished = last_finished_session(now, spec["frozen"]["calendar"])
        recorded = _recorded(con, experiment_id)
        completed = con.execute(
            "SELECT id FROM runs WHERE experiment_id = ? AND status = 'completed' ORDER BY rowid DESC",
            (experiment_id,),
        ).fetchone()
        if completed:
            phase = "finished"
        elif finished >= closing:
            phase = "ready to run"
        elif finished < planned[0]:
            phase = "waiting to start"
        else:
            phase = "collecting"
        last = list(recorded.values())[-1] if recorded else None
        out.append(
            {
                "experiment": experiment_id,
                "hypothesis": spec["hypothesis"],
                "name": spec["name"],
                "phase": phase,
                "start": window["start"],
                "end": window["end"],
                "months_done": _months_done(spec, finished),
                "months_total": len(planned),
                "recorded": len(recorded),
                "late": len([r for r in recorded.values() if not r["on_time"]]),
                "last_decision_date": last["decision_date"] if last else None,
                "smallest_detectable_sharpe_difference": _detectable(
                    con, spec["hypothesis"], len(planned), paths
                ),
                "run": completed["id"] if completed else None,
            }
        )
    return out
