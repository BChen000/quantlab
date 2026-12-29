from __future__ import annotations

import csv
import gzip
import json
from importlib import resources
from pathlib import Path
from typing import Any

from .analysis import PORTFOLIOS, Analysis
from .canon import pretty_json
from .paths import Paths

LABELS = {
    "strategy": "Strategy",
    "buy_and_hold": "Buy and hold",
    "exposure_matched": "Same average exposure",
    "volatility_matched": "Same volatility",
}


def _percent(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value * 100:.{digits}f}%"


def _escape(text: str) -> str:
    return text.replace("|", "\\|").replace("<", "&lt;").replace("\n", " ")


def _rival_range(rival: dict[str, Any]) -> str:
    if rival["p_value"] is None:
        return f"(only {rival['months_that_differ']} months differ, too few to test) | – "
    if rival.get("months_that_differ") == 0:
        return "(the same in every month) | – "
    return f"({rival['low']:+.3f} to {rival['high']:+.3f}) | {rival['p_value']:.3f}"


def sharpe_basis(report: dict[str, Any]) -> str:
    monthly = report["data"]["asset"]["meta"].get("calendar") == "monthly"
    return "monthly returns" if monthly else "daily returns"


def _main_test_line(inference: dict[str, Any]) -> str:
    test = inference["primary_test"]
    if inference.get("primary_unit") == "return":
        label, show = "Main test, average move after a crossing minus after a failed approach", lambda v: 'undefined' if v is None else f"{v * 100:+.2f}%"
    else:
        label = f"Main test, Sharpe difference vs {_escape(inference.get('primary_benchmark', 'buy and hold'))} on monthly returns"
        show = lambda v: 'undefined' if v is None else f"{v:+.3f}"
    return (
        f"- {label}: {show(test['difference'])} ({test.get('level', 0.95):.0%} interval {show(test['low'])} to "
        f"{show(test['high'])}, two-sided p = {_p(test['p_value'])})."
    )



def _p(value: float | None) -> str:
    return "undefined / not applicable" if value is None else f"{value:.4g}"


def _status_lines(report: dict[str, Any]) -> list[str]:
    state = report.get("reporting")
    if not state:
        return ["- Reproduction: no frozen review-status snapshot in this legacy report.",
                "- Multiplicity-adjusted evidence: not recorded in this legacy report; see current dashboard."]
    stat = state["statistics"]
    mult = stat["multiplicity"]
    net = state["net_performance"]
    ci = stat["confidence_interval"]
    interval = "undefined" if ci is None else f"{stat['confidence_level']:.0%} interval [{ci[0]:+.4g}, {ci[1]:+.4g}]"
    return [
        f"- Reproduction ({state['as_of']}): {_escape(state['reproduction']['status'])}. This is not proof of an edge.",
        f"- Statistical evidence ({stat['stage']}, {stat['track']}): {_escape(stat['status'])}. "
        f"Primary benchmark: {_escape(stat['benchmark'])}; raw two-sided p = {_p(stat['raw_two_sided_p'])}; {interval}; "
        f"{_escape(stat.get('comparison_basis', 'comparison basis not recorded'))}; "
        f"primary observations = {stat['primary_periods'] if stat['primary_periods'] is not None else 'unknown'}.",
        f"- Search family: {mult['family_size']} ideas, selected run {mult['selected_run'] or 'none'}, "
        f"within-idea adjusted p = {_p(mult['selection_adjusted_p'])}, BY = {_p(mult['by_adjusted_p'])}, "
        f"Holm = {_p(mult['holm_adjusted_p'])}, alpha = {mult['family_alpha']:.4g}. "
        "Adjustment refers to the selected hypothesis-stage run, not every experiment.",
        f"- Net economic performance: {net['status']} ({net['basis']}); annual return {_percent(net['strategy_cagr'])}, "
        f"annual cost {_percent(net['strategy_cost_per_year'], 3)}. Holding reference {_percent(net['buy_and_hold_cagr'])}.",
        "- This is the immutable completion snapshot; current corrections and later independent reviews appear on the dashboard.",
    ]


