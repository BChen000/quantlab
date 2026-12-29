from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from ..data.calendar import nyse_sessions
from ..data.market import MarketData
from ..data.minutes import MinuteData
from .orders import Liquidity, Tape
from .orders_check import _impact_dollars, _largest_purchase


class _Ledger:
    def __init__(self, data: MarketData, capital: float, start: int, constant: bool) -> None:
        self.data = data
        self.capital = self.before = self.shown = capital
        self.constant = constant
        self.cash = capital
        self.coins = 0.0
        self.day = start
        self.path: list[float] = []
        self.turnover: dict[int, float] = {}

    def reach(self, day: int) -> None:
        while self.day < day:
            value = self.cash + self.coins * float(self.data.close[self.day, 0])
            self.shown = self.shown * value / self.before if self.constant else value
            self.path.append(self.shown)
            if self.constant and self.coins == 0:
                value = self.cash = self.capital
            self.before = value
            self.day += 1
            if self.day < self.data.rows:
                self.cash *= float(self.data.idle[self.day])

    def fee(self, day: int, rules: Liquidity) -> float:
        recent = sum(self.turnover.get(day - k, 0.0) for k in range(1, 31))
        rate = 0.0
        for floor, bps in rules.fee_tiers:
            if recent >= floor:
                rate = bps
        return rate / 10_000


def _passes(name: str, day: int, history: dict[str, list[float]], data: MarketData) -> bool:
    if name == "trend":
        closes = [float(c) for c in data.close[max(day - 20, 0) : day, 0]]
        return day >= 20 and closes[-1] > sum(closes) / 20
    if name == "relative_volume":
        seen = history["volume"]
        return len(seen) > 20 and seen[-1] > sum(seen[-21:-1]) / 20
    if name == "narrow_range":
        seen = history["width"]
        if len(seen) <= 60:
            return False
        middle = sorted(seen[-61:-1])
        return seen[-1] < (middle[29] + middle[30]) / 2
    return True


