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


def raw_bytes(root, digest):
    return gzip.decompress((root / "data" / "raw" / f"{digest}.gz").read_bytes())


def read_french(payload):
    market, bills = {}, {}
    for row in csv.DictReader(io.StringIO(payload.decode())):
        key = tuple(map(int, row["month"].split("-")))
        market[key] = float(row["market_return"]) / 100
        bills[key] = float(row["risk_free_rate"]) / 100
    return market, bills


def read_lean(payload):
    archive, factors = payload.rsplit(b"\0", 1)
    with zipfile.ZipFile(io.BytesIO(archive)) as box:
        rows = list(csv.reader(io.StringIO(box.read(box.namelist()[0]).decode())))
    bars = []
    for stamp, o, h, l, c, _ in rows:
        day = dt.date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
        bars.append(dict(day=day, o=int(o) / 1e4, h=int(h) / 1e4, l=int(l) / 1e4, c=int(c) / 1e4, div=0.0))
    table = [line.split(",") for line in factors.decode().split()]
    for now, after in zip(table, table[1:]):
        if now[1] == after[1]:
            continue
        last = dt.date(int(now[0][:4]), int(now[0][4:6]), int(now[0][6:8]))
        later = [i for i, bar in enumerate(bars) if bar["day"] > last]
        if later and later[0] > 0:
            bars[later[0]]["div"] = round(float(now[3]) * (1 - float(now[1]) / float(after[1])), 4)
    return bars


def read_days(payload):
    out = []
    for row in csv.DictReader(io.StringIO(payload.decode())):
        out.append(
            dict(day=dt.date.fromisoformat(row["date"]), o=float(row["open"]), h=float(row["high"]),
                 l=float(row["low"]), c=float(row["close"]), div=0.0)
        )
    return out


def monthly_bars(market):
    first = min(market)
    day = dt.date(first[0], first[1], 1) - dt.timedelta(days=1)
    bars, level = [dict(day=day, o=None, h=None, l=None, c=1.0, div=0.0)], 1.0
    for key in sorted(market):
        level *= 1 + market[key]
        bars.append(dict(day=dt.date(*key, monthrange(*key)[1]), o=None, h=None, l=None, c=level, div=0.0))
    return bars


def cash_growth(bars, bills, whole_months):
    newest = bills[max(bills)]
    out = [1.0]
    for a, b in zip(bars, bars[1:]):
        if whole_months:
            out.append(1 + bills[b["day"].year, b["day"].month])
            continue
        total, day = 0.0, a["day"]
        while day < b["day"]:
            day += dt.timedelta(days=1)
            total += math.log1p(bills.get((day.year, day.month), newest)) / monthrange(day.year, day.month)[1]
        out.append(math.exp(total))
    return out


def month_ends(bars, calendar):
    ends = [i for i in range(len(bars) - 1) if bars[i]["day"].month != bars[i + 1]["day"].month]
    last = bars[-1]["day"]
    left = [last + dt.timedelta(days=k) for k in range(1, 8)]
    open_days = [d for d in left if d.month == last.month and (calendar != "NYSE" or d.weekday() < 5)]
    return ends if open_days else ends + [len(bars) - 1]


def rule_ma(bars, ends, p):
    index = [1.0]
    for a, b in zip(bars, bars[1:]):
        paid = b["div"] if p["signal_price"] == "total_return" else 0.0
        index.append(index[-1] * (b["c"] + paid) / a["c"])
    out, n = {}, p["lookback_months"]
    for k in range(n - 1, len(ends)):
        window = [index[i] for i in ends[k - n + 1 : k + 1]]
        out[ends[k]] = 1.0 if window[-1] > sum(window) / n else 0.0
    return out


def rule_opening_low(bars, ends, p):
    out, n = {}, p["sessions"]
    field = "l" if p["low_rule"] == "prior_lows" else "o"
    for d in range(n - 1, len(bars)):
        floor = math.inf if p["low_rule"] == "none" else min(bars[k][field] for k in range(d - n + 1, d))
        out[d] = 1.0 if bars[d]["o"] < floor and bars[d]["c"] < bars[d]["o"] else 0.0
    return out


