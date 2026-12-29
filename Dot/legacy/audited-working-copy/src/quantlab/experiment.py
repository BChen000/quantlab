from __future__ import annotations

import json
import platform
import sqlite3
import traceback
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

from .analysis import Analysis, analyse
from .accounting import normalised_params
from .canon import (
    canonical_json,
    round_significant,
    sha256_json,
    to_plain,
    tree_sha256,
    utc_now,
)
from .data.store import build_market, dataset_row, fetch, load_minutes, restore
from .db import log_event, next_id
from .instruments import LIVE_PROVIDERS, classify, market_of
from .intake import schema_problems
from .paths import Paths
from .planning import plan_problem
from .prospective import (
    check_against_plan,
    check_plan,
    forward_spec,
    freeze_final_data,
    freeze_plan,
    is_prospective,
)
from .replay import changed_files, git, replay_original
from .report import write_reports
from .reporting import evidence_summary, net_performance
from .data.minutes import carried_mark_summary
from .audit_safety import sealed, check_asset_window
from .strategies.registry import get_strategy


class ExperimentError(RuntimeError):
    pass


def _git(paths: Paths, *args: str) -> str | None:
    out = git(paths.root, *args)
    return None if out is None else out.decode().strip()


def environment(paths: Paths) -> dict[str, Any]:
    status = _git(paths, "status", "--porcelain", "--", "src", "experiments")
    return {
        "python": platform.python_version(),
        "machine": f"{platform.system()} {platform.machine()}",
        "packages": {n: metadata.version(n) for n in ("numpy", "pandas", "scipy", "pyarrow")},
        "git_commit": _git(paths, "rev-parse", "HEAD"),
        "uncommitted_code": None if status is None else bool(status),
        "code_sha256": tree_sha256(Path(__file__).parent),
    }


