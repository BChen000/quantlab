from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from scipy.optimize import brentq

from .data.cash import haircut
from .data.market import MarketData
from .data.minutes import MinuteData
from .engine.audit import audit_lookahead, reconcile
from .engine.event import run_event
from .engine.types import BacktestResult, Execution
from .engine.orders import trailing
from .engine.vector import run_vector
from .order_analysis import analyse_orders, decisions_apart
from .stats.bootstrap import choose_block, paired_bootstrap
from .stats.metrics import sharpe, summarize
from .stats.multiple import best_sharpe_test
from .stats.regimes import regime_table
from .stats.rotation import rotation_test
from .stats.sharpe_test import deflated_sharpe, power_analysis, sharpe_difference_test
from .stats.timing import (
    MonthlySchedule,
    circular_shift_test,
    monthly_schedule,
    no_trend_simulation,
)
from .stats.trades import trade_dependence
from .stats.walkforward import walk_forward
from .strategies.registry import get_strategy

MINIMUM_MONTHS = 36
PAYLOAD_VERSION = "1.5"
LARGEST_UNCHECKED_ORDER = 0.01
HOLD_ALL = "all assets in equal parts"
PORTFOLIOS = ("strategy", "buy_and_hold", "exposure_matched", "volatility_matched")


@dataclass(frozen=True)
class Analysis:
    payload: dict[str, Any]
    portfolios: dict[str, BacktestResult]
    decisions: list[dict[str, Any]]
    diagnostics: dict[str, Any]
    logs: dict[str, Any] | None = None


def _mix(data: MarketData, weight: float, execution: Execution, start: int, offset: int) -> BacktestResult:
    decide = get_strategy("fixed_mix").decide
    count = data.close.shape[1]
    targets = decide(data, {"weights": [weight / count] * count, "offset_days": offset})
    if np.isnan(targets[start]).any():
        targets[start] = weight / count
    return run_vector(data, targets, replace(execution, hold="until_changed"), start)


def _volatility(result: BacktestResult) -> float:
    return float(result.returns.std(ddof=1))


def _volatility_match(
    data: MarketData, goal: float, execution: Execution, start: int, offset: int
) -> tuple[float, BacktestResult]:
    loose = replace(execution, max_gross=3.0)

    def gap(weight: float) -> float:
        return _volatility(_mix(data, weight, loose, start, offset)) - goal

    weight = brentq(gap, 1e-4, 3.0, xtol=1e-10)
    return weight, _mix(data, weight, loose, start, offset)


def first_decision(targets: np.ndarray, dates: np.ndarray, earliest: str | None) -> int:
    rows = np.flatnonzero(~np.isnan(targets).any(axis=1))
    if earliest is not None:
        rows = rows[dates[rows] >= np.datetime64(earliest)]
    if len(rows) == 0:
        raise ValueError("The strategy makes no decision inside the window.")
    return int(rows[0])


def plain_sharpe(monthly_excess: np.ndarray) -> float:
    spread = float(monthly_excess.std())
    return float(monthly_excess.mean() / spread * np.sqrt(12)) if spread > 1e-14 else 0.0


