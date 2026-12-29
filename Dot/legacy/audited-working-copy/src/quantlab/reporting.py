from __future__ import annotations

import json
import math
import sqlite3
from typing import Any

from .accounting import idea_report
from .canon import utc_now


def finite(value: Any) -> bool:
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def evidence_summary(
    con: sqlite3.Connection, run: dict[str, Any], accounting: dict[str, Any] | None = None,
    primary: dict[str, Any] | None = None, as_of: str | None = None,
) -> dict[str, Any]:
    accounting = idea_report(con) if accounting is None else accounting
    run_id = run["id"]
    row = con.execute("SELECT * FROM run_tests WHERE run_id = ?", (run_id,)).fetchone()
    spec = json.loads(con.execute("SELECT spec_json FROM experiments WHERE id = ?", (run["experiment_id"],)).fetchone()[0])
    primary = primary or {}
    raw_p = primary.get("p_value", row["p_two_sided"] if row else None)
    estimate = primary.get("difference", row["estimate"] if row else None)
    low = primary.get("low", row["low"] if row else None)
    high = primary.get("high", row["high"] if row else None)
    alpha = primary.get("alpha", row["alpha"] if row else None)
    raw_valid = all(finite(v) for v in (raw_p, estimate, low, high, alpha)) and 0 <= raw_p <= 1 and 0 < alpha < 1 and low <= high
    metric = spec["inference"]["primary_metric"]
    benchmark = "buy and hold"
    if metric == "event_return_difference":
        benchmark = "failed approaches"
    elif metric == "sharpe_difference_vs_first_rival":
        benchmark = spec["rivals"][0]["name"]
    selected = next((r for r in accounting["ideas"] if r["hypothesis"] == run["hypothesis_id"] and r["stage"] == run["stage"]), None)
    multiplicity = {
        "method": "BY (Benjamini–Yekutieli); Holm also shown",
        "family_size": accounting["ideas_corrected_for"],
        "family_alpha": accounting["alpha"],
        "selected_run": selected["best_run"] if selected else None,
        "selection_adjusted_p": None, "by_adjusted_p": None, "holm_adjusted_p": None,
        "survives": None,
    }
    status = "primary test undefined" if not raw_valid else "not selected for hypothesis-stage correction"
    if run["track"] == "reference":
        status = "reference only; excluded from evidence"
    elif raw_valid and selected and selected["best_run"] == run_id:
        multiplicity.update(
            selection_adjusted_p=selected["p_value"], by_adjusted_p=selected["by"],
            holm_adjusted_p=selected["holm"], survives=selected["survives"]
        )
        if not selected["survives"]:
            status = "does not survive multiplicity correction"
        elif run["verdict"] != "supported":
            status = "no supported positive effect"
        elif run["stage"] != "confirmatory" or run["evidence_grade"] not in ("A", "B"):
            status = "exploratory signal; fresh test needed"
        else:
            status = "statistical evidence on fresh data; not a trading approval"
    reviews = [dict(r) for r in con.execute(
        "SELECT reviewer, verdict, reproduced, created_at FROM reviews WHERE run_id = ? ORDER BY id", (run_id,)
    )]
    reports_match = [bool(r["reproduced"]) for r in reviews]
    reproduction = (
        "no independent reproduction recorded" if not reviews else
        "mixed reproduction results" if any(reports_match) and not all(reports_match) else
        "independent reproduction reported" if all(reports_match) else
        "not independently reproduced"
    )
    trial = con.execute("SELECT periods FROM trials WHERE run_id = ? AND is_primary = 1", (run_id,)).fetchone()
    begin = con.execute("SELECT first_date, last_date FROM window_openings WHERE experiment_id = ? ORDER BY id LIMIT 1", (run["experiment_id"],)).fetchone()
    return {
        "as_of": as_of or utc_now(),
        "scope": "current hypothesis-stage selection; immutable run reports freeze this at completion",
        "reproduction": {"status": reproduction, "reviews": reviews},
        "statistics": {
            "status": status,
            "track": run["track"], "track_reason": run["track_reason"], "stage": run["stage"],
            "timing_proxy": "proxy" in spec.get("name", "").lower(),
            "grade": run["evidence_grade"], "metric": metric, "benchmark": benchmark,
            "comparison_basis": ("event contrast, not net trading performance" if metric == "event_return_difference"
                                 else "Sharpe risk-adjusted at observed exposures, not a common-risk or exposure-matched test"
                                 if metric == "sharpe_difference_vs_first_rival"
                                 else "Sharpe comparison at observed exposures"),
            "raw_verdict": run["verdict"],
            "raw_two_sided_p": raw_p if raw_valid else None,
            "estimate": estimate if finite(estimate) else None,
            "confidence_interval": [low, high] if raw_valid else None,
            "confidence_level": 1 - alpha if raw_valid else None,
            "primary_periods": primary.get("periods_used"),
            "performance_trial_periods": trial["periods"] if trial else None,
            "window": dict(begin) if begin else None,
            "multiplicity": multiplicity,
        },
    }


def net_performance(metrics: dict[str, dict[str, Any]], track: str) -> dict[str, Any]:
    strategy = metrics.get("strategy", {})
    hold = metrics.get("buy_and_hold", {})
    cagr = strategy.get("cagr")
    return {
        "status": ("unavailable" if not finite(cagr) else "loss" if cagr < 0 else "gain" if cagr > 0 else "flat"),
        "basis": "reference simulation, not executable" if track == "reference" else "simulated after costs; no trading approval",
        "strategy_cagr": cagr,
        "buy_and_hold_cagr": hold.get("cagr"),
        "strategy_cost_per_year": strategy.get("cost_drag_per_year"),
        "buy_and_hold_cost_per_year": hold.get("cost_drag_per_year"),
    }