def freshness_lines(report: dict[str, Any]) -> list[str]:
    data = report.get("data", {})
    stop = report.get("result", {}).get("window", {}).get("last", "9999-12")
    begin = report.get("result", {}).get("window", {}).get("data_first", "0000-00")
    cash = data.get("cash_notes", {})
    carried = [m for m in cash.get("months_carried_forward", []) if begin[:7] <= m <= stop[:7]]
    lines = []
    if carried:
        source = data.get("cash", {})
        last = cash.get("bill_last_month", "unknown")
        details = {m["month"]: m for m in cash.get("carried_month_details", [])}
        def age(m):
            if m in details:
                return details[m]["age_months"]
            if last == "unknown":
                return "unknown"
            a, b = map(int, m.split("-"))
            x, y = map(int, last.split("-"))
            return 12 * (a - x) + b - y
        ages = ", ".join(f"{m} ({age(m)} months old)" for m in carried)
        lines.append(f"Carried Treasury bill rates: {source.get('provider', 'unknown provider')} "
                     f"{source.get('symbol', '')}; source month {last}; {ages}. Not observed monthly rates.")
    asset = data.get("asset", {})
    minutes = data.get("minutes")
    if minutes:
        meta = minutes.get("meta", {})
        age = meta.get("carried_mark_age")
        line = f"Minute-price source: {minutes.get('provider', 'unknown')} {minutes.get('symbol', '')}. "
        line += "Zero-volume prices are carried marks, not transaction prices. "
        if age:
            max_age = age.get("max_known_age_minutes")
            line += (f"Full snapshot: {age.get('carried_minutes')} carried minutes; "
                     f"maximum known age {max_age if max_age is not None else 'unknown'} minutes; "
                     f"{age.get('leading_age_unknown_minutes')} leading minutes have unknown age.")
        else:
            line += "Age unknown in this legacy metadata."
        lines.append(line)
    elif str(asset.get("provider", "")).startswith("bitstamp"):
        meta = asset.get("meta", {})
        opens = meta.get("stale_00_05_open_dates")
        closes = meta.get("stale_daily_close_dates")
        known = f"{len(opens)} carried 00:05 opens; {len(closes)} carried closes in the full snapshot." if opens is not None and closes is not None else "Opening-minute freshness unknown in this legacy snapshot."
        lines.append(f"Daily-price source: {asset.get('provider')} {asset.get('symbol', '')}. {known} "
                     "Daily aggregation cannot establish transaction price freshness or carried age without the source minutes; this is a timing/fill proxy, not proof of execution.")
    return lines



def diagnostic_lines(report: dict[str, Any]) -> list[str]:
    result = report["result"]
    lines = []
    match = result.get("benchmark_match")
    if match:
        lines.append(
            f"Exposure comparator: {match['kind']}; {match['exposure_basis']}. "
            f"Strategy {_percent(match['strategy_average_exposure'], 4)}, comparator "
            f"{_percent(match['comparator_average_exposure'], 4)}, error "
            f"{_percent(match['match_error'], 4)}, tolerance {_percent(match['absolute_tolerance'], 4)}; "
            f"within tolerance: {match['matched_within_tolerance']}; own costs included: {match['costs_included']}."
        )
    shift = result.get("inference", {}).get("clock_control")
    if shift and "shift_outcomes" in shift:
        reason = shift.get("p_value_reason")
        lines.append(f"Clock shift comparison: {shift['comparison']}; raw mean values are descriptive; "
                     f"paired mean gap {_p(shift.get('average_paired_difference_bps'))} bps, p = {_p(shift.get('p_value'))}."
                     + (f" Reason: {reason}." if reason else ""))
        for row in shift["shift_outcomes"]:
            lines.append(
                f"Shift {row['shift']}: {len(row['scheduled_sessions'])} scheduled, {len(row['eligible_sessions'])} eligible, "
                f"{row['entry_attempts']} entry attempts, {row['positions_entered']} entered, "
                f"{len(row['missed_scheduled_sessions'])} missed scheduled entries, {row['completed_trades']} completed, "
                f"{row['paired_completed_trades']} completed pairs, {len(row['residual_inventory'])} residuals; "
                f"paired gap {_p(row['paired_difference_bps'])} bps. Reasons: "
                + (", ".join(f"{key} ({len(values)})" for key, values in sorted(row["reasons"].items())) or "none")
                + ". Exact session dates and residual quantities are in report.json."
            )
    return lines