def _whole_months(result: BacktestResult, complete: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    months, total, cash = result.monthly()
    return (months, total, cash) if complete else (months[:-1], total[:-1], cash[:-1])


def _active_returns(
    run: BacktestResult, hold: BacktestResult, complete: bool
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    _, total, cash = _whole_months(run, complete)
    base = _whole_months(hold, complete)[1] - cash
    excess = total - cash
    share = float(run.weights[1:].sum(axis=1).mean())
    return excess, base, excess - share * base


def _variant_row(
    data: MarketData,
    targets: np.ndarray,
    execution: Execution,
    start: int,
    offset: int,
    label: dict[str, Any],
    bills: np.ndarray | None = None,
) -> tuple[dict[str, Any], BacktestResult, BacktestResult]:
    periods = data.periods_per_year
    run = run_vector(data, targets, execution, start)
    hold = _mix(data, 1.0, execution, start, offset)
    if bills is not None:
        yardstick = np.concatenate(([1.0], bills[start + 1 :]))
        run = replace(run, cash_growth=yardstick)
        hold = replace(hold, cash_growth=yardstick)
    mine = summarize(run, periods)
    base = summarize(hold, periods)
    row = {
        **label,
        "cagr": mine["cagr"],
        "sharpe": mine["sharpe"],
        "max_drawdown": mine["max_drawdown"],
        "average_exposure": mine["average_exposure"],
        "turnover_one_way_per_year": mine["turnover_one_way_per_year"],
        "buy_and_hold_cagr": base["cagr"],
        "buy_and_hold_sharpe": base["sharpe"],
        "sharpe_difference": mine["sharpe"] - base["sharpe"],
        "cagr_difference": mine["cagr"] - base["cagr"],
    }
    return row, run, hold


def _timing_schedule(
    key: str,
    data: MarketData,
    params: dict[str, Any],
    targets: np.ndarray,
    execution: Execution,
    start: int,
) -> MonthlySchedule | None:
    if key != "ma_timing" or params["offset_days"] != 0 or data.close.shape[1] != 1:
        return None
    plan = monthly_schedule(data, params, execution, start)
    decided = targets[data.is_month_end][plan.first_scored :, 0]
    simulated = plan.positions(plan.before * plan.after)
    return plan if np.array_equal(decided, simulated) else None


def _calendar_years(portfolios: dict[str, BacktestResult]) -> list[dict[str, Any]]:
    reference = portfolios["strategy"]
    years = reference.dates.astype("datetime64[Y]").astype(int) + 1970
    out = []
    for year in np.unique(years):
        rows = np.flatnonzero(years == year)
        before = max(rows[0] - 1, 0)
        if rows[-1] == before:
            continue
        out.append(
            {
                "year": int(year),
                **{
                    name: float(run.equity[rows[-1]] / run.equity[before] - 1)
                    for name, run in portfolios.items()
                },
            }
        )
    return out


def _subperiods(
    portfolios: dict[str, BacktestResult], splits: list[str], periods: float
) -> list[dict[str, Any]]:
    dates = portfolios["strategy"].dates
    edges = [0]
    for split in sorted(splits):
        row = int(np.searchsorted(dates, np.datetime64(split), side="right")) - 1
        if edges[-1] < row < len(dates) - 1:
            edges.append(row)
    edges.append(len(dates) - 1)
    out = []
    for left, right in zip(edges[:-1], edges[1:]):
        entry: dict[str, Any] = {"first": str(dates[left]), "last": str(dates[right])}
        for name in ("strategy", "buy_and_hold"):
            run = portfolios[name]
            years = (dates[right] - dates[left]).astype(int) / 365.25
            equity = run.equity[left : right + 1]
            entry[f"{name}_cagr"] = float((equity[-1] / equity[0]) ** (1 / years) - 1)
            entry[f"{name}_sharpe"] = sharpe(run.excess_returns[left:right], periods)
            entry[f"{name}_max_drawdown"] = float((equity / np.maximum.accumulate(equity) - 1).min())
        entry["sharpe_difference"] = entry["strategy_sharpe"] - entry["buy_and_hold_sharpe"]
        entry["cagr_difference"] = entry["strategy_cagr"] - entry["buy_and_hold_cagr"]
        out.append(entry)
    return out


def size_check(data: MarketData, run: BacktestResult, start: int) -> dict[str, Any]:
    if data.volume is None or data.close.shape[1] != 1:
        return {"verified": False, "reason": "there is no volume to compare orders with"}
    usual = trailing(data.volume[:, 0], 30, "mean")
    slots = np.flatnonzero(run.traded > 1e-9)
    slots = slots[slots > 0]
    days = slots + start
    known = usual[days - 1]
    shares = run.traded[slots] * run.equity[slots - 1] / data.close[days - 1, 0]
    share = shares[known > 0] / known[known > 0]
    if len(share) == 0:
        return {"verified": False, "reason": "there is no earlier volume to compare orders with"}
    largest = float(share.max())
    return {
        "verified": largest <= LARGEST_UNCHECKED_ORDER,
        "reason": "largest order as a share of the average volume of the 30 days before it",
        "largest_order_as_share_of_average_day": largest,
        "orders": int(len(share)),
        "orders_above_limit": int((share > LARGEST_UNCHECKED_ORDER).sum()),
        "limit": LARGEST_UNCHECKED_ORDER,
    }


def _rival_runs(
    spec: dict[str, Any], data: MarketData, execution: Execution, start: int
) -> list[tuple[dict[str, Any], str, dict[str, Any], np.ndarray, BacktestResult]]:
    out = []
    for rival in spec.get("rivals", []):
        definition = get_strategy(rival["key"])
        params = definition.normalise(rival["params"])
        targets = definition.decide(data, params)
        if np.isnan(targets[start]).any():
            raise ValueError(f"{rival['name']} makes no decision on the first day of the test.")
        out.append((rival, definition.key, params, targets, run_vector(data, targets, execution, start)))
    return out


def _rivals(
    spec: dict[str, Any],
    data: MarketData,
    runs: list[tuple[dict[str, Any], str, dict[str, Any], np.ndarray, BacktestResult]],
    start: int,
    complete: bool,
    mine: np.ndarray,
    cash: np.ndarray,
    block: int,
    own_targets: np.ndarray,
    primary: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    inference = spec["inference"]
    out = []
    for number, (rival, key, params, targets, run) in enumerate(runs):
        figures = summarize(run, data.periods_per_year)
        theirs = _whole_months(run, complete)[1] - cash
        test = primary if primary is not None and number == 0 else sharpe_difference_test(
            mine,
            theirs,
            12,
            block,
            inference["reps"],
            inference["seed"] + 40 + number,
            inference["alpha"],
        )
        out.append(
            {
                "name": rival["name"],
                "key": key,
                "params": params,
                **{k: figures[k] for k in ("cagr", "sharpe", "max_drawdown", "average_exposure")},
                "monthly_sharpe": plain_sharpe(theirs),
                "sharpe_difference": test["difference"],
                "months_that_differ": int((np.abs(mine - theirs) > 1e-12).sum()),
                **decisions_apart(own_targets, targets, start),
                **{
                    k: None if "resamples_without_a_difference" in test else test[k]
                    for k in ("low", "high", "p_value")
                },
            }
        )
    return out


def verdict_for(test: dict[str, Any], benchmark: str = "buy and hold") -> dict[str, str]:
    name = "buy-and-hold" if benchmark == "buy and hold" else f'"{benchmark}"'
    if test["low"] > 0:
        code = "supported"
        text = f"The Sharpe ratio beat {name} by more than chance explains at the chosen level."
    elif test["high"] < 0:
        code = "contradicted"
        text = f"The Sharpe ratio was worse than {name} by more than chance explains."
    else:
        code = "inconclusive"
        text = f"The Sharpe ratio difference from {name} is within what chance explains."
    return {"code": code, "text": text}


def analyse(spec: dict[str, Any], data: MarketData, minutes: MinuteData | None = None) -> Analysis:
    if "liquidity" in spec:
        return analyse_orders(spec, data, minutes)
    definition = get_strategy(spec["strategy"]["key"])
    params = definition.normalise(spec["strategy"]["params"])
    if spec["window"]["end"] is not None:
        stop = int(np.searchsorted(data.dates, np.datetime64(spec["window"]["end"]), side="right"))
        data = data.head(stop)
    execution = Execution(**spec["execution"])
    inference = spec["inference"]
    sensitivity = spec["sensitivity"]
    alpha = inference["alpha"]
    seed = inference["seed"]
    reps = inference["reps"]
    periods = data.periods_per_year
    offset = params.get("offset_days", 0)
    targets = definition.decide(data, params)
    start = first_decision(targets, data.dates, spec["window"]["start"])
    complete = bool(data.is_month_end[-1])

    lookahead = audit_lookahead(data, definition.decide, params, seed=seed)
    if not lookahead["passed"]:
        raise RuntimeError("The strategy uses information from the future.")

    strategy = run_vector(data, targets, execution, start)
    check = run_event(data, definition.decide, params, execution, start, definition.latest)
    engines = reconcile(strategy.equity, check.equity)
    if not engines["passed"]:
        raise RuntimeError("The two backtest engines disagree.")

    hold = _mix(data, 1.0, execution, start, offset)
    exposure = float(strategy.weights[1:].sum(axis=1).mean())
    exposure_mix = _mix(data, exposure, execution, start, offset)
    volatility_weight, volatility_mix = _volatility_match(
        data, _volatility(strategy), execution, start, offset
    )
    portfolios = dict(zip(PORTFOLIOS, (strategy, hold, exposure_mix, volatility_mix)))
    metrics = {
        name: summarize(run, periods, None if name == "buy_and_hold" else hold)
        for name, run in portfolios.items()
    }

    months, total, cash = _whole_months(strategy, complete)
    if len(months) < MINIMUM_MONTHS:
        raise ValueError(f"Only {len(months)} whole months; at least {MINIMUM_MONTHS} are needed.")
    monthly = {name: _whole_months(run, complete)[1] for name, run in portfolios.items()}
    excess = {name: values - cash for name, values in monthly.items()}
    years = len(months) / 12
    block = choose_block(
        np.column_stack(
            (excess["strategy"], excess["buy_and_hold"], excess["strategy"] - excess["buy_and_hold"])
        ),
        inference["minimum_block_months"],
    )
    whole_block = int(round(block))
    rival_runs = _rival_runs(spec, data, execution, start)
    against_rival = inference["primary_metric"] == "sharpe_difference_vs_first_rival"
    base_name, yardstick = "buy and hold" if data.close.shape[1] == 1 else HOLD_ALL, excess["buy_and_hold"]
    if against_rival:
        base_name = rival_runs[0][0]["name"]
        yardstick = _whole_months(rival_runs[0][4], complete)[1] - cash
        block = choose_block(
            np.column_stack((excess["strategy"], yardstick, excess["strategy"] - yardstick)),
            inference["minimum_block_months"],
        )
        whole_block = int(round(block))
    primary = sharpe_difference_test(
        excess["strategy"], yardstick, 12, whole_block, reps, seed, alpha
    )
    active = excess["strategy"] - exposure * excess["buy_and_hold"]

    results: dict[str, Any] = {
        "primary_test": primary,
        "primary_benchmark": base_name,
        "monthly_sharpe": {name: plain_sharpe(values) for name, values in excess.items()},
        "power": power_analysis(primary["standard_error"], years, primary["difference"], alpha),
        "bootstrap": {
            name: paired_bootstrap(
                monthly["strategy"], monthly[name], cash, 12, reps, block, seed + 1 + number, 1 - alpha
            )
            for number, name in enumerate(PORTFOLIOS[1:])
        },
        "block_length_check": [
            {
                "block_months": length,
                **{
                    key: value
                    for key, value in sharpe_difference_test(
                        excess["strategy"], yardstick, 12, length, reps, seed, alpha
                    ).items()
                    if key in ("p_value", "low", "high")
                },
            }
            for length in sensitivity.get("blocks_months", [])
        ],
    }
    plan = _timing_schedule(spec["strategy"]["key"], data, params, targets, execution, start)
    if plan is None:
        rotated = rotation_test(data, targets, execution, start, periods)
        if rotated is not None:
            if abs(rotated["observed_sharpe"] - metrics["strategy"]["sharpe"]) > 1e-8:
                raise RuntimeError("The timing test does not replay the executed strategy.")
            results["signal_shift_test"] = rotated
        results["timing_tests_omitted"] = "no simulation here replays this strategy exactly"
    else:
        results["signal_shift_test"] = circular_shift_test(plan, 12)
        results["no_trend_simulations"] = [
            no_trend_simulation(plan, 12, reps, seed + 10, method, alpha)
            for method in ("shuffle", "random_sign")
        ]
        replayed = results["no_trend_simulations"][0]["observed_sharpe_difference"]
        if abs(replayed - primary["difference"]) > 1e-8:
            raise RuntimeError("The timing tests do not replay the executed strategy.")

    if spec.get("rivals"):
        results["rivals"] = _rivals(
            spec, data, rival_runs, start, complete, excess["strategy"], cash, whole_block, targets,
            primary if against_rival else None,
        )

    trials: list[dict[str, Any]] = [
        {
            "params": params,
            "is_primary": True,
            "periods": int(len(active)),
            "active_sharpe": sharpe(active, 12),
            "scope": "registered_window",
            "first_decision": str(data.dates[start]),
        }
    ]
    tables: dict[str, Any] = {}
    grids = sensitivity.get("rule_params", {})
    for name, values in grids.items():
        rows = []
        gains = []
        variants = []
        for value in values:
            changed = definition.normalise({**params, name: value})
            variants.append((value, changed, definition.decide(data, changed)))
        moves_schedule = name == "offset_days"
        common = max(first_decision(t, data.dates, spec["window"]["start"]) for _, _, t in variants)
        for value, changed, variant in variants:
            shift = int(changed.get("offset_days", 0))
            begin = (
                first_decision(variant, data.dates, spec["window"]["start"])
                if moves_schedule
                else common
            )
            row, run, base = _variant_row(data, variant, execution, begin, shift, {name: value})
            run_excess, base_excess, gap = _active_returns(run, base, complete)
            row["active_sharpe"] = sharpe(gap, 12)
            rows.append(row)
            if changed not in [t["params"] for t in trials]:
                trials.append(
                    {
                        "params": changed,
                        "is_primary": False,
                        "periods": int(len(gap)),
                        "active_sharpe": row["active_sharpe"],
                        "scope": "comparison_window",
                        "first_decision": str(data.dates[begin]),
                    }
                )
            if not moves_schedule:
                gains.append(run_excess)
        table: dict[str, Any] = {"rows": rows}
        if len(gains) > 1:
            table["best_of_grid_test"] = best_sharpe_test(
                np.column_stack(gains), base_excess, reps, block, seed + 20
            )
        tables[name] = table
        if name == "lookback_months":
            tables["common_start"] = str(data.dates[common])
    if sensitivity.get("cost_bps"):
        tables["cost_bps"] = {
            "rows": [
                _variant_row(
                    data,
                    targets,
                    replace(execution, half_spread_bps=value, slippage_bps=0.0),
                    start,
                    offset,
                    {"cost_bps": value},
                )[0]
                for value in sensitivity["cost_bps"]
            ]
        }
    if sensitivity.get("fills"):
        tables["fill"] = {
            "rows": [
                _variant_row(
                    data, targets, replace(execution, fill=value), start, offset, {"fill": value}
                )[0]
                for value in sensitivity["fills"]
            ]
        }
    if sensitivity.get("cash_haircuts"):
        tables["cash_haircut"] = {
            "rows": [
                _variant_row(
                    replace(data, cash_growth=haircut(data.cash_growth, data.dates, value)),
                    targets,
                    execution,
                    start,
                    offset,
                    {"cash_haircut": value},
                    data.cash_growth,
                )[0]
                for value in sensitivity["cash_haircuts"]
            ]
        }

    forward: dict[str, Any] | None = None
    if "walk_forward" in spec:
        tuning = spec["walk_forward"]
        grid = [{**spec["strategy"]["params"], tuning["param"]: value} for value in tuning["values"]]
        begin = max(
            first_decision(definition.decide(data, g), data.dates, spec["window"]["start"]) for g in grid
        )
        tuned, choices, first = walk_forward(
            data, definition.decide, grid, execution, begin, tuning["train_months"], tuning["step_months"]
        )
        fixed, _, base = _variant_row(data, targets, execution, first, offset, {})
        gap = _active_returns(tuned, base, complete)[2]
        trials.append(
            {
                "params": {
                    **{k: v for k, v in params.items() if k != tuning["param"]},
                    "walk_forward": tuning,
                },
                "is_primary": False,
                "periods": int(len(gap)),
                "active_sharpe": sharpe(gap, 12),
                "scope": "walk_forward_window",
                "first_decision": str(data.dates[first]),
            }
        )
        tuned_metrics = summarize(tuned, periods)
        forward = {
            "first_unseen_date": str(data.dates[first]),
            "tuned": {k: tuned_metrics[k] for k in ("cagr", "sharpe", "max_drawdown")},
            "fixed_rule": {k: fixed[k] for k in ("cagr", "sharpe", "max_drawdown")},
            "buy_and_hold": {"cagr": fixed["buy_and_hold_cagr"], "sharpe": fixed["buy_and_hold_sharpe"]},
            "choices": choices,
        }

    per_month = np.array([t["active_sharpe"] for t in trials]) / np.sqrt(12)
    results["deflated_active_sharpe"] = {
        **deflated_sharpe(active, per_month),
        "active_sharpe_per_year": sharpe(active, 12),
    }

    account: dict[str, Any] | None = None
    if "account_check" in spec:
        real = run_event(
            data,
            definition.decide,
            params,
            replace(execution, **spec["account_check"]),
            start,
            definition.latest,
        )
        real_metrics = summarize(real, periods)
        account = {
            "settings": spec["account_check"],
            "cagr": real_metrics["cagr"],
            "sharpe": real_metrics["sharpe"],
            "max_drawdown": real_metrics["max_drawdown"],
            "cagr_gap_vs_main_result": real_metrics["cagr"] - metrics["strategy"]["cagr"],
        }

    payload = {
        "payload_version": PAYLOAD_VERSION,
        "window": {
            "data_first": str(data.dates[0]),
            "first_decision": str(data.dates[start]),
            "last": str(data.dates[-1]),
            "whole_months_tested": int(len(months)),
        },
        "verdict": verdict_for(primary, base_name),
        "metrics": metrics,
        "benchmark_weights": {
            "buy_and_hold": 1.0,
            "exposure_matched": exposure,
            "volatility_matched": float(volatility_weight),
        },
        "inference": results,
        "sensitivity": tables,
        "subperiods": _subperiods(portfolios, sensitivity.get("split_dates", []), periods),
        "calendar_years": _calendar_years(portfolios),
        "walk_forward": forward,
        "account_check": account,
        "trade_dependence": trade_dependence(strategy, periods),
        "regimes": regime_table(data, strategy, hold, start),
        "size_check": size_check(data, strategy, start),
        "checks": {
            "lookahead": lookahead,
            "engines_agree": {k: engines[k] for k in ("passed", "tolerance", "points")},
        },
        "trials": trials,
    }
    decided = [int(r) for r in np.flatnonzero(~np.isnan(targets[:, 0])) if r >= start]
    if data.close.shape[1] == 1:
        decisions = [{"date": str(data.dates[r]), "target": float(targets[r, 0])} for r in decided]
    else:
        decisions = [
            {"date": str(data.dates[r]), "asset": data.symbols[c], "target": float(targets[r, c])}
            for r in decided
            for c in np.flatnonzero(targets[r])
        ]
    return Analysis(
        payload, portfolios, decisions, {"engine_gap": engines["largest_relative_gap"]}
    )
