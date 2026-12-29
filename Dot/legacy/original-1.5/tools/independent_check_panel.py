from __future__ import annotations

import bz2
import csv
import datetime as dt
import gzip
import io
import json
import math
import sys
from pathlib import Path

NAMES = ("NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other")


def eigen(matrix):
    size = len(matrix)
    a = [row[:] for row in matrix]
    v = [[float(i == j) for j in range(size)] for i in range(size)]
    for _ in range(100):
        if sum(a[i][j] ** 2 for i in range(size) for j in range(i)) < 1e-26:
            break
        for p in range(size - 1):
            for q in range(p + 1, size):
                if abs(a[p][q]) < 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1 if theta >= 0 else -1) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                s = t * c
                for k in range(size):
                    x, y = a[k][p], a[k][q]
                    a[k][p], a[k][q] = c * x - s * y, s * x + c * y
                for k in range(size):
                    x, y = a[p][k], a[q][k]
                    a[p][k], a[q][k] = c * x - s * y, s * x + c * y
                for k in range(size):
                    x, y = v[k][p], v[k][q]
                    v[k][p], v[k][q] = c * x - s * y, s * x + c * y
    order = sorted(range(size), key=lambda i: -a[i][i])
    return [[v[k][i] for k in range(size)] for i in order]


def mean(values):
    return sum(values) / len(values)


def deviation(values):
    m = mean(values)
    return math.sqrt(sum((x - m) ** 2 for x in values) / (len(values) - 1))


def scores(window, p):
    count, rows = len(window[0]), len(window)
    part = range(rows - p["formation_months"], rows - p["skip_months"])
    if p["score"] != "residual":
        out = []
        for i in range(count):
            logs = [math.log(1 + window[t][i]) for t in part]
            out.append(sum(logs) / (deviation(logs) if p["score"] == "scaled" else 1.0))
        return out
    columns = [[window[t][i] for t in range(rows)] for i in range(count)]
    scaled = [[(x - mean(c)) / deviation(c) for x in c] for c in columns]
    matrix = [[sum(x * y for x, y in zip(scaled[i], scaled[j])) / (rows - 1) for j in range(count)] for i in range(count)]
    vectors = eigen(matrix)[: p["components"]]
    left = [c[:] for c in scaled]
    for v in vectors:
        factor = [sum(v[i] * scaled[i][t] for i in range(count)) for t in range(rows)]
        for i in range(count):
            for t in range(rows):
                left[i][t] -= v[i] * factor[t]
    out = []
    for i in range(count):
        kept = [left[i][t] for t in part]
        out.append(sum(kept) / deviation(kept))
    return out


def weights(returns, last, p):
    window = returns[last - p["window_months"] : last]
    found = scores(window, p)
    if p["direction"] == "reversal":
        found = [-x for x in found]
    best = sorted(range(len(found)), key=lambda i: (-found[i], i))[: p["picks"]]
    return [1 / p["picks"] if i in best else 0.0 for i in range(len(found))]


def growth_series(returns, bills, plan, first, cost):
    worth, value, held = [], 1.0, [0.0] * len(returns[0])
    for month in range(first, len(returns) + 1):
        target = plan(month)
        after = value
        for _ in range(200):
            after = value - cost * sum(abs(t * after - h) for t, h in zip(target, held))
        worth.append(after if worth else value)
        if month < len(returns):
            held = [t * after * (1 + r) for t, r in zip(target, returns[month])]
            value = sum(held) + after * (1 - sum(target)) * (1 + bills[month])
    return worth


def main():
    root = Path(__file__).resolve().parents[1]
    failed = 0
    for run_id in sys.argv[1:]:
        report = json.loads((root / "reports" / run_id / "report.json").read_text(encoding="utf-8"))
        spec, result = report["experiment"]["spec"], report["result"]
        payload = gzip.decompress((root / "data" / "raw" / f"{report['data']['asset']['raw_sha256']}.gz").read_bytes())
        rows = list(csv.DictReader(io.StringIO(bz2.decompress(payload).decode("ascii"))))
        if spec["window"]["end"]:
            rows = [r for r in rows if r["dates"][:7] <= spec["window"]["end"][:7]]
        returns = [[float(r[n]) for n in NAMES] for r in rows]
        bills = [float(r["RF"]) for r in rows]
        params = next(t["params"] for t in result["trials"] if t["is_primary"])
        first = params["window_months"]
        begin = dt.date.fromisoformat(rows[first - 1]["dates"][:10])
        begin = (begin.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        checks = [("first decision", float(begin.toordinal()), float(dt.date.fromisoformat(result["window"]["first_decision"]).toordinal()))]
        cost = (spec["execution"]["half_spread_bps"] + spec["execution"]["slippage_bps"]) / 1e4
        plans = {"strategy": (params, result["metrics"]["strategy"]), "buy_and_hold": (None, result["metrics"]["buy_and_hold"])}
        for rival in result["inference"]["rivals"]:
            plans[rival["name"]] = (rival["params"], rival)
        gaps = {}
        for name, (p, expected) in plans.items():
            table = {m: [1 / 12] * 12 if p is None else weights(returns, m, p) for m in range(first, len(returns) + 1)}
            worth = growth_series(returns, bills, table.__getitem__, first, cost)
            excess = [b / a - 1 - bills[first + k] for k, (a, b) in enumerate(zip(worth, worth[1:]))]
            last = dt.date.fromisoformat(result["window"]["last"])
            years = (last - begin).days / 365.25
            peak, deepest = 0.0, 0.0
            for value in worth:
                peak = max(peak, value)
                deepest = min(deepest, value / peak - 1)
            gaps[name] = mean(excess) / math.sqrt(sum((x - mean(excess)) ** 2 for x in excess) / len(excess)) * math.sqrt(12)
            checks += [
                (f"{name}: return a year", (worth[-1] / worth[0]) ** (1 / years) - 1, expected["cagr"]),
                (f"{name}: Sharpe ratio", mean(excess) / deviation(excess) * math.sqrt(12), expected["sharpe"]),
                (f"{name}: worst fall", deepest, expected["max_drawdown"]),
            ]
        rival = result["inference"]["primary_benchmark"]
        checks.append(("main test: Sharpe gap", gaps["strategy"] - gaps[rival], result["inference"]["primary_test"]["difference"]))
        print(run_id)
        for label, ours, theirs in checks:
            ok = abs(ours - theirs) <= 1e-7 * max(1.0, abs(theirs))
            failed += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {label[:60]:60s} {ours: .8f} report {theirs: .8f}")
    print("Independent check passed." if not failed else f"{failed} numbers disagree.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