def markdown(report: dict[str, Any]) -> str:
    result = report["result"]
    basis = sharpe_basis(report)
    experiment = report["experiment"]
    metrics = result["metrics"]
    power = result["inference"]["power"]
    lines = [
        f"# {report['run_id']}: {_escape(experiment['name'])}",
        "",
        f"**Raw main-test verdict: {result['verdict']['code'].capitalize()}.** {result['verdict']['text']}",
        "",
        f"- Hypothesis {report['hypothesis']['id']}: {_escape(report['hypothesis']['claim'])}",
        *_status_lines(report),
        *(["- **Timing proxy, not a direct test of the original signal.**"] if "proxy" in experiment["name"].lower() else []),
        *(
            [f"- **Reference history, not a tradable result:** {experiment['track_reason']}."]
            if experiment.get("track") == "reference"
            else []
        ),
        f"- Stage: {experiment['stage']}. Evidence grade {experiment['evidence_grade']}: "
        f"{experiment['grade_reason']}.",
        f"- Window: {result['window']['first_decision']} to {result['window']['last']}, "
        f"{result['window']['whole_months_tested']} whole months.",
        _main_test_line(result["inference"]),
        f"- Smallest difference this sample can detect: {_percent(power['smallest_detectable_difference'])}."
        if result["inference"].get("primary_unit") == "return"
        else f"- Smallest Sharpe difference this sample can detect: {power['smallest_detectable_difference']:.2f}.",
        *_funding_line(result),
        "",
        "| After costs | " + " | ".join(LABELS[name] for name in PORTFOLIOS) + " |",
        "|---|" + "---:|" * len(PORTFOLIOS),
    ]
    layout = (
        ("Return a year", "cagr", lambda v: _percent(v)),
        ("Volatility", "volatility", lambda v: _percent(v)),
        (f"Sharpe, {basis}", "sharpe", lambda v: f"{v:.3f}"),
        (f"Sortino, {basis}", "sortino", lambda v: f"{v:.3f}"),
        ("Worst fall", "max_drawdown", lambda v: _percent(v, 1)),
        ("Average exposure", "average_exposure", lambda v: _percent(v, 1)),
        ("One-way turnover a year", "turnover_one_way_per_year", lambda v: _percent(v, 1)),
        ("Cost a year", "cost_drag_per_year", lambda v: _percent(v, 3)),
    )
    for label, key, show in layout:
        lines.append(f"| {label} | " + " | ".join(show(metrics[n][key]) for n in PORTFOLIOS) + " |")
    monthly = result["inference"].get("monthly_sharpe")
    if monthly and basis != "monthly returns":
        lines.append("| Sharpe, monthly returns | " + " | ".join(f"{monthly[n]:.3f}" for n in PORTFOLIOS) + " |")
    rivals = result["inference"].get("rivals", [])
    if rivals:
        lines += [
            "",
            f"| Other rule | Return a year | Sharpe, {basis} | Worst fall | Sharpe gap to it, monthly returns | p |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        lines += [
            f"| {_escape(r['name'])} | {_percent(r['cagr'])} | {r['sharpe']:.3f} | {_percent(r['max_drawdown'], 1)} "
            f"| {r['sharpe_difference']:+.3f} {_rival_range(r)} |"
            for r in rivals
        ]
    for name in PORTFOLIOS:
        regression = metrics[name]
        if "alpha_t_stat" in regression:
            reason = regression.get("alpha_inference_reason")
            lines += ["", f"- {LABELS[name]}: Secondary alpha regression (not the primary test): alpha {_percent(regression.get('alpha_per_year'))}; "
                        f"t = {_p(regression.get('alpha_t_stat'))}, p = {_p(regression.get('alpha_p_value'))}."
                        + (f" Reason: {_escape(reason)}." if reason else "")]
    event_info = result["inference"].get("event_study", {})
    event_freshness = event_info.get("price_freshness")
    if event_freshness:
        n = event_freshness["events_with_carried_endpoint"]
        total = event_freshness["event_count"]
        lines += [f"- Event endpoint freshness: {n if n is not None else 'unknown'} of {total} events have a carried 00:05 mark. "
                  + (event_freshness.get("reason") or "Carried marks are not transaction prices.")]
    adjusted = result["inference"].get("event_study", {}).get("adjusted_for_likeness", {})
    if adjusted:
        lines += [f"- Secondary adjusted event regression: t = {_p(adjusted.get('t_stat'))}; "
                    f"reason: {_escape(str(adjusted.get('reason') or 'none recorded'))}."]
    lines += _execution_lines(result)
    if diagnostic_lines(report):
        lines += ["", "## Comparator and shift diagnostics", ""]
        lines += [f"- {_escape(line)}" for line in diagnostic_lines(report)]
    lines += ["", "## Assumptions and limits", ""]
    lines += [f"- {_escape(line)}" for line in freshness_lines(report)]
    lines += [f"- {_escape(note)}" for note in experiment["spec"]["notes"]]
    lines += [
        "",
        "## Reproduce",
        "",
        "```",
        f"quantlab reproduce {report['run_id']}",
        "```",
        "",
        f"Result hash `{report['result_sha256']}`. Full numbers are in `report.json`, daily values in "
        "`series.csv`, decisions in `decisions.csv`."
        + " The series records strategy_weight (end mark) and strategy_exposure (minute-opening inventory average where available; otherwise the engine's existing weight convention)."
        + (" Orders are in `orders.csv` and every fill in `fills.csv.gz`." if result.get("engine") == "orders" else ""),
        "",
    ]
    return "\n".join(lines)