def _today(now: datetime | None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone().date().isoformat()


def _overlaps(first: str, last: str, other_first: str, other_last: str) -> bool:
    return first <= other_last and other_first <= last


def _openings(
    con: sqlite3.Connection, spec: dict[str, Any], family: str, last: str, skip: str | None
) -> list[str]:
    market = market_of(spec["data"]["asset"]["symbol"])
    return [
        row["experiment_id"]
        for row in con.execute(
            "SELECT w.*, e.spec_json FROM window_openings w JOIN hypotheses h ON h.id = w.hypothesis_id "
            "JOIN experiments e ON e.id = w.experiment_id WHERE h.family = ?",
            (family,),
        )
        if row["experiment_id"] != skip
        and market_of(json.loads(row["spec_json"])["data"]["asset"]["symbol"]) == market
        and _overlaps(spec["window"]["start"] or "", last, row["first_date"], row["last_date"])
    ]


def _picked_from_a_search(con: sqlite3.Connection, spec: dict[str, Any], hypothesis_id: str) -> bool:
    chosen = normalised_params(spec["strategy"]["key"], spec["strategy"]["params"])
    seen = {0: set(), 1: set()}
    for row in con.execute(
        "SELECT t.params_json, t.is_primary, e.spec_json FROM trials t JOIN runs r ON r.id = t.run_id "
        "JOIN experiments e ON e.id = r.experiment_id WHERE t.hypothesis_id = ?",
        (hypothesis_id,),
    ):
        strategy = json.loads(row["spec_json"])["strategy"]["key"]
        if strategy == spec["strategy"]["key"]:
            seen[row["is_primary"]].add(normalised_params(strategy, json.loads(row["params_json"])))
    return chosen in seen[0] and chosen not in seen[1]


def grade_evidence(
    con: sqlite3.Connection,
    spec: dict[str, Any],
    hypothesis: sqlite3.Row,
    today: str,
    data_last: str | None,
    skip: str | None = None,
) -> tuple[str, str]:
    if spec.get("accept_survivorship_bias"):
        return "D", "survivorship bias was accepted"
    start = spec["window"]["start"]
    if start is not None and start > today:
        return "A", "the test window starts after registration"
    if _picked_from_a_search(con, spec, hypothesis["id"]):
        return "D", "these parameters were first seen inside an earlier search on this idea"
    public = hypothesis["first_public_date"]
    if start is None or public is None or start <= public:
        return "C", "fixed rule, but the window includes history from before the idea was public"
    opened = _openings(con, spec, hypothesis["family"], spec["window"]["end"] or data_last or today, skip)
    if opened:
        return "C", f"fixed rule, but this window was already opened by {opened[0]}"
    return "B", "the window starts after the idea was public and has not been opened here before"


OLD_FILL_RULES = (
    "Its buying and selling orders each had their own volume limit in a minute. Since version 1.5 they share one. "
    "Add volume_budget: per_account to the liquidity section and register it as a new experiment."
)


def old_fill_rules(spec: dict[str, Any]) -> bool:
    session = get_strategy(spec["strategy"]["key"]).decides == "session"
    return session and "volume_budget" not in spec["liquidity"]


def _execution_problem(spec: dict[str, Any], decides: str) -> str | None:
    ordered = "liquidity" in spec
    for name in ("capacity", "placebo", "clock_control", "events"):
        if name in spec and not ordered:
            return f"{name} needs a liquidity section."
    if spec["sensitivity"].get("liquidity") and not ordered:
        return "Liquidity changes need a liquidity section."
    if spec["inference"]["primary_metric"] == "sharpe_difference_vs_first_rival" and not spec.get("rivals"):
        return "A main test against a rival needs a rival."
    if (spec["inference"]["primary_metric"] == "event_return_difference") != ("events" in spec):
        return "An events section and the event_return_difference test belong together."
    if "events" in spec and spec["strategy"]["key"] != "level_event_hold":
        return "Event studies cover the level_event_hold rule."
    if "clock_control" in spec and decides != "session":
        return "The clock control is for rules that trade inside the day."
    if decides == "session" and not (ordered and "minutes" in spec["data"]):
        return "This rule trades inside the day. It needs minute prices and a liquidity section."
    if decides == "session" and "volume_budget" not in spec["liquidity"]:
        return OLD_FILL_RULES
    if not ordered:
        return "Minute prices need a liquidity section." if "minutes" in spec["data"] else None
    if spec["execution"]["fill"] != "next_open" or spec["execution"].get("hold", "until_changed") != "until_changed":
        return "The order engine trades after the signal: use fill next_open."
    old_tables = [n for n in ("cost_bps", "fills", "cash_haircuts") if spec["sensitivity"].get(n)]
    if old_tables or "walk_forward" in spec or "account_check" in spec:
        return "With a liquidity section, put cost and cash changes under sensitivity.liquidity."
    if "minutes" not in spec["data"] and spec["liquidity"].get("fill_price", "average") != "open":
        return "With daily prices an order fills at the open: set fill_price to open."
    return None


def execution_track(spec: dict[str, Any], meta: dict[str, Any] | None) -> tuple[str, str]:
    track, reason = classify(spec, meta)
    if (track == "executable" and spec["data"]["asset"]["provider"].startswith("bitstamp")
            and "minutes" not in spec["data"]):
        return "reference", "daily aggregation does not certify freshness of the transaction-time minute"
    return track, reason


def register(
    con: sqlite3.Connection, paths: Paths, spec: dict[str, Any], today: str | None = None
) -> dict[str, Any]:
    if sealed(paths):
        raise ExperimentError("Sealed audit: new experiment registration is disabled. Existing development replays only.")
    problems = schema_problems("experiment", spec)
    if problems:
        raise ExperimentError("; ".join(problems))
    today = today or _today(None)
    definition = get_strategy(spec["strategy"]["key"])
    params = definition.normalise(spec["strategy"]["params"])
    for name in spec["sensitivity"].get("rule_params", {}):
        if name not in definition.parameter_schema["properties"]:
            raise ExperimentError(f"{definition.key} has no parameter called {name}.")
    problem = _execution_problem(spec, definition.decides)
    if problem:
        raise ExperimentError(problem)
    hypothesis = con.execute(
        "SELECT * FROM hypotheses WHERE id = ?", (spec["hypothesis"],)
    ).fetchone()
    if hypothesis is None:
        raise ExperimentError(f"There is no hypothesis {spec['hypothesis']}.")
    if hypothesis["status"] == "duplicate":
        raise ExperimentError(f"{hypothesis['id']} duplicates {hypothesis['duplicate_of']}.")
    survivor_only = hypothesis["universe_kind"] == "todays_stock_list"
    accepted = spec.get("accept_survivorship_bias", False)
    if hypothesis["status"] == "blocked" and not (
        accepted and survivor_only and "suspicious_text" not in json.loads(hypothesis["flags_json"])
    ):
        raise ExperimentError(f"{hypothesis['id']} is blocked: {hypothesis['status_reason']}.")
    if survivor_only and not accepted:
        raise ExperimentError(f"{hypothesis['id']} uses a list of today's stocks, which has survivorship bias.")
    start, end = spec["window"]["start"], spec["window"]["end"]
    if start and end and start >= end:
        raise ExperimentError("The window ends before it starts.")
    confirmatory = spec["stage"] == "confirmatory"
    if confirmatory and (spec["sensitivity"].get("rule_params") or "walk_forward" in spec):
        raise ExperimentError("A confirmatory experiment tests one rule. Remove rule_params and walk_forward.")
    inference = spec["inference"]
    if inference["reps"] * inference["alpha"] < 10:
        raise ExperimentError("Use more bootstrap repetitions: reps times alpha must be at least 10.")
    if confirmatory:
        problem = plan_problem(con, hypothesis["id"], inference["alpha"])
        if problem:
            raise ExperimentError(problem)
    prospective = start is not None and start > today
    if sealed(paths) and prospective:
        raise ExperimentError("The prospective study remains inactive in this sealed audit copy.")
    data_last = None
    meta = None
    if prospective:
        if not confirmatory:
            raise ExperimentError("A window in the future must be registered as confirmatory.")
        try:
            check_plan(spec)
        except ValueError as error:
            raise ExperimentError(str(error)) from error
        frozen = freeze_plan(con, paths, spec)
        asset_sha = frozen["history_asset_sha256"]
    else:
        frozen = {}
        for role in [r for r in ("asset", "cash", "minutes") if r in spec["data"]]:
            series = spec["data"][role]
            frozen[f"{role}_sha256"] = fetch(
                con,
                paths,
                series["provider"],
                series["symbol"],
                refresh=series["provider"] in LIVE_PROVIDERS,
            )
        asset_sha = frozen["asset_sha256"]
        data_last = dataset_row(con, asset_sha)["last_date"]
    series = spec["data"]["asset"]
    asset_record = dataset_row(con, asset_sha, series["provider"], series["symbol"])
    check_asset_window(paths, asset_record)
    meta = asset_record["meta"]
    track, track_reason = execution_track(spec, meta)
    if confirmatory and track == "reference":
        raise ExperimentError(f"A reference experiment cannot confirm anything: {track_reason}.")
    grade, reason = grade_evidence(con, spec, hypothesis, today, data_last)
    if confirmatory and grade not in ("A", "B"):
        raise ExperimentError(f"This cannot be confirmatory: {reason}. Register it as exploratory.")
    stored = {**spec, "frozen": frozen}
    digest = sha256_json(stored)
    result = {"grade": grade, "reason": reason, "track": track, "track_reason": track_reason}
    known = con.execute("SELECT id FROM experiments WHERE spec_sha256 = ?", (digest,)).fetchone()
    if known:
        return {"id": known["id"], "new": False, **result}
    new_id = next_id(con, "experiments", "E")
    con.execute(
        "INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            new_id,
            hypothesis["id"],
            spec["name"],
            spec["stage"],
            grade,
            reason,
            canonical_json(stored),
            digest,
            _git(paths, "rev-parse", "HEAD"),
            utc_now(),
        ),
    )
    version = con.execute(
        "SELECT MAX(version) AS v FROM formulations WHERE hypothesis_id = ?", (hypothesis["id"],)
    ).fetchone()["v"]
    con.execute(
        "INSERT INTO formulations (hypothesis_id, version, definition, parameters_json, strategy_key, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (
            hypothesis["id"],
            (version or 0) + 1,
            definition.definition,
            canonical_json(params),
            definition.key,
            utc_now(),
        ),
    )
    if hypothesis["status"] != "tested":
        con.execute(
            "UPDATE hypotheses SET status = 'registered', status_reason = ? WHERE id = ?",
            (new_id, hypothesis["id"]),
        )
    log_event(
        con,
        "experiment_registered",
        new_id,
        {"spec_sha256": digest, "grade": grade, "track": track, "prospective": prospective},
    )
    con.commit()
    return {"id": new_id, "new": True, **result}


