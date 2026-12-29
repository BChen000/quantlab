from __future__ import annotations

from typing import Any

from quantlab.db import connect
from quantlab.experiment import reproduce
from quantlab.paths import Paths, find_root

RUNS = tuple(f"R-{number:04d}" for number in range(1, 39))
REPLACED = {
    "R-0024": "E-0018", "R-0025": "E-0019", "R-0026": "E-0020", "R-0027": "E-0021", "R-0028": "E-0022", "R-0029": "E-0023",
    "R-0033": "E-0018", "R-0034": "E-0019", "R-0035": "E-0020", "R-0036": "E-0021", "R-0037": "E-0022", "R-0038": "E-0023",
}
HEADLINES = (
    ("Rule, return a year", "/metrics/strategy/cagr"),
    ("Rule, Sharpe", "/metrics/strategy/sharpe"),
    ("Rule, worst fall", "/metrics/strategy/max_drawdown"),
    ("Buy and hold, return a year", "/metrics/buy_and_hold/cagr"),
    ("Buy and hold, Sharpe", "/metrics/buy_and_hold/sharpe"),
    ("Main test, Sharpe difference", "/inference/primary_test/difference"),
    ("Main test, interval low", "/inference/primary_test/low"),
    ("Main test, interval high", "/inference/primary_test/high"),
    ("Main test, two-sided p", "/inference/primary_test/p_value"),
)
DETAILS = (
    "/inference/signal_shift_test/p_value",
    "/inference/no_trend_simulations/0/observed_sharpe_difference",
    "/inference/no_trend_simulations/0/p_value",
    "/inference/no_trend_simulations/1/p_value",
    "/inference/primary_test/p_value_one_sided",
    "/inference/deflated_active_sharpe/trials",
    "/inference/deflated_active_sharpe/probability_above_luck",
)


def show(value: Any) -> str:
    if value is None:
        return "gone"
    return f"{value:.6g}" if isinstance(value, float) else str(value) if not isinstance(value, list) else f"{len(value)} records"


def main() -> None:
    paths = Paths(find_root()).ensure()
    con = connect(paths.db)
    lines = [
        "# Numerical differences",
        "",
        "Made by `python tools/document_differences.py`. For each earlier run it does two things:",
        "",
        "1. Takes the original code out of Git, runs it on the saved data, and compares the result hash.",
        "2. Runs the current code and lists every value that differs by more than one part in a million.",
        "   It stops with an error if a difference has no documented reason.",
        "",
        "## Why values changed",
        "",
        "| Reason | Affects |",
        "|---|---|",
        "| **The opening fee now counts when trading at the signal close** (Codex F-0014) | Every figure of the 1927 to 2026 runs, by a tiny amount, and the same-close row of the SPY runs. SPY headline figures do not change, because SPY trades at the next open |",
        "| **Timing tests now replay the executed strategy** (Codex F-0001) | Signal shift and no-trend simulations |",
        "| **One-sided p-values now come from signed draws** (Codex F-0004, F-0011) | `p_value_one_sided` is replaced by `p_value_greater` and `p_value_less` |",
        "| **Trial records corrected** (Codex F-0002, F-0009 and self-audit S-01, S-02) | `trials` and the deflated Sharpe ratio |",
        "| Side tables fixed before version 1.0 was delivered | Cash haircut rows and the best-of-grid test in R-0001 and R-0002 |",
        "| **The timing shift no longer rotates the last signal** (Codex F-0015) | The signal shift p-value of every moving-average run |",
        "| **No range when two rules differ in too few months to test** (found while checking round 1) | Two comparison rows, in R-0009 and R-0011. Their first version showed a meaningless range of trillions |",
        "| **The timing test names the real return frequency** (Codex F-0018) | One label in the monthly US market runs. No number changes |",
        "| **Side tables fixed before version 1.4 was delivered** | R-0021 to R-0029: leaving out trades with a refilled account, and the largest workable size |",
        "| **The first comparison row shows the main test itself** (Codex F-0029) | The interval and p-value of one row in R-0022 and R-0031, and in the replaced opening-range runs. It was the same test with another random seed |",
        "| **An order at the open no longer uses the volume of the same day** (Codex F-0028) | Side tables of the SPY order tests with very large accounts. The headline figures do not change, because the limit never mattered there |",
        "| New field, version label | Values that did not exist before |",
        "",
        "No verdict changed. No parameter was changed or tuned.",
        "",
        "The twelve opening-range runs R-0024 to R-0029 and R-0033 to R-0038 used fill rules that version 1.5 replaced (Codex F-0031 to F-0045). The current code refuses them, so only their original code is run here. Their corrected experiments are E-0018 to E-0023, compared in [ROUND_3.md](ROUND_3.md).",
        "",
        "R-0015 to R-0020 repeat the six round 1 tests of R-0009 to R-0014 with the final version. Apart from the two comparison rows, their results are identical. R-0030 to R-0038 do the same for the nine experiments of round 2. R-0039 and R-0040 repeat the two daily ones of them, E-0009 and E-0010, with version 1.5.",
        "",
        "Largest change is relative to the larger of the two values, or to 0.1 for values smaller than that.",
        "",
    ]
    for run_id in RUNS:
        done = reproduce(con, paths, run_id)
        if done["unexplained"]:
            raise SystemExit(f"{run_id} has unexplained differences: {done['unexplained'][:3]}")
        original = done["original_code"]
        if not (original["done"] and original["identical"]):
            raise SystemExit(f"{run_id} does not replay with its original code: {original}")
        by_path = {d["path"]: d for d in done["corrected"]}
        groups: dict[str, list[dict[str, Any]]] = {}
        for item in done["corrected"]:
            groups.setdefault(item["why"], []).append(item)
        lines += [
            f"## {run_id}",
            "",
            f"Original code (commit `{done['git_commit'][:7]}`): the stored result matches **bit for bit**.",
            "",
        ]
        if done["fill_rules_replaced"]:
            lines += [f"The current code does not run it, because its fill rules were replaced. Corrected experiment: {REPLACED[run_id]}.", ""]
            print(run_id, "original code identical, fill rules replaced", flush=True)
            continue
        print(run_id, "original code identical, current code explained", flush=True)
        lines += [
            "| Reason | Values | Largest change |",
            "|---|---:|---:|",
        ]
        for why, items in sorted(groups.items()):
            numeric = [
                abs(i["new"] - i["old"]) / max(abs(i["old"]), abs(i["new"]), 0.1)
                for i in items
                if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (i["old"], i["new"]))
            ]
            size = f"{max(numeric):.2%}" if numeric else "-"
            lines.append(f"| {why.capitalize()} | {len(items)} | {size} |")
        moved = [(label, by_path[path]) for label, path in HEADLINES if path in by_path]
        lines.append("")
        if moved:
            lines += ["| Headline value | Original | Now |", "|---|---:|---:|"]
            lines += [f"| {label} | {d['old']:.8f} | {d['new']:.8f} |" for label, d in moved]
        else:
            lines.append("No headline value changed.")
        others = [f"| `{p[1:]}` | {show(by_path[p]['old'])} | {show(by_path[p]['new'])} |" for p in DETAILS if p in by_path]
        if others:
            lines += ["", "| Other value | Original | Now |", "|---|---:|---:|", *others]
        lines.append("")
    target = paths.root / "docs" / "NUMERICAL_DIFFERENCES.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    con.close()
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
