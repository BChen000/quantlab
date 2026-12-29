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
        label, show = "Main test, average move after a crossing minus after a failed approach", lambda v: f"{v * 100:+.2f}%"
    else:
        label = f"Main test, Sharpe difference vs {_escape(inference.get('primary_benchmark', 'buy and hold'))} on monthly returns"
        show = lambda v: f"{v:+.3f}"
    return (
        f"- {label}: {show(test['difference'])} ({test.get('level', 0.95):.0%} interval {show(test['low'])} to "
        f"{show(test['high'])}, two-sided p = {test['p_value']:.3f})."
    )


def markdown(report: dict[str, Any]) -> str:
    result = report["result"]
    basis = sharpe_basis(report)
    experiment = report["experiment"]
    metrics = result["metrics"]
    power = result["inference"]["power"]
    lines = [
        f"# {report['run_id']}: {_escape(experiment['name'])}",
        "",
        f"**{result['verdict']['code'].capitalize()}.** {result['verdict']['text']}",
        "",
        f"- Hypothesis {report['hypothesis']['id']}: {_escape(report['hypothesis']['claim'])}",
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
    lines += _execution_lines(result)
    lines += ["", "## Assumptions and limits", ""]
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
    data = json.dumps({"report": report, "series": series}, ensure_ascii=False, allow_nan=False)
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
        writer.writerow(["date", *(f"{n}_value" for n in PORTFOLIOS), "strategy_weight", "cash_growth"])
        strategy = result.portfolios["strategy"]
        for row, day in enumerate(strategy.dates):
            writer.writerow(
                [
                    str(day),
                    *(f"{result.portfolios[n].equity[row]:.8f}" for n in PORTFOLIOS),
                    f"{strategy.weights[row].sum():.10f}",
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