def register_forward(
    con: sqlite3.Connection, paths: Paths, spec: dict[str, Any], months: int, today: str | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    day = today or _today(None)
    try:
        planned = forward_spec(spec, months, datetime.fromisoformat(day).date())
    except ValueError as error:
        raise ExperimentError(str(error)) from error
    return register(con, paths, planned, today=day), planned


def _experiment(con: sqlite3.Connection, experiment_id: str) -> tuple[sqlite3.Row, dict[str, Any]]:
    row = con.execute("SELECT * FROM experiments WHERE id = ?", (experiment_id,)).fetchone()
    if row is None:
        raise ExperimentError(f"There is no experiment {experiment_id}.")
    return row, json.loads(row["spec_json"])


def _resolved(con: sqlite3.Connection, experiment_id: str, spec: dict[str, Any]) -> dict[str, str]:
    if not is_prospective(spec):
        return {k: v for k, v in spec["frozen"].items() if k in ("asset_sha256", "cash_sha256", "minutes_sha256")}
    row = con.execute(
        "SELECT * FROM experiment_data WHERE experiment_id = ?", (experiment_id,)
    ).fetchone()
    if row is None:
        raise ExperimentError(f"{experiment_id} has no final data yet.")
    return {k: row[k] for k in ("asset_sha256", "cash_sha256")}


def compute(
    con: sqlite3.Connection, paths: Paths, experiment_id: str, spec: dict[str, Any]
) -> tuple[Analysis, dict[str, Any], dict[str, Any]]:
    digests = _resolved(con, experiment_id, spec)
    check_asset_window(paths, dataset_row(con, digests['asset_sha256']))
    for digest in digests.values():
        restore(con, paths, digest)
    market, note = build_market(con, paths, digests["asset_sha256"], digests["cash_sha256"])
    bare = {k: v for k, v in spec.items() if k != "frozen"}
    minutes = load_minutes(paths, digests["minutes_sha256"]) if "minutes_sha256" in digests else None
    result = analyse(bare, market, minutes)
    manifest: dict[str, Any] = {}
    for role in [r for r in ("asset", "cash", "minutes") if f"{r}_sha256" in digests]:
        series = spec["data"][role]
        record = dataset_row(con, digests[f"{role}_sha256"], series["provider"], series["symbol"])
        manifest[role] = {k: v for k, v in record.items() if k != "fetched_at"}
    manifest["cash_notes"] = note
    if minutes is not None:
        manifest["minutes"]["meta"]["carried_mark_age"] = carried_mark_summary(minutes.volume)
        manifest["minutes"]["meta"]["carried_mark_age_scope"] = "complete frozen snapshot"
    return result, manifest, round_significant(to_plain(result.payload))


def _final_grade(
    con: sqlite3.Connection,
    row: sqlite3.Row,
    spec: dict[str, Any],
    hypothesis: dict[str, Any],
    data_last: str,
    plan: dict[str, Any] | None,
) -> tuple[str, str]:
    if plan is not None:
        return plan["grade"], plan["grade_reason"]
    if row["evidence_grade"] != "B":
        return row["evidence_grade"], row["grade_reason"]
    opened = _openings(con, spec, hypothesis["family"], spec["window"]["end"] or data_last, row["id"])
    if opened:
        return "C", f"{opened[0]} opened this window before this run"
    return "B", row["grade_reason"]


def after_size_check(track: str, reason: str, check: dict[str, Any]) -> tuple[str, str]:
    if track == "executable" and not check["verified"]:
        share = check.get("largest_order_as_share_of_average_day")
        if share is None:
            return "reference", f"{check['reason']}, and the fills ignore order size"
        return "reference", f"orders reached {share:.0%} of a normal day's volume, but the fills ignore order size"
    return track, reason


def run(
    con: sqlite3.Connection, paths: Paths, experiment_id: str, now: datetime | None = None
) -> str:
    row, spec = _experiment(con, experiment_id)
    if sealed(paths) and is_prospective(spec):
        raise ExperimentError("The prospective study remains inactive in this sealed audit copy.")
    if old_fill_rules(spec):
        raise ExperimentError(f"{experiment_id} was registered with fill rules that are no longer used. {OLD_FILL_RULES}")
    now = now or datetime.now(timezone.utc)
    if is_prospective(spec):
        freeze_final_data(con, paths, experiment_id, spec, now)
    digests = _resolved(con, experiment_id, spec)
    asset = spec["data"]["asset"]
    record = dataset_row(con, digests["asset_sha256"], asset["provider"], asset["symbol"])
    check_asset_window(paths, record)
    if sealed(paths):
        for digest in digests.values():
            restore(con, paths, digest)
    hypothesis = dict(
        con.execute("SELECT * FROM hypotheses WHERE id = ?", (row["hypothesis_id"],)).fetchone()
    )
    run_id = next_id(con, "runs", "R")
    env = environment(paths)
    started = utc_now()
    con.execute(
        "INSERT INTO runs VALUES (?, ?, ?, NULL, 'running', NULL, ?, NULL, NULL)",
        (run_id, experiment_id, started, canonical_json(env)),
    )
    if con.execute(
        "SELECT 1 FROM window_openings WHERE experiment_id = ?", (experiment_id,)
    ).fetchone() is None:
        con.execute(
            "INSERT INTO window_openings (hypothesis_id, experiment_id, market, first_date, last_date, "
            "opened_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                hypothesis["id"],
                experiment_id,
                market_of(asset["symbol"]),
                spec["window"]["start"] or record["first_date"],
                spec["window"]["end"] or record["last_date"],
                utc_now(),
            ),
        )
    log_event(con, "run_started", run_id, {"experiment": experiment_id})
    con.commit()
    try:
        plan = check_against_plan(con, paths, experiment_id, spec) if is_prospective(spec) else None
        result, manifest, comparable = compute(con, paths, experiment_id, spec)
        digest = sha256_json(comparable)
        track, track_reason = after_size_check(*execution_track(spec, record["meta"]), comparable["size_check"])
        grade, grade_reason = _final_grade(con, row, spec, hypothesis, record["last_date"], plan)
        for portfolio, values in comparable["metrics"].items():
            for metric, value in values.items():
                if isinstance(value, (int, float)):
                    con.execute(
                        "INSERT INTO results VALUES (?, ?, ?, ?)", (run_id, portfolio, metric, value)
                    )
        primary = comparable["inference"]["primary_test"]
        for trial in comparable["trials"]:
            con.execute(
                "INSERT INTO trials (run_id, hypothesis_id, family, is_primary, params_json, periods, "
                "active_sharpe, p_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    hypothesis["id"],
                    hypothesis["family"],
                    int(trial["is_primary"]),
                    canonical_json(trial["params"]),
                    trial["periods"],
                    trial["active_sharpe"],
                    primary["p_value_greater"] if trial["is_primary"] else None,
                ),
            )
            con.execute(
                "INSERT INTO trial_windows VALUES ((SELECT MAX(id) FROM trials), ?, ?)",
                (trial["scope"], trial["first_decision"]),
            )
        con.execute(
            "INSERT INTO run_tests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                spec["inference"]["primary_metric"],
                primary["tail"],
                primary["difference"],
                primary["low"],
                primary["high"],
                primary["alpha"],
                primary["p_value"],
                primary["p_value_greater"],
                primary["p_value_less"],
            ),
        )
        con.execute(
            "INSERT INTO run_labels VALUES (?, ?, ?, ?, ?)",
            (run_id, track, track_reason, grade, grade_reason),
        )
        finished = utc_now()
        verdict = comparable["verdict"]["code"]
        report = {
            "schema_version": "1.5",
            "run_id": run_id,
            "experiment": {
                "id": experiment_id,
                "name": row["name"],
                "stage": row["stage"],
                "track": track,
                "track_reason": track_reason,
                "evidence_grade": grade,
                "grade_reason": grade_reason,
                "registered_at": row["registered_at"],
                "registered_git_commit": row["git_commit"],
                "spec_sha256": row["spec_sha256"],
                "spec": spec,
            },
            "hypothesis": {
                "id": hypothesis["id"],
                "title": hypothesis["title"],
                "claim": hypothesis["claim"],
                "family": hypothesis["family"],
                "first_public_date": hypothesis["first_public_date"],
            },
            "started_at": started,
            "finished_at": finished,
            "environment": env,
            "data": manifest,
            "prospective": plan,
            "diagnostics": result.diagnostics,
            "result_sha256": digest,
            "result": comparable,
        }
        con.execute(
            "UPDATE runs SET finished_at = ?, status = 'completed', verdict = ?, result_sha256 = ? "
            "WHERE id = ?",
            (finished, verdict, digest, run_id),
        )
        report["reporting"] = evidence_summary(
            con, {"id": run_id, "hypothesis_id": hypothesis["id"], "experiment_id": experiment_id,
                  "stage": row["stage"], "track": track, "track_reason": track_reason,
                  "evidence_grade": grade, "verdict": verdict}, primary=primary, as_of=finished,
        )
        report["reporting"]["statistics"]["benchmark"] = comparable["inference"].get(
            "primary_benchmark", report["reporting"]["statistics"]["benchmark"]
        )
        report["reporting"]["net_performance"] = net_performance(comparable["metrics"], track)
        write_reports(paths, report, result)
        if track == "executable":
            con.execute(
                "UPDATE hypotheses SET status = 'tested', status_reason = ? WHERE id = ?",
                (f"{run_id}: {verdict}", hypothesis["id"]),
            )
        log_event(con, "run_completed", run_id, {"result_sha256": digest, "verdict": verdict})
        con.commit()
    except Exception as error:
        con.rollback()
        con.execute(
            "UPDATE runs SET finished_at = ?, status = 'failed', error = ? WHERE id = ?",
            (utc_now(), traceback.format_exc()[-4000:], run_id),
        )
        log_event(con, "run_failed", run_id, {"error": type(error).__name__})
        con.commit()
        raise
    return run_id


