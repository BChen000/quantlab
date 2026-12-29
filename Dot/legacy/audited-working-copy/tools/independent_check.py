from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import json
import math
import sys
import zipfile
from calendar import monthrange
from pathlib import Path

TOLERANCE = 1e-6


def raw_bytes(root: Path, digest: str) -> bytes:
    return gzip.decompress((root / "data" / "raw" / f"{digest}.gz").read_bytes())


def read_bills(payload: bytes) -> tuple[dict[tuple[int, int], float], dict[tuple[int, int], float]]:
    market, bills = {}, {}
    for row in csv.DictReader(io.StringIO(payload.decode())):
        year, month = map(int, row["month"].split("-"))
        market[year, month] = float(row["market_return"]) / 100
        bills[year, month] = float(row["risk_free_rate"]) / 100
    return market, bills


def read_lean(payload: bytes) -> list[dict[str, float]]:
    archive, factors = payload.rsplit(b"\0", 1)
    with zipfile.ZipFile(io.BytesIO(archive)) as box:
        lines = box.read("spy.csv").decode().split()
    bars = []
    for line in [" ".join(lines[i : i + 2]) for i in range(0, len(lines), 2)]:
        stamp, o, _, _, c, _ = line.split(",")
        day = dt.date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
        bars.append({"day": day, "open": int(o) / 1e4, "close": int(c) / 1e4, "dividend": 0.0})
    table = [r.split(",") for r in factors.decode().split()]
    for now, after in zip(table, table[1:]):
        if now[1] == after[1]:
            continue
        last = dt.date(int(now[0][:4]), int(now[0][4:6]), int(now[0][6:8]))
        for i, bar in enumerate(bars):
            if bar["day"] > last:
                if i > 0:
                    bar["dividend"] = round(float(now[3]) * (1 - float(now[1]) / float(after[1])), 4)
                break
    return bars


def read_yahoo(payload: bytes, last: dt.date) -> list[dict[str, float]]:
    result = json.loads(payload)["chart"]["result"][0]
    offset = dt.timezone.utc
    quote = result["indicators"]["quote"][0]
    paid = {}
    for item in result.get("events", {}).get("dividends", {}).values():
        paid[dt.datetime.fromtimestamp(item["date"], offset).date()] = item["amount"]
    bars = {}
    for stamp, o, c in zip(result["timestamp"], quote["open"], quote["close"]):
        day = dt.datetime.fromtimestamp(stamp, offset).date()
        if c is not None and day <= last:
            bars[day] = {"day": day, "open": o, "close": c, "dividend": paid.get(day, 0.0)}
    return [bars[d] for d in sorted(bars)]


def cash_factor(bills: dict[tuple[int, int], float], first: dt.date, last: dt.date) -> float:
    newest = max(bills)
    total = 0.0
    day = first
    while day < last:
        day += dt.timedelta(days=1)
        key = (day.year, day.month)
        rate = bills[key] if key in bills else bills[newest]
        total += math.log1p(rate) / monthrange(day.year, day.month)[1]
    return math.exp(total)


def daily_strategy(bars, bills, cost, weight=None):
    index = [1.0]
    for a, b in zip(bars, bars[1:]):
        index.append(index[-1] * (b["close"] + b["dividend"]) / a["close"])
    ends = [i for i in range(len(bars) - 1) if bars[i]["day"].month != bars[i + 1]["day"].month]
    final_day = bars[-1]["day"]
    if final_day.day == monthrange(final_day.year, final_day.month)[1]:
        ends.append(len(bars) - 1)
    signal = {}
    for k in range(11, len(ends)):
        window = [index[i] for i in ends[k - 11 : k + 1]]
        signal[ends[k]] = 1.0 if window[-1] > sum(window) / 12 else 0.0
    start = ends[11]
    wealth_stock, wealth_cash = 0.0, 1.0
    path, cash_path = [1.0], []
    pending = signal[start]
    for i in range(start + 1, len(bars)):
        growth = cash_factor(bills, bars[i - 1]["day"], bars[i]["day"])
        wealth_cash *= growth
        wealth_stock *= (bars[i]["open"] + bars[i]["dividend"]) / bars[i - 1]["close"]
        if pending is not None:
            goal = pending if weight is None else weight
            total = wealth_stock + wealth_cash
            after = total
            for _ in range(60):
                after = total - cost * abs(goal * after - wealth_stock)
            wealth_stock, wealth_cash = goal * after, (1 - goal) * after
            pending = None
        wealth_stock *= bars[i]["close"] / bars[i]["open"]
        path.append(wealth_stock + wealth_cash)
        cash_path.append(growth)
        pending = signal.get(i, pending)
    days = [b["day"] for b in bars[start:]]
    return days, path, cash_path


