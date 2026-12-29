from __future__ import annotations

import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import sys
import zipfile
from array import array
from pathlib import Path
from zoneinfo import ZoneInfo

import independent_check_rules as older

FROM = 1364774400
CLOSE = 1e-9
SPECIAL_CLOSINGS = {"2018-12-05", "2025-01-09"}


class Failure(Exception):
    pass


def same(name, left, right, tolerance=CLOSE):
    if abs(left - right) > tolerance * max(1e-9, abs(left), abs(right)):
        raise Failure(f"{name}: {left!r} here, {right!r} in the report")


def read_minutes(folder, wanted):
    table = {name: array("d") for name in ("o", "h", "l", "c", "v")}
    newest = FROM - 60
    found = {}
    for path in sorted(Path(folder).iterdir()):
        if path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                while chunk := handle.read(1 << 20):
                    digest.update(chunk)
            found[digest.hexdigest()] = path
    for name, digest in wanted.items():
        if digest not in found:
            raise SystemExit(f"Put {name} (sha256 {digest}) in {folder}.")
        path = found[digest]
        with path.open("rb") as probe:
            packed = probe.read(2) == b"\x1f\x8b"
        opener = gzip.open if packed else open
        with opener(path, "rt", encoding="ascii") as handle:
            rows = csv.reader(handle)
            next(rows)
            for stamp, o, h, l, c, v in rows:
                now = int(stamp)
                if now <= newest:
                    continue
                if now != newest + 60:
                    raise SystemExit(f"A minute is missing before {now}.")
                newest = now
                for key, value in zip("ohlcv", (o, h, l, c, v)):
                    table[key].append(float(value))
    return table


def bar_at(text):
    moment = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    return (int(moment.timestamp()) - FROM) // 60


class Minutes:
    def __init__(self, table):
        self.__dict__.update(table)
        self.per_day = 1440
        self.days = len(self.c) // 1440
        self.dates = [dt.date(2013, 4, 1) + dt.timedelta(days=d) for d in range(self.days)]
        self.closes = [self.c[1440 * d + 1439] for d in range(self.days)]
        self.volumes = [math.fsum(self.v[1440 * d : 1440 * d + 1440]) for d in range(self.days)]
        self.dividends = [0.0] * self.days
        self.place = bar_at

    def price(self, bar):
        return (self.o[bar] + self.h[bar] + self.l[bar] + self.c[bar]) / 4

    def recent(self, bar, day, rules):
        return math.fsum(self.v[bar - rules["flow_bars"] : bar]) / rules["flow_bars"]

    def room(self, bar, day, rules):
        return rules["max_participation"] * min(self.recent(bar, day, rules), self.v[bar])


class Days:
    def __init__(self, bars, volumes):
        self.per_day = 1
        self.days = len(bars)
        self.dates = [b["day"] for b in bars]
        self.o, self.h, self.l, self.c = ([b[k] for b in bars] for k in "ohlc")
        self.closes, self.v, self.volumes = self.c, volumes, volumes
        self.dividends = [b["div"] for b in bars]
        index = {str(d): n for n, d in enumerate(self.dates)}
        self.place = lambda text: index[text[:10]]

    def price(self, bar):
        return self.o[bar]

    def recent(self, bar, day, rules):
        return sum(self.volumes[day - rules["trailing_days"] : day]) / rules["trailing_days"]

    def room(self, bar, day, rules):
        return rules["max_participation"] * self.recent(bar, day, rules)