def run_sessions_slowly(
    data: MarketData, minutes: MinuteData, tape: Tape, params: dict[str, Any], rules: Liquidity, start: int, capital: float, constant: bool = False
) -> np.ndarray:
    zone = ZoneInfo("America/New_York" if params["session"] == "new_york" else "UTC")
    opens, closes = (570, 960) if params["session"] == "new_york" else (0, 1440)
    spread = rules.half_spread_bps / 10_000
    book = _Ledger(data, capital, start, constant)
    history: dict[str, list[float]] = {"volume": [], "width": []}
    first_day, last_day = data.dates[start + 1].astype(object), data.dates[-1].astype(object)
    trading = {str(d) for d in nyse_sessions(first_day, last_day)}
    bars_end = int(tape.first_bar[-1])
    length = params["range_minutes"]
    risk = params["daily_risk"] / params["max_entries"]
    occupied = 0

    def cap(bar: int) -> float:
        if not math.isfinite(float(tape.price[bar])) or tape.price[bar] <= 0:
            return 0.0
        if rules.max_participation is None:
            return math.inf if minutes.volume[bar] > 0 else 0.0
        seen = float(tape.recent[bar])
        return rules.max_participation * min(0.0 if math.isnan(seen) else seen, float(minutes.volume[bar]))

    def unit(day: int) -> float:
        if not rules.impact_coefficient:
            return 0.0
        return 2 / 3 * rules.impact_coefficient * float(tape.volatility[day - 1]) / math.sqrt(float(tape.average_volume[day - 1]))

    def mean(bar: int) -> float:
        return float(minutes.open[bar] + minutes.high[bar] + minutes.low[bar] + minutes.close[bar]) / 4

    def touches(bar: int) -> bool:
        return bool(minutes.volume[bar] > 0 and minutes.low[bar] <= bottom)

    def day_at(bar: int) -> int:
        return (bar - int(tape.first_bar[start])) // 1440 + start

    for day in range(start + 1, data.rows):
        date = data.dates[day].astype(object)
        if params["session"] == "new_york" and str(date) not in trading:
            continue
        moment = datetime(date.year, date.month, date.day, tzinfo=zone) + timedelta(minutes=opens)
        begin = int(moment.timestamp()) // 60 - minutes.first
        noon = begin + 720 - opens
        end = begin + closes - opens
        if end > bars_end:
            break
        top = max(float(v) for v in minutes.high[begin : begin + length])
        bottom = min(float(v) for v in minutes.low[begin : begin + length])
        volume = sum(float(v) for v in minutes.volume[begin : begin + length])
        history["volume"].append(volume)
        history["width"].append(math.log(top / bottom))
        if occupied > begin or top <= bottom or volume <= 0 or not _passes(params["filter"], day, history, data):
            continue
        leave = end - 5 if params["exit"] == "session_end" else bars_end
        bar, entries = begin + length, 0
        while bar < noon and entries < params["max_entries"]:
            if minutes.volume[bar] <= 0:
                bar += 1
                continue
            if params["entry"] == "stop_order":
                level = top + 0.01
                fired = minutes.high[bar] >= level
                order, known = bar, level
                lead = max(level, float(minutes.open[bar]), mean(bar)) if fired else 0.0
            else:
                fired = minutes.close[bar] > top and minutes.open[bar] <= top
                order, known, lead = bar + 1 + rules.latency_bars, float(minutes.close[bar]), None
            if not fired:
                bar += 1
                continue
            if order >= noon:
                break
            broken = next((b for b in range(bar + 1, order) if touches(b)), None)
            if broken is not None or known <= bottom:
                bar = bar + 1 if broken is None else broken + 1
                continue
            today = day_at(order)
            book.reach(today)
            fee, pressure = book.fee(today, rules), unit(today)
            purse = min(book.cash, (capital if constant else book.cash) * min(1.0, risk * known / (known - bottom)))
            stop_buying = min(order + params["entry_wait"], noon)
            if purse < rules.minimum_order:
                bar = stop_buying
                continue
            size = cost_sum = paid = 0.0
            buying, selling, killed = True, None, False
            goal = None
            sold_since_exit, exit_unit, exit_fee, target_fee, first_exit = 0.0, 0.0, 0.0, None, None
            peak, now = 0.0, order
            while now < bars_end:
                if buying and now >= stop_buying:
                    buying = False
                    if size == 0:
                        break
                room = cap(now)
                held_before, goal_before = size, goal
                if buying and minutes.volume[now] > 0 and minutes.open[now] <= bottom and not (lead is not None and now == order):
                    buying = False
                if buying and room > 0:
                    price = lead if lead is not None and now == order else float(tape.price[now])
                    part = min(room, _largest_purchase(purse - paid, price, size, pressure, spread, fee))
                    if part > 0:
                        cost = price * part * (1 + spread) + _impact_dollars(price, size, part, pressure)
                        when = day_at(now)
                        book.reach(when)
                        book.cash -= cost * (1 + fee)
                        book.coins += part
                        book.turnover[when] = book.turnover.get(when, 0.0) + cost
                        size += part
                        cost_sum += cost
                        paid += cost * (1 + fee)
                        peak = size
                        mean_paid = cost_sum / size
                        goal = mean_paid + params["target_multiple"] * (mean_paid - bottom)
                    if part < room:
                        buying = False
                    room -= min(part, room)
                if selling is None and touches(now) and now < (end - 5 if params["exit"] == "session_end" else bars_end):
                    if size == 0:
                        killed = True
                        break
                    buying, selling, first_exit = False, "stop", now
                elif selling is None and params["exit"] == "session_end" and now == end - 5 and size > 0:
                    selling, first_exit = "session end", now
                if selling is not None:
                    if now == first_exit:
                        exit_unit, exit_fee = unit(day_at(now)), None
                    part = min(room, size)
                    if part > 0:
                        price = float(tape.price[now])
                        if selling == "stop" and now == first_exit:
                            price = min(bottom, float(minutes.open[now]), mean(now))
                        value = price * part * (1 - spread) - _impact_dollars(price, sold_since_exit, part, exit_unit)
                        when = day_at(now)
                        if exit_fee is None:
                            exit_fee = book.fee(day_at(first_exit), rules)
                        book.reach(when)
                        book.cash += value * (1 - exit_fee)
                        book.coins -= part
                        book.turnover[when] = book.turnover.get(when, 0.0) + value
                        sold_since_exit += part
                        size -= part
                elif held_before > 0 and goal_before is not None and minutes.volume[now] > 0 and minutes.high[now] > goal_before:
                    buying = False
                    part = min(room, held_before)
                    if part > 0:
                        when = day_at(now)
                        book.reach(when)
                        if target_fee is None:
                            target_fee = book.fee(when, rules)
                        book.cash += part * goal_before * (1 - target_fee)
                        book.coins -= part
                        book.turnover[when] = book.turnover.get(when, 0.0) + part * goal_before
                        size -= part
                if peak > 0 and size <= 1e-12 * peak:
                    size = 0.0
                    break
                now += 1
            if peak == 0:
                bar = now + 1 if killed else stop_buying
                continue
            entries += 1
            if size == 0:
                book.coins = 0.0
                occupied = now + 1
            else:
                occupied = bars_end
            bar = occupied
    book.reach(data.rows)
    return np.array(book.path)