def _funding_line(result: dict[str, Any]) -> list[str]:
    money = result.get("funding")
    if not money:
        return []
    return [
        f"- The account is brought back to the same size every day, so returns and falls are an index, not one account's "
        f"money. In dollars the trades made {money['net_result_dollars']:+,.0f} in total, and up to "
        f"{money['most_money_added_dollars']:,.0f} of new money was needed."
    ]


def _execution_lines(result: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    capacity = result.get("capacity")
    if capacity:
        lines += ["", "| Account size, kept constant | Return a year | Sharpe | Impact, one way |", "|---:|---:|---:|---:|"]
        for row in capacity["rows"]:
            impact = row["costs"]["impact"]
            shown = "n/a" if impact is None else f"{impact / 100:.2f}%"
            lines.append(f"| ${row['capital']:,.0f} | {_percent(row['cagr'])} | {row['sharpe']:.3f} | {shown} |")
    trades = result.get("trade_dependence")
    if trades and trades["trades"] > 1:
        lines += ["", "How concentrated the result is, with all other fills unchanged:", ""]
        lines += ["| Trades left out | Return a year | Sharpe |", "|---|---:|---:|"]
        lines.append(f"| None ({trades['trades']} trades) | {_percent(trades['all_trades']['cagr'])} | {trades['all_trades']['sharpe']:.3f} |")
        for row in trades["rows"]:
            lines.append(f"| {row['removed'].capitalize()} {row['count']} | {_percent(row['cagr'])} | {row['sharpe']:.3f} |")
    return lines


def _read_series(path: Path) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8") as handle:
        table = list(csv.DictReader(handle))
    series: dict[str, Any] = {"dates": [row["date"] for row in table]}
    for name in PORTFOLIOS[:3]:
        values = [float(row[f"{name}_value"]) for row in table]
        series[name] = [float(f"{v / values[0]:.6g}") for v in values]
    return series


def html(report: dict[str, Any], series: dict[str, Any]) -> str:
    data = json.dumps({"report": report, "series": series, "freshness": freshness_lines(report), "diagnostic_lines": diagnostic_lines(report)}, ensure_ascii=False, allow_nan=False)
    safe = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    template = resources.files("quantlab").joinpath("templates", "report.html").read_text("utf-8")
    return template.replace("__DATA__", safe)


def render(folder: Path) -> None:
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    (folder / "report.md").write_text(markdown(report), encoding="utf-8")
    (folder / "report.html").write_text(html(report, _read_series(folder / "series.csv")), encoding="utf-8")


def write_reports(paths: Paths, report: dict[str, Any], result: Analysis) -> None:
    folder = paths.reports / report["run_id"]
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "report.json").write_text(pretty_json(report), encoding="utf-8")
    with (folder / "series.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", *(f"{n}_value" for n in PORTFOLIOS), "strategy_weight", "strategy_exposure", "cash_growth"])
        strategy = result.portfolios["strategy"]
        for row, day in enumerate(strategy.dates):
            writer.writerow(
                [
                    str(day),
                    *(f"{result.portfolios[n].equity[row]:.8f}" for n in PORTFOLIOS),
                    f"{strategy.weights[row].sum():.10f}",
                    f"{strategy.exposure[row].sum():.10f}",
                    f"{strategy.cash_growth[row]:.12f}",
                ]
            )
    with (folder / "decisions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        several = any("asset" in item for item in result.decisions)
        writer.writerow(["decision_date", "target_weight", *(["asset"] if several else [])])
        for item in result.decisions:
            writer.writerow([item["date"], f"{item['target']:.10f}", *([item["asset"]] if several else [])])
    for name, table in (result.logs or {}).items():
        if name == "fills":
            text = table.to_csv(index=False, float_format="%.12g", lineterminator="\n")
            (folder / "fills.csv.gz").write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
        else:
            table.to_csv(folder / f"{name}.csv", index=False, float_format="%.12g", lineterminator="\n")
    render(folder)