def shared_limit(world, fills, rules):
    used = {}
    for rows in fills.values():
        for fill in rows:
            used[fill["bar"]] = used.get(fill["bar"], 0.0) + abs(fill["quantity"])
    largest = 0.0
    for bar, amount in used.items():
        limit = world.room(bar, bar // world.per_day, rules)
        if amount > limit * (1 + 1e-9):
            raise Failure(f"all orders together took {amount / limit:.3f} times the limit in bar {bar}")
        largest = max(largest, amount / limit)
    return largest


def estimates(world, day, rules):
    count = rules["trailing_days"]
    moves = [
        math.log((world.closes[d] + world.dividends[d]) / world.closes[d - 1]) for d in range(day - count, day)
    ]
    mean = sum(moves) / count
    spread = math.sqrt(sum((m - mean) ** 2 for m in moves) / (count - 1))
    return spread, sum(world.volumes[day - count : day]) / count


def concession(done, size, scale):
    return min(scale * ((done + size) ** 1.5 - done**1.5) / size, 0.9)


def scale_of(world, day, rules):
    spread, volume = estimates(world, day, rules)
    return rules["impact_coefficient"] * spread * 2 / 3 / math.sqrt(volume)


def rate_of(rules, spent, day):
    recent = sum(v for d, v in spent.items() if day - 30 <= d < day)
    return [bps for floor, bps in rules["fee_tiers"] if recent >= floor][-1] / 1e4


def settings(spec):
    base = dict(half_spread_bps=5.0, impact_coefficient=0.9, max_participation=0.1, latency_bars=5, max_wait_bars=1435,
                flow_bars=60, trailing_days=30, minimum_order=10.0, rebalance_band=0.01)
    return {**base, **spec["liquidity"]}


def walk_fills(world, day, first, last, fills, side, size, money, done, scale, rate, rules, lead=None, first_room=None):
    half, spent, moved = rules["half_spread_bps"] / 1e4, 0.0, 0.0
    queue = {f["bar"]: f for f in fills}
    if len(queue) != len(fills) or any(not first <= b < last for b in queue):
        raise Failure(f"a fill outside its window on {world.dates[day]}")
    finished = False
    for bar in range(first, last):
        room = first_room if first_room is not None and bar == first else world.room(bar, day, rules)
        if room <= 0 or finished:
            if bar in queue:
                raise Failure(f"a fill without room at {queue[bar]['time']}")
            continue
        base = lead if lead is not None and bar == first else world.price(bar)
        whole = concession(done + moved, room, scale)
        if side > 0:
            full = money - spent > base * room * (1 + half + whole) * (1 + rate) * (1 + 1e-13)
        else:
            full = size - moved > room * (1 + 1e-13)
        if bar not in queue:
            left = money - spent if side > 0 else (size - moved) * base
            if left > 1e-6 * (money if side > 0 else size * base):
                raise Failure(f"no fill at bar {bar} on {world.dates[day]} though there was room")
            finished = True
            continue
        fill = queue[bar]
        for key in ("open", "high", "low", "close", "volume"):
            same(key, getattr(world, key[0])[bar], fill[key])
        quantity = fill["quantity"]
        if full:
            same(f"size at {fill['time']}", room, quantity)
        elif quantity > room * (1 + 1e-9):
            raise Failure(f"too large a fill at {fill['time']}")
        else:
            finished = True
        given = concession(done + moved, quantity, scale)
        same(f"price at {fill['time']}", base * (1 + side * (half + given)), fill["price"])
        spent += quantity * fill["price"] * ((1 + rate) if side > 0 else 1.0)
        moved += quantity
    if side > 0:
        if spent > money * (1 + 1e-9) or (finished and abs(spent - money) > 1e-6 * money):
            raise Failure(f"spent {spent} of {money} on {world.dates[day]}")
    elif moved > size * (1 + 1e-9) or (finished and abs(moved - size) > 1e-6 * size):
        raise Failure(f"sold {moved} of {size} on {world.dates[day]}")
    return moved, spent


def check_daily(world, spec, goals, start, stop, orders, fills, growth, capital):
    rules = settings(spec)
    cash, coins, path, spent = capital, 0.0, [capital], {}
    side, done, open_order, goal, position = 0, 0.0, False, goals[start], 0
    latency, wait = rules["latency_bars"], rules["max_wait_bars"]
    for day in range(start + 1, stop):
        cash = cash * growth[day - start] + coins * world.dividends[day]
        mark = world.closes[day - 1]
        wealth = cash + coins * mark
        gap = goal - coins * mark / wealth
        way = 1 if gap > 0 else -1 if gap < 0 else 0
        carry = open_order and way == side
        need = abs(gap) > rules["rebalance_band"] or carry
        money = size = 0.0
        if goal == 0:
            way = -1 if coins * mark >= rules["minimum_order"] else 0
            size = coins
        elif way > 0 and need:
            money = min(cash, gap * wealth)
            way = 1 if money >= rules["minimum_order"] else 0
        elif way < 0 and need:
            size = -gap * wealth / mark
            way = -1 if size * mark >= rules["minimum_order"] else 0
        else:
            way = 0
        open_order = False
        if way:
            if not carry:
                done = 0.0
            side = way
            if position >= len(orders):
                raise Failure(f"an order is missing on {world.dates[day]}")
            order, mine = orders[position], fills.get(position, [])
            position += 1
            if order["decided"] != str(world.dates[day - 1]) or order["side"] != ("buy" if way > 0 else "sell"):
                raise Failure(f"order {position - 1} should be on {world.dates[day]}")
            first = day * world.per_day + latency
            last = min(day * world.per_day + wait, (day + 1) * world.per_day)
            rate = rate_of(rules, spent, day)
            scale = scale_of(world, day, rules)
            same("fee rate", rate, float(order["fee_rate"]))
            same("impact scale", scale, float(order["impact_scale"]), 1e-7)
            moved, paid = walk_fills(world, day, first, last, mine, way, size, money, done, scale, rate, rules)
            notional = sum(f["quantity"] * f["price"] for f in mine)
            spent[day] = notional
            if way > 0:
                cash = max(cash - notional * (1 + rate), 0.0)
                coins += moved
                open_order = money - paid >= rules["minimum_order"]
            else:
                cash += notional * (1 - rate)
                left = size - moved
                open_order = left > 1e-9 * size
                coins = 0.0 if goal == 0 and not open_order else coins - moved
            done += moved
        value = cash + coins * world.closes[day]
        path.append(value if spec["liquidity"]["capital_mode"] == "compounding" else path[-1] * value / capital)
        if spec["liquidity"]["capital_mode"] == "constant":
            cash, coins = cash * capital / value, coins * capital / value
        goal = goals.get(day, goal)
    if position != len(orders):
        raise Failure(f"{len(orders) - position} orders too many")
    return path


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    month = (h - m + r + 90) // 25
    return dt.date(year, month, (h - m + r + month + 19) % 32)


def new_york_closed(day):
    def nth(month, weekday, number):
        first = dt.date(day.year, month, 1)
        return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (number - 1))

    def moved(date):
        return date - dt.timedelta(days=1) if date.weekday() == 5 else date + dt.timedelta(days=1) if date.weekday() == 6 else date

    if day.weekday() >= 5 or str(day) in SPECIAL_CLOSINGS:
        return True
    year = day.year
    january = dt.date(year, 1, 1)
    closed = {january if january.weekday() != 6 else dt.date(year, 1, 2), nth(1, 0, 3), nth(2, 0, 3),
              easter(year) - dt.timedelta(days=2), moved(dt.date(year, 7, 4)), nth(9, 0, 1), nth(11, 3, 4),
              moved(dt.date(year, 12, 25))}
    last_monday = dt.date(year, 5, 31)
    closed.add(last_monday - dt.timedelta(days=last_monday.weekday()))
    if year >= 2022:
        closed.add(moved(dt.date(year, 6, 19)))
    return day in closed