CORRECTIONS = (
    {
        "since": "1.0",
        "paths": (
            "/sensitivity/cash_haircut",
            "/sensitivity/lookback_months/best_of_grid_test",
            "/sensitivity/signal_price/best_of_grid_test",
        ),
        "why": "side tables fixed before version 1.0 was delivered",
    },
    {
        "since": "1.1",
        "paths": (
            "/trials",
            "/inference/deflated_active_sharpe",
            "/checks/engines_agree/largest_relative_gap",
        ),
        "why": "trial records corrected",
    },
    {
        "since": "1.2",
        "paths": ("/trials", "/inference/signal_shift_test", "/inference/no_trend_simulations"),
        "why": "timing tests now replay the executed strategy",
    },
    {
        "since": "1.2",
        "paths": ("/inference/primary_test/p_value_one_sided",),
        "why": "one-sided p-values now come from signed draws",
    },
    {
        "since": "1.2",
        "paths": ("/sensitivity/fill",),
        "limit": 0.01,
        "why": "the opening fee now counts when trading at the signal close",
    },
    {
        "since": "1.2",
        "paths": ("",),
        "fill": "same_close",
        "limit": 0.01,
        "why": "the opening fee now counts when trading at the signal close",
    },
    {
        "since": "1.3",
        "paths": ("/inference/signal_shift_test",),
        "why": "the timing shift no longer rotates the last signal, which is never held",
    },
    {
        "since": "1.3.1",
        "paths": ("/inference/rivals",),
        "why": "no range is given when two rules differ in too few months to test",
    },
    {
        "since": "1.4",
        "paths": ("/inference/signal_shift_test/basis",),
        "why": "the timing test now names the real return frequency",
    },
    {
        "since": "1.4.1",
        "paths": ("/trade_dependence", "/capacity", *(f"/inference/rivals/{n}/trade_dependence" for n in range(12))),
        "why": "side tables fixed before version 1.4 was delivered: leaving out trades with a refilled account, and the largest workable size",
    },
    {
        "since": "1.5",
        "paths": tuple(f"/inference/rivals/0/{name}" for name in ("low", "high", "p_value")),
        "why": "when the first comparison rule is the main test, its row now shows the main test itself",
    },
    {
        "since": "1.5",
        "paths": ("/checks/earlier_fills_ignore_later_prices",),
        "why": "the check of earlier fills now also looks at moments inside a buying window",
    },
    {
        "since": "1.5",
        "paths": ("/capacity", "/sensitivity", "/execution"),
        "daily_open": True,
        "why": "an order at the open no longer looks at the volume of the whole day",
    },
    {
        "lacks": "/inference/clock_control/starts_from_the_run",
        "paths": ("/inference/clock_control", "/checks/one_volume_limit_per_minute"),
        "why": "the clock control now starts from exactly the trades of the run",
    },
)