def rule_streak(bars, ends, p):
    out, n = {}, p["length"]
    for d in range(n, len(bars)):
        out[d] = 1.0 if all(bars[d - k]["c"] < bars[d - k - 1]["c"] for k in range(n)) else 0.0
    return out


def rule_horizon(bars, ends, p):
    index = [0.0]
    for a, b in zip(bars, bars[1:]):
        index.append(index[-1] + math.log((b["c"] + b["div"]) / a["c"]))
    x, h, out = [index[i] for i in ends], p["horizon_months"], {}
    for m in range(len(ends)):
        pairs = [(x[k] - x[k - h], x[k + h] - x[k]) for k in range(h, m - h + 1)]
        if len(pairs) < p["minimum_pairs"]:
            continue
        ax = sum(a for a, _ in pairs) / len(pairs)
        ay = sum(b for _, b in pairs) / len(pairs)
        slope = sum((a - ax) * (b - ay) for a, b in pairs)
        now = x[m] - x[m - h]
        score = {"learned": slope * now, "momentum": now, "reversal": -now}[p["mode"]]
        out[ends[m]] = 1.0 if score > 0 else 0.0
    return out


def rule_channel(bars, ends, p):
    out, held, n = {}, 0.0, p["days"]
    for d in range(n, len(bars)):
        past = [bars[k]["c"] for k in range(d - n, d)]
        held = 1.0 if bars[d]["c"] > max(past) else 0.0 if bars[d]["c"] < min(past) else held
        out[d] = held
    return out


def peaks_of(values, smallest):
    found = []
    for i in range(1, len(values) - 1):
        if not (values[i] > values[i - 1] and values[i] > values[i + 1]):
            continue
        left, j = values[i], i - 1
        while j >= 0 and values[j] <= values[i]:
            left = min(left, values[j])
            j -= 1
        right, j = values[i], i + 1
        while j < len(values) and values[j] <= values[i]:
            right = min(right, values[j])
            j += 1
        if values[i] - max(left, right) >= smallest:
            found.append(i)
    return found


def logs_and_ranges(bars):
    logs = [math.log(b["c"]) for b in bars]
    ranges = [0.0] + [
        max(math.log(b["h"]), logs[i]) - min(math.log(b["l"]), logs[i]) for i, b in enumerate(bars[1:])
    ]
    return logs, ranges


def levels_between(logs, ranges, d, p, bottom, top):
    n = p["lookback_days"]
    if p["oldest_weight"] != 1.0:
        raise SystemExit("This checker covers equal weights only.")
    window = logs[d - n : d]
    lowest, highest = min(window), max(window)
    if highest <= lowest:
        return []
    mean = sum(window) / n
    width = p["range_multiple"] * sum(ranges[d - n : d]) / n
    if p["bandwidth"] == "scaled":
        width *= math.sqrt(sum((v - mean) ** 2 for v in window) / (n - 1))
    step = (highest - lowest) / 200
    near = [lowest + step * g for g in range(200)]
    if not any(bottom - 1e-12 <= g <= top + 1e-12 for g in near):
        return []
    scale, reach = -0.5 / width**2, 9 * width
    shape = []
    for g in near:
        total = 0.0
        for v in window:
            gap = g - v
            if -reach < gap < reach:
                total += math.exp(scale * gap * gap)
        shape.append(total)
    return [near[i] for i in peaks_of(shape, max(shape) * p["prominence"])]


def rule_density(bars, ends, p, first=None):
    out, held = {}, 0.0
    logs, ranges = logs_and_ranges(bars)
    for d in range(p["lookback_days"] + 1, len(bars)):
        a, b = logs[d - 1], logs[d]
        if a != b:
            levels = levels_between(logs, ranges, d, p, min(a, b), max(a, b))
            if any(a <= level < b for level in levels):
                held = 1.0
            elif any(a >= level > b for level in levels):
                held = 0.0
        out[d] = held
    return out


def events_of(bars, p):
    logs, ranges = logs_and_ranges(bars)
    found = {}
    for d in range(p["lookback_days"] + 1, len(bars)):
        a, b = logs[d - 1], logs[d]
        high, low = math.log(bars[d]["h"]), math.log(bars[d]["l"])
        levels = levels_between(logs, ranges, d, p, min(a, b, low), max(a, b, high))
        if any(a <= level < b for level in levels):
            found[d] = ("crossing", 1)
        elif any(a >= level > b for level in levels):
            found[d] = ("crossing", -1)
        else:
            up = any(a < level <= high and b <= level for level in levels)
            down = any(low <= level < a and b >= level for level in levels)
            if up != down:
                found[d] = ("failed_approach", 1 if up else -1)
    return found