def monthly_strategy(market, bills, cost, weight=None, count_opening_fee=True):
    keys = sorted(market)
    index = [1.0]
    for key in keys:
        index.append(index[-1] * (1 + market[key]))
    stock, cash = 0.0, 1.0
    path, cash_path, days = [1.0], [], []
    for k in range(11, len(index)):
        year, month = keys[k - 1]
        days.append(dt.date(year, month, monthrange(year, month)[1]))
        if k > 11:
            stock *= 1 + market[keys[k - 1]]
            cash *= 1 + bills[keys[k - 1]]
            cash_path.append(1 + bills[keys[k - 1]])
        goal = (1.0 if index[k] > sum(index[k - 11 : k + 1]) / 12 else 0.0) if weight is None else weight
        total = stock + cash
        after = total
        for _ in range(60):
            after = total - cost * abs(goal * after - stock)
        stock, cash = goal * after, (1 - goal) * after
        if k > 11:
            path.append(after)
        else:
            path[0] = 1.0 if count_opening_fee else after
    return days, path, cash_path


def summary(days, path, cash_path, periods):
    years = (days[-1] - days[0]).days / 365.25
    excess = [b / a - 1 - (g - 1) for a, b, g in zip(path, path[1:], cash_path)]
    mean = sum(excess) / len(excess)
    spread = math.sqrt(sum((x - mean) ** 2 for x in excess) / (len(excess) - 1))
    peak, worst = 0.0, 0.0
    for value in path:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return {
        "cagr": (path[-1] / path[0]) ** (1 / years) - 1,
        "sharpe": mean / spread * math.sqrt(periods),
        "max_drawdown": worst,
    }


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    run_id = sys.argv[1] if len(sys.argv) > 1 else "R-0001"
    report = json.loads((root / "reports" / run_id / "report.json").read_text(encoding="utf-8"))
    rules = report["experiment"]["spec"]["execution"]
    cost = (rules["half_spread_bps"] + rules["slippage_bps"]) / 1e4
    asset, cash = report["data"]["asset"], report["data"]["cash"]
    market, bills = read_bills(raw_bytes(root, cash["raw_sha256"]))
    weights = report["result"]["benchmark_weights"]
    failed = 0
    for name in ("strategy", "buy_and_hold", "exposure_matched", "volatility_matched"):
        weight = weights.get(name)
        if asset["provider"].startswith("french"):
            newer = report["result"].get("payload_version") not in (None, "1.1")
            out = summary(*monthly_strategy(market, bills, cost, weight, newer), 12)
        else:
            payload = raw_bytes(root, asset["raw_sha256"])
            last = dt.date.fromisoformat(asset["last_date"])
            bars = read_lean(payload) if asset["provider"] == "lean" else read_yahoo(payload, last)
            out = summary(*daily_strategy(bars, bills, cost, weight), 252)
        for metric, value in out.items():
            expected = report["result"]["metrics"][name][metric]
            ok = abs(value - expected) <= TOLERANCE * max(1, abs(expected))
            failed += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name:20s} {metric:13s} {value: .8f} report {expected: .8f}")
    print("Independent check passed." if not failed else f"{failed} numbers disagree.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