def _older(version: str, since: str) -> bool:
    order = ("before delivery", "1.0", "1.1", "1.2", "1.3", "1.3.1", "1.4", "1.4.1", "1.5")
    return order.index(version) < order.index(since)


def _explain(
    item: dict[str, Any], version: str, fill: str, daily_open: bool = False, fresh: frozenset[str] = frozenset()
) -> str | None:
    if item["old"] is None:
        return "new field"
    if item["path"] == "/payload_version":
        return "version label"
    for rule in CORRECTIONS:
        if rule["lacks"] not in fresh if "lacks" in rule else not _older(version, rule["since"]):
            continue
        if rule.get("fill", fill) != fill:
            continue
        if rule.get("daily_open") and not daily_open:
            continue
        if not any(item["path"] == p or item["path"].startswith(p + "/") for p in rule["paths"]):
            continue
        if "limit" in rule:
            old, new = item["old"], item["new"]
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (old, new)):
                continue
            if abs(new - old) > rule["limit"] * max(abs(old), abs(new), 0.1):
                continue
        return rule["why"]
    return None


def _version_of(result: dict[str, Any]) -> str:
    if "payload_version" in result:
        return result["payload_version"]
    grid = result["sensitivity"].get("lookback_months", {}).get("best_of_grid_test", {"block_periods": 0})
    return "1.0" if "block_periods" in grid else "before delivery"