def sessions(world, start, stop, name):
    for day in range(start + 1, stop):
        date = world.dates[day]
        if name == "utc":
            yield day, day * 1440, day * 1440 + 720, day * 1440 + 1440
        elif not new_york_closed(date):
            local = dt.datetime(date.year, date.month, date.day, 9, 30, tzinfo=ZoneInfo("America/New_York"))
            begin = (int(local.timestamp()) - FROM) // 60
            yield day, begin, begin + 150, begin + 390


def check_fill(world, fill, quantity, price, what):
    if fill is None:
        raise Failure(f"{what}: a fill is missing")
    for key in ("open", "high", "low", "close", "volume"):
        same(key, getattr(world, key[0])[fill["bar"]], fill[key])
    same(f"{what}: size at {fill['time']}", quantity, fill["quantity"], 1e-7)
    same(f"{what}: price at {fill['time']}", price, fill["price"], 1e-8)


def walk_entry(world, day, first, last, entries, targets, money, scale, rate, rules, lead, bottom, multiple, what):
    half = rules["half_spread_bps"] / 1e4
    size = value = paid = 0.0
    goal = None
    for bar in range(first, last):
        resting, resting_goal = size, goal
        room, finished = world.room(bar, day, rules), False
        fill = entries.pop(bar, None)
        first_trade_broke = world.v[bar] > 0 and world.o[bar] <= bottom and not (lead is not None and bar == first)
        if room > 0 and not first_trade_broke:
            base = lead if lead is not None and bar == first else world.price(bar)
            full = money - paid > base * room * (1 + half + concession(size, room, scale)) * (1 + rate) * (1 + 1e-13)
            if full:
                quantity = room
            elif fill is None:
                if money - paid > 1e-6 * money:
                    raise Failure(f"{what}: the buying order stopped early")
                quantity = 0.0
            else:
                quantity = fill["quantity"]
                if quantity > room * (1 + 1e-9):
                    raise Failure(f"{what}: too large a fill at {fill['time']}")
            if quantity > 0:
                price = base * (1 + half + concession(size, quantity, scale))
                check_fill(world, fill, quantity, price, what)
                size += quantity
                value += quantity * price
                paid += quantity * price * (1 + rate)
                goal = value / size + multiple * (value / size - bottom)
            if not full:
                finished = True
                if abs(paid - money) > 1e-6 * money:
                    raise Failure(f"{what}: spent {paid} of {money}")
            room = max(room - quantity, 0.0)
        elif fill is not None:
            raise Failure(f"{what}: a fill without room at {fill['time']}")
        if world.v[bar] > 0 and world.l[bar] <= bottom:
            return size, goal, bar + 1, bar, room, None
        if resting > 0 and world.v[bar] > 0 and world.h[bar] > resting_goal:
            sold = min(room, resting)
            if sold > 0:
                check_fill(world, targets.pop(bar, None), sold, resting_goal, what)
            return size, goal, bar + 1, None, None, sold
        if finished:
            return size, goal, bar + 1, None, None, None
    return size, goal, last, None, None, None