def rule_event_hold(bars, ends, p):
    found, out, until = events_of(bars, p), {}, -1
    for d in range(p["lookback_days"] + 1, len(bars)):
        if found.get(d) == (p["event"], 1):
            until = d + p["hold_days"] - 1
        out[d] = 1.0 if d <= until else 0.0
    return out


def rescaled_range(values):
    points = []
    size = 8
    while size <= 256 and 2 * size <= len(values):
        tail = values[len(values) % size :]
        ratios = []
        for k in range(0, len(tail), size):
            part = tail[k : k + size]
            mean = sum(part) / size
            total, high, low = 0.0, 0.0, 0.0
            for v in part:
                total += v - mean
                high, low = max(high, total), min(low, total)
            ratios.append((high - low) / math.sqrt(sum((v - mean) ** 2 for v in part) / size))
        noise = math.exp(math.lgamma((size - 1) / 2) - math.lgamma(size / 2)) / math.sqrt(math.pi)
        noise *= sum(math.sqrt((size - i) / i) for i in range(1, size))
        points.append((math.log(size), math.log(sum(ratios) / len(ratios)) - math.log(noise)))
        size *= 2
    mx, my = sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)
    return 0.5 + sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _ in points)


def rule_persistence(bars, ends, p):
    level = [0.0]
    for before, now in zip(bars, bars[1:]):
        level.append(level[-1] + math.log((now["c"] + now["div"]) / before["c"]))
    out, h, w = {}, p["horizon_months"], p["window_days"]
    for k in range(h, len(ends)):
        d = ends[k]
        if d < w:
            continue
        rising = level[d] > level[ends[k - h]]
        moves = [level[i] - level[i - 1] for i in range(d - w + 1, d + 1)]
        if p["filter"] == "hurst":
            sticky = rescaled_range(moves) > 0.5
        elif p["filter"] == "autocorrelation":
            mean = sum(moves) / w
            sticky = sum((a - mean) * (b - mean) for a, b in zip(moves, moves[1:])) / sum((a - mean) ** 2 for a in moves) + 1 / w > 0
        else:
            sticky = p["filter"] == "always_momentum"
        out[d] = 1.0 if rising == sticky else 0.0
    return out


RULES = {
    "ma_timing": rule_ma,
    "opening_low": rule_opening_low,
    "down_streak": rule_streak,
    "horizon_timing": rule_horizon,
    "channel_breakout": rule_channel,
    "density_breakout": rule_density,
    "level_event_hold": rule_event_hold,
    "persistence_switch": rule_persistence,
}


def fee(old, new, cost):
    return 1 / (1 + cost) if new > old else 1 - cost if new < old else 1.0


def walk(bars, cash, goals, start, fill, overnight, cost):
    held, value, path = 0.0, 1.0, [1.0]
    if fill == "same_close":
        value *= fee(0.0, goals[start], cost)
        held = goals[start]
    waiting = None if fill == "same_close" else goals[start]
    for d in range(start + 1, len(bars)):
        a, b = bars[d - 1], bars[d]
        first = b["o"] if b["o"] is not None else b["c"]
        value *= (first + b["div"]) / a["c"] if held else cash[d]
        if overnight and held:
            value *= fee(held, 0.0, cost)
            held = 0.0
        if fill == "next_open" and waiting is not None:
            value *= fee(held, waiting, cost)
            held, waiting = waiting, None
        value *= b["c"] / first if held else 1.0
        if fill == "next_close" and waiting is not None:
            value *= fee(held, waiting, cost)
            held, waiting = waiting, None
        if d in goals:
            if fill == "same_close":
                value *= fee(held, goals[d], cost)
                held = goals[d]
            else:
                waiting = goals[d]
        path.append(value)
    return path