def differences(left: Any, right: Any, tolerance: float, where: str = "") -> list[dict[str, Any]]:
    if isinstance(left, dict) and isinstance(right, dict):
        out = []
        for key in sorted(left.keys() | right.keys()):
            path = f"{where}/{key}"
            if key not in left or key not in right:
                out.append({"path": path, "old": left.get(key), "new": right.get(key)})
            else:
                out.extend(differences(left[key], right[key], tolerance, path))
        return out
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return [{"path": where, "old": left, "new": right}]
        return [
            d
            for i, (a, b) in enumerate(zip(left, right))
            for d in differences(a, b, tolerance, f"{where}/{i}")
        ]
    numeric = (int, float)
    if isinstance(left, numeric) and isinstance(right, numeric) and not isinstance(left, bool):
        if abs(left - right) <= tolerance * max(abs(left), abs(right), 1e-6):
            return []
    elif left == right:
        return []
    return [{"path": where, "old": left, "new": right}]


def reproduce(
    con: sqlite3.Connection,
    paths: Paths,
    run_id: str,
    tolerance: float = 1e-6,
    with_original_code: bool = True,
) -> dict[str, Any]:
    row = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None or row["status"] != "completed":
        raise ExperimentError(f"There is no completed run {run_id}.")
    if sealed(paths):
        _, guarded = _experiment(con, row["experiment_id"])
        if is_prospective(guarded):
            raise ExperimentError("The prospective study remains inactive in this sealed audit copy.")
        required = _resolved(con, row["experiment_id"], guarded)
        check_asset_window(paths, dataset_row(con, required["asset_sha256"]))
        for digest in required.values():
            restore(con, paths, digest)
    report = json.loads((paths.reports / run_id / "report.json").read_text(encoding="utf-8"))
    if sha256_json(report["result"]) != row["result_sha256"]:
        raise ExperimentError("The saved report no longer matches the hash in the database.")
    _, spec = _experiment(con, row["experiment_id"])
    old = report["result"]
    version = _version_of(old)
    replaced = old_fill_rules(spec)
    comparable = old if replaced else compute(con, paths, row["experiment_id"], spec)[2]
    corrected, unexplained = [], []
    found = differences(old, comparable, tolerance)
    fresh = frozenset(item["path"] for item in found if item["old"] is None)
    for item in found:
        why = _explain(
            item, version, spec["execution"]["fill"], "liquidity" in spec and "minutes" not in spec["data"], fresh
        )
        (corrected if why else unexplained).append({**item, "why": why})
    env = report["environment"]
    same_code = env["code_sha256"] == tree_sha256(Path(__file__).parent)
    original = None
    if not same_code and with_original_code:
        original = replay_original(con, paths, row, spec, _resolved(con, row["experiment_id"], spec))
    return {
        "run_id": run_id,
        "identical": not replaced and sha256_json(comparable) == row["result_sha256"],
        "fill_rules_replaced": replaced,
        "matches": not unexplained,
        "corrected": corrected,
        "unexplained": unexplained,
        "tolerance": tolerance,
        "payload_version": version,
        "same_code": same_code,
        "git_commit": env["git_commit"],
        "changed_files": None if same_code else changed_files(paths, env["git_commit"]),
        "original_code": original,
    }