def check_sessions(world, spec, params, start, stop, trades, fills, growth, capital):
    rules = settings(spec)
    if spec["liquidity"].get("volume_budget") != "per_account":
        raise Failure("this checker covers the shared volume limit of version 1.5")
    constant = spec["liquidity"]["capital_mode"] == "constant"
    state = {"day": start, "cash": capital, "coins": 0.0, "before": capital, "path": [], "level": capital}
    spent, seen, position, free = {}, [], 0, 0
    length = params["range_minutes"]
    final = stop * 1440

    def settle(day):
        while state["day"] < day:
            value = state["cash"] + state["coins"] * world.closes[state["day"]]
            state["level"] *= value / state["before"]
            state["path"].append(state["level"] if constant else value)
            if constant and state["coins"] == 0:
                value = state["cash"] = capital
            state["before"] = value
            state["day"] += 1
            if state["day"] < stop:
                state["cash"] *= growth[state["day"] - start]

    def book(side, rows, rate):
        for fill in sorted(rows, key=lambda f: f["bar"]):
            day = fill["bar"] // 1440
            settle(day)
            money = fill["quantity"] * fill["price"]
            state["cash"] -= side * money + rate * money
            state["coins"] += side * fill["quantity"]
            spent[day] = spent.get(day, 0.0) + money

    def breaks(bar):
        return world.v[bar] > 0 and world.l[bar] <= bottom

    for day, begin, cutoff, end in sessions(world, start, stop, params["session"]):
        if end > final:
            break
        span = range(begin, begin + length)
        top, bottom = max(world.h[b] for b in span), min(world.l[b] for b in span)
        volume = math.fsum(world.v[b] for b in span)
        seen.append((volume, math.log(top / bottom)))
        if free > begin or top <= bottom or volume <= 0:
            continue
        if params["filter"] == "relative_volume":
            past = [v for v, _ in seen[-21:-1]]
            if len(past) < 20 or volume <= sum(past) / 20:
                continue
        elif params["filter"] == "trend":
            past = world.closes[day - 20 : day]
            if past[-1] <= sum(past) / 20:
                continue
        elif params["filter"] == "narrow_range":
            past = sorted(w for _, w in seen[-61:-1])
            if len(past) < 60 or seen[-1][1] >= (past[29] + past[30]) / 2:
                continue
        look, entries = begin + length, 0
        while entries < params["max_entries"] and look < cutoff:
            signal = None
            for bar in range(look, cutoff):
                if world.v[bar] <= 0:
                    continue
                if params["entry"] == "stop_order":
                    crossed = world.h[bar] >= top + 0.01
                else:
                    crossed = world.o[bar] <= top < world.c[bar]
                if crossed:
                    signal = bar
                    break
            if signal is None:
                break
            lead, first, known = None, signal + 1 + rules["latency_bars"], world.c[signal]
            if params["entry"] == "stop_order":
                known, first = top + 0.01, signal
                lead = max(known, world.o[signal], world.price(signal))
            if first >= cutoff:
                break
            early = next((b for b in range(signal + 1, first) if breaks(b)), None)
            if early is not None:
                look = early + 1
                continue
            today = first // 1440
            settle(today)
            wealth = capital if constant else state["cash"]
            risk = params["daily_risk"] / params["max_entries"]
            budget = min(state["cash"], wealth * min(1.0, risk * known / (known - bottom)))
            last = min(first + params["entry_wait"], cutoff)
            if budget < rules["minimum_order"]:
                look = last
                continue
            start_bar = next((b for b in range(first, last) if world.room(b, today, rules) > 0), None)
            broken = next((b for b in range(first, last) if breaks(b)), None)
            at_once = broken is not None and world.o[broken] <= bottom and not (lead is not None and broken == first)
            if start_bar is None or (broken is not None and (broken < start_bar or (broken == start_bar and at_once))):
                look = last if broken is None else broken + 1
                continue
            if position >= len(trades):
                raise Failure(f"a trade is missing on {world.dates[day]}")
            trade, mine, what = trades[position], fills.get(position, []), f"trade {position}"
            position += 1
            entries += 1
            if world.place(trade["signal"]) != signal:
                raise Failure(f"{what}: signal at {trade['signal']}, expected bar {signal}")
            same("range high", top, float(trade["range_high"]))
            same("range low", bottom, float(trade["range_low"]))
            same("budget", budget, float(trade["budget"]), 1e-8)
            bought = [f for f in mine if f["kind"] == "entry"]
            sold = [f for f in mine if f["kind"] == "target"]
            rest = [f for f in mine if f["kind"] in ("stop", "session end")]
            entry_queue, target_queue = {f["bar"]: f for f in bought}, {f["bar"]: f for f in sold}
            rate, scale = rate_of(rules, spent, today), scale_of(world, today, rules)
            size, goal, after, hit, room_left, taken = walk_entry(
                world, today, first, last, entry_queue, target_queue, budget, scale, rate, rules, lead, bottom,
                params["target_multiple"], what,
            )
            if entry_queue:
                raise Failure(f"{what}: a purchase that should not exist")
            same("target", goal, float(trade["target_price"]), 1e-8)
            leave = end - 5 if params["exit"] == "session_end" else final
            left = size - (taken or 0.0)
            if hit is None:
                hit = next((b for b in range(after, leave) if breaks(b)), None)
                room_left = None
                for bar in range(after, leave if hit is None else hit):
                    if left <= 1e-9 * size:
                        break
                    if world.v[bar] > 0 and world.h[bar] > goal:
                        room = world.room(bar, bar // 1440, rules)
                        if room > 0:
                            check_fill(world, target_queue.pop(bar, None), min(room, left), goal, what)
                            left -= min(room, left)
            if target_queue:
                raise Failure(f"{what}: a target fill that should not exist")
            book(1, bought, rate)
            if sold:
                book(-1, sold, rate_of(rules, spent, sold[0]["bar"] // 1440))
            finish = max((f["bar"] for f in sold), default=bought[0]["bar"])
            if left > 1e-9 * size and (hit is not None or params["exit"] == "session_end"):
                at = hit if hit is not None else leave
                out = at // 1440
                lead_out = min(bottom, world.o[at], world.price(at)) if hit is not None else None
                rate = rate_of(rules, spent, out)
                gone, _ = walk_fills(world, out, at, rest[-1]["bar"] + 1, rest, -1, left, 0.0, 0.0,
                                     scale_of(world, out, rules), rate, rules, lead_out, room_left)
                same("everything sold", left, gone, 1e-7)
                book(-1, rest, rate)
                finish = rest[-1]["bar"]
                left -= gone
            elif rest:
                raise Failure(f"{what}: an exit that should not exist")
            state["coins"] = 0.0 if left <= 1e-6 * size else state["coins"]
            look = free = finish + 1 if left <= 1e-6 * size else final
    if position != len(trades):
        raise Failure(f"{len(trades) - position} trades too many")
    settle(stop)
    return state["path"]


def rows_of(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def spy_volumes(payload):
    archive, _ = payload.rsplit(b"\0", 1)
    with zipfile.ZipFile(io.BytesIO(archive)) as box:
        text = box.read(box.namelist()[0]).decode()
    return [float(row[5]) for row in csv.reader(io.StringIO(text))]


def check(root, run_id, table):
    folder = root / "reports" / run_id
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    spec, result = report["experiment"]["spec"], report["result"]
    asset = report["data"]["asset"]
    payload = older.raw_bytes(root, asset["raw_sha256"])
    if "minutes" in spec["data"]:
        world = Minutes(table(report["data"]["minutes"]["meta"]["minute_files_sha256"]))
        bars = [dict(day=d, o=world.o[1440 * n + 5], h=max(world.h[1440 * n : 1440 * n + 1440]),
                     l=min(world.l[1440 * n : 1440 * n + 1440]), c=world.closes[n], div=0.0)
                for n, d in enumerate(world.dates)]
        kept = {b["day"]: b for b in older.read_days(payload)}
        earlier = [b for b in kept.values() if b["day"] < bars[0]["day"]]
        for bar in bars:
            for key in "ohlc":
                same(f"daily {key} on {bar['day']}", bar[key], kept[bar["day"]][key])
    else:
        bars, earlier = older.read_lean(payload), []
        world = Days(bars, spy_volumes(payload))
    stop = sum(b["day"].isoformat() <= (spec["window"]["end"] or "9999") for b in bars)
    _, bills = older.read_french(older.raw_bytes(root, report["data"]["cash"]["raw_sha256"]))
    cash = older.cash_growth(bars[:stop], bills, False)
    begin = dt.date.fromisoformat(result["window"]["first_decision"])
    start = world.dates.index(begin)
    idle = [1.0] * (stop - start) if spec["liquidity"]["idle_cash"] == "none" else [1.0] + cash[start + 1 :]
    fills = {}
    for row in rows_of(folder / "fills.csv.gz"):
        numbers = {k: float(row[k]) for k in ("open", "high", "low", "close", "volume", "quantity", "price")}
        fills.setdefault(int(row["order"]), []).append(
            {**numbers, "kind": row["kind"], "time": row["time"], "bar": world.place(row["time"] + ("Z" if world.per_day > 1 else ""))}
        )
    orders = rows_of(folder / "orders.csv")
    largest = shared_limit(world, fills, settings(spec))
    params = next(t["params"] for t in result["trials"] if t["is_primary"])
    capital = float(spec["execution"].get("initial_capital", 100_000))
    key = spec["strategy"]["key"]
    if key == "opening_range":
        path = check_sessions(world, spec, params, start, stop, orders, fills, idle, capital)
    else:
        every = earlier + bars[:stop]
        goals = older.RULES[key](every, older.month_ends(every, asset["meta"]["calendar"]), params)
        goals = {d - len(earlier): g for d, g in goals.items() if d >= len(earlier) + start}
        path = check_daily(world, spec, goals, start, stop, orders, fills, idle, capital)
    study = result["inference"].get("event_study")
    if study:
        found = older.events_of(earlier + bars[:stop], params)
        opens = [b["o"] for b in bars[:stop]]
        ahead, kept = study["horizon_days"], {"crossing": [], "failed_approach": []}
        for d, (kind, side) in found.items():
            d -= len(earlier)
            if start <= d < stop - ahead - 1:
                kept[kind].append(side * math.log(opens[d + 1 + ahead] / opens[d + 1]))
        main_test = result["inference"]["primary_test"]
        for name, label in (("crossing", "first"), ("failed_approach", "second")):
            if len(kept[name]) != main_test[f"{label}_events"]:
                raise Failure(f"{len(kept[name])} {name} events here, {main_test[f'{label}_events']} in the report")
            same(f"average after a {name}", sum(kept[name]) / len(kept[name]), main_test[f"{label}_average"], 1e-7)
    series = rows_of(folder / "series.csv")
    if len(series) != len(path):
        raise Failure(f"{len(path)} days here, {len(series)} in the report")
    worst = max(abs(float(r["strategy_value"]) / v - 1) for r, v in zip(series, path))
    if worst > 1e-6:
        raise Failure(f"the account differs by {worst:.2e}")
    periods = {"NYSE": 252, "24x7": 365}[asset["meta"]["calendar"]]
    ours = older.figures(world.dates[start:stop], [v / path[0] for v in path], cash[start + 1 : stop], periods)
    for metric, value in ours.items():
        same(metric, value, result["metrics"]["strategy"][metric], 1e-6)
    count = sum(map(len, fills.values()))
    print(f"ok   {run_id}: {len(orders)} orders, {count} fills, largest account gap {worst:.1e}, "
          f"largest share of the minute's limit {largest:.6f}, "
          + ", ".join(f"{k} {v:.6f}" for k, v in ours.items()))


def main():
    if len(sys.argv) < 3:
        raise SystemExit("Usage: python tools/independent_check_orders.py FOLDER_WITH_MINUTE_FILES R-0021 [R-0022 ...]")
    root = Path(__file__).resolve().parents[1]
    loaded = {}

    def table(wanted):
        if not loaded:
            loaded.update(read_minutes(sys.argv[1], wanted))
        return loaded

    failed = 0
    for run_id in sys.argv[2:]:
        try:
            check(root, run_id, table)
        except Failure as problem:
            failed += 1
            print(f"FAIL {run_id}: {problem}")
    print("Independent check passed." if not failed else f"{failed} runs disagree.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