def figures(days, path, cash, periods):
    years = (days[-1] - days[0]).days / 365.25
    excess = [b / a - g for a, b, g in zip(path, path[1:], cash)]
    mean = sum(excess) / len(excess)
    spread = math.sqrt(sum((x - mean) ** 2 for x in excess) / (len(excess) - 1))
    peak, worst = 0.0, 0.0
    for value in path:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return {"cagr": path[-1] ** (1 / years) - 1, "sharpe": mean / spread * math.sqrt(periods), "max_drawdown": worst}


def monthly_sharpe(days, path, cash, ends):
    total, levels = 1.0, [1.0]
    for g in cash:
        total *= g
        levels.append(total)
    known = set(ends)
    excess = []
    marks = [i for i in range(len(days)) if i in known]
    for a, b in zip(marks, marks[1:]):
        excess.append(path[b] / path[a] - levels[b] / levels[a])
    mean = sum(excess) / len(excess)
    spread = math.sqrt(sum((x - mean) ** 2 for x in excess) / len(excess))
    return mean / spread * math.sqrt(12), len(excess)


def check(root, run_id):
    report = json.loads((root / "reports" / run_id / "report.json").read_text(encoding="utf-8"))
    spec, result = report["experiment"]["spec"], report["result"]
    asset = report["data"]["asset"]
    market, bills = read_french(raw_bytes(root, report["data"]["cash"]["raw_sha256"]))
    calendar = asset["meta"]["calendar"]
    if asset["provider"].startswith("french"):
        bars = monthly_bars(market)
    else:
        payload = raw_bytes(root, asset["raw_sha256"])
        bars = read_lean(payload) if asset["provider"] == "lean" else read_days(payload)
    if spec["window"]["end"]:
        bars = [b for b in bars if b["day"].isoformat() <= spec["window"]["end"]]
    cash = cash_growth(bars, bills, calendar == "monthly")
    ends = month_ends(bars, calendar)
    periods = {"NYSE": 252, "24x7": 365, "monthly": 12}[calendar]
    rules = spec["execution"]
    cost = (rules["half_spread_bps"] + rules["slippage_bps"]) / 1e4
    params = next(t["params"] for t in result["trials"] if t["is_primary"])
    earliest = spec["window"]["start"] or "0000-00-00"
    plans = {"strategy": (RULES[spec["strategy"]["key"]](bars, ends, params), rules.get("hold") == "overnight")}
    start = min(d for d in plans["strategy"][0] if bars[d]["day"].isoformat() >= earliest)
    plans["buy_and_hold"] = ({start: 1.0}, False)
    rivals = {r["name"]: r for r in result["inference"].get("rivals", []) if r["key"] in RULES}
    for name, rival in rivals.items():
        plans[name] = (RULES[rival["key"]](bars, ends, rival["params"]), rules.get("hold") == "overnight")
    days = [b["day"] for b in bars[start:]]
    inside = [e - start for e in ends if e >= start]
    monthly, failed = {}, 0

    def compare(label, metric, value, expected):
        ok = abs(value - expected) <= TOLERANCE * max(1, abs(expected))
        print(f"{'ok  ' if ok else 'FAIL'} {label[:44]:44s} {metric:18s} {value: .8f} report {expected: .8f}")
        return not ok

    failed += compare("window", "first day", start and days[0].toordinal(), dt.date.fromisoformat(result["window"]["first_decision"]).toordinal())
    for name, (goals, overnight) in plans.items():
        path = walk(bars, cash, goals, start, rules["fill"], overnight, cost)
        monthly[name], months = monthly_sharpe(days, path, cash[start + 1 :], inside)
        expected = rivals[name] if name in rivals else result["metrics"][name]
        for metric, value in figures(days, path, cash[start + 1 :], periods).items():
            failed += compare(name, metric, value, expected[metric])
        if name in rivals:
            failed += compare(name, "sharpe difference", monthly["strategy"] - monthly[name], expected["sharpe_difference"])
    main_test = result["inference"]["primary_test"]
    failed += compare("main test", "months", months, main_test["periods_used"])
    failed += compare("main test", "sharpe difference", monthly["strategy"] - monthly["buy_and_hold"], main_test["difference"])
    return failed


def main():
    root = Path(__file__).resolve().parents[1]
    failed = 0
    for run_id in sys.argv[1:]:
        print(run_id)
        failed += check(root, run_id)
    print("Independent check passed." if not failed else f"{failed} numbers disagree.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
