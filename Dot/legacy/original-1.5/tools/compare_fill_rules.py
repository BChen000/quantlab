from __future__ import annotations

import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path

PAIRS = (
    ("DOT-Y3.1, 00:00 UTC", "R-0033", "E-0018"),
    ("DOT-Y3.1, New York open", "R-0034", "E-0019"),
    ("DOT-Y3.2, wait for a close", "R-0035", "E-0020"),
    ("DOT-Y3.3, busy days only", "R-0036", "E-0021"),
    ("DOT-Y3.4, three entries", "R-0037", "E-0022"),
    ("DOT-Y3.5, hold to stop or target", "R-0038", "E-0023"),
)


def minutes_between(first: str, last: str) -> float:
    left, right = (datetime.fromisoformat(t.rstrip("Z")) for t in (first, last))
    return (right - left).total_seconds() / 60


def monthly_sharpe(folder: Path) -> float:
    with (folder / "series.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    ends = [r for r, after in zip(rows, rows[1:]) if r["date"][:7] != after["date"][:7]] + [rows[-1]]
    cash, level = 1.0, {}
    for row in rows:
        cash *= float(row["cash_growth"])
        level[row["date"]] = (float(row["strategy_value"]), cash)
    excess = []
    for before, now in zip(ends, ends[1:]):
        (a, c), (b, d) = level[before["date"]], level[now["date"]]
        excess.append(b / a - d / c)
    mean = sum(excess) / len(excess)
    return mean / math.sqrt(sum((x - mean) ** 2 for x in excess) / len(excess)) * math.sqrt(12)


def figures(root: Path, run_id: str) -> dict[str, float | str]:
    folder = root / "reports" / run_id
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    result, share = report["result"], report["experiment"]["spec"]["liquidity"]["max_participation"]
    used: dict[str, float] = defaultdict(float)
    limit: dict[str, tuple[float, float]] = {}
    stops: dict[str, list[str]] = defaultdict(list)
    with gzip.open(folder / "fills.csv.gz", "rt", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            used[row["time"]] += float(row["quantity"])
            volume = float(row["volume"])
            limit[row["time"]] = (share * min(volume, float(row["recent_volume"])), volume)
            if row["kind"] == "stop":
                stops[row["order"]].append(row["time"])
    with (folder / "orders.csv").open(newline="", encoding="utf-8") as handle:
        orders = list(csv.DictReader(handle))
    waits = [
        minutes_between(o.get("stop_bar") or min(stops[o["order"]]), max(stops[o["order"]]))
        for o in orders
        if o["how"] == "stop"
    ]
    net = [float(o["received"]) - float(o["spent"]) - float(o["fees"]) for o in orders]
    strategy, test = result["metrics"]["strategy"], result["inference"]["primary_test"]
    costs = result["execution"]["strategy"]["cost_bps_of_traded_value"]
    return {
        "Trades": f"{len(orders):,}",
        "Minutes above the shared limit": f"{sum(used[t] > limit[t][0] * (1 + 1e-9) for t in used):,}",
        "Largest share of a minute's volume": f"{max(used[t] / limit[t][1] for t in used):.1%}",
        "Stops that needed more than one minute": f"{sum(w > 0 for w in waits) / len(waits):.1%}",
        "Average extra minutes to finish a stop": f"{sum(waits) / len(waits):.2f}",
        "Average exposure": f"{strategy['average_exposure']:.2%}",
        "Fees, spread, impact, one way": " + ".join(f"{costs[k] / 100:.3f}%" for k in ("fees", "spread", "impact")),
        "Result of all trades in dollars": f"{sum(net):,.0f}",
        "Return a year (index)": f"{strategy['cagr']:.2%}",
        "Sharpe, daily returns": f"{strategy['sharpe']:.3f}",
        "Sharpe, monthly returns": f"{monthly_sharpe(folder):.3f}",
        "Main test, Sharpe gap": f"{test['difference']:+.3f} ({test['low']:+.3f} to {test['high']:+.3f})",
        "Main test, p": "<0.001" if test["p_value"] < 0.001 else f"{test['p_value']:.3f}",
        "Verdict": result["verdict"]["code"],
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    newest = {}
    for path in sorted((root / "reports").glob("R-*/report.json")):
        newest[json.loads(path.read_text(encoding="utf-8"))["experiment"]["id"]] = path.parent.name
    for name, before, experiment in PAIRS:
        after = newest[experiment]
        old, new = figures(root, before), figures(root, after)
        print(f"**{name}**\n\n| | {before}, version 1.4 | {after}, version 1.5 |\n|---|---:|---:|")
        for key in old:
            print(f"| {key} | {old[key]} | {new[key]} |")
        print()


if __name__ == "__main__":
    main()
