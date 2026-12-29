from __future__ import annotations

import math

import numpy as np

from ..data.market import MarketData
from .orders import Liquidity, Tape


def _fee_rate(rules: Liquidity, spent: dict[int, float], day: int) -> float:
    total = 0.0
    for back in range(1, 31):
        total += spent.get(day - back, 0.0)
    rate = None
    for floor, bps in rules.fee_tiers:
        if total >= floor:
            rate = bps
    return rate / 10_000


def _impact_dollars(price: float, already: float, size: float, unit: float) -> float:
    if unit == 0 or size == 0:
        return 0.0
    area = unit * ((already + size) ** 1.5 - already**1.5)
    return price * min(area, 0.9 * size)


def _largest_purchase(money: float, price: float, already: float, unit: float, spread: float, fee: float) -> float:
    size = money / (price * (1 + spread) * (1 + fee))
    for _ in range(500):
        cost = (price * size * (1 + spread) + _impact_dollars(price, already, size, unit)) * (1 + fee)
        if cost <= money * (1 + 1e-15):
            return size
        slope = (cost - (price * size * (1 - 1e-7) * (1 + spread) + _impact_dollars(price, already, size * (1 - 1e-7), unit)) * (1 + fee)) / (size * 1e-7)
        size = min(size - (cost - money) / slope, size * (1 - 1e-16))
    return size


def run_orders_slowly(
    data: MarketData,
    tape: Tape,
    targets: np.ndarray,
    rules: Liquidity,
    start: int,
    capital: float,
    constant: bool = False,
) -> np.ndarray:
    spread = rules.half_spread_bps / 10_000
    money, coins = capital, 0.0
    spent: dict[int, float] = {}
    path = [capital]
    goal = float(targets[start, 0])
    parent_side, parent_done, unfinished = None, 0.0, False
    for day in range(start + 1, data.rows):
        ratio, paid_out = float(data.split[day, 0]), float(data.dividend[day, 0])
        money *= float(data.idle[day])
        coins *= ratio
        parent_done *= ratio
        money += coins * paid_out
        mark = float(data.close[day - 1, 0]) / ratio
        wealth = money + coins * mark
        gap = goal - coins * mark / wealth
        want_side = "buy" if gap > 0 else "sell" if gap < 0 else None
        carry = unfinished and want_side == parent_side
        large = abs(gap) > rules.rebalance_band or carry
        buying = goal > 0 and want_side == "buy" and large
        selling = coins > 0 if goal == 0 else want_side == "sell" and large
        purse = min(money, gap * wealth) if buying else 0.0
        load = (coins if goal == 0 else -gap * wealth / mark) if selling else 0.0
        if buying and purse < rules.minimum_order:
            buying = False
        if selling and load * mark < rules.minimum_order:
            selling = False
        unfinished = False
        if buying or selling:
            side = "buy" if buying else "sell"
            if not carry:
                parent_done = 0.0
            parent_side = side
            fee = _fee_rate(rules, spent, day)
            deviation = float(tape.volatility[day - 1])
            usual = float(tape.average_volume[day - 1]) * ratio
            unit = 0.0
            if rules.impact_coefficient:
                unit = (2.0 / 3.0) * rules.impact_coefficient * deviation / math.sqrt(usual)
            opening = int(tape.first_bar[day])
            closing = int(tape.first_bar[day + 1])
            turnover = 0.0
            left_purse, left_load = purse, load
            for bar in range(opening + rules.latency_bars, min(opening + rules.max_wait_bars, closing)):
                price = float(tape.price[bar])
                if not math.isfinite(price) or price <= 0:
                    continue
                if rules.max_participation is None:
                    limit = math.inf if tape.open_mark is None or tape.ceiling[bar] > 0 else 0.0
                else:
                    seen = float(tape.recent[bar])
                    seen = 0.0 if math.isnan(seen) else seen
                    limit = rules.max_participation * min(seen, seen if data.calendar == "NYSE" else float(tape.ceiling[bar]))
                if limit <= 0:
                    continue
                if side == "buy":
                    size = min(limit, _largest_purchase(left_purse, price, parent_done, unit, spread, fee))
                    value = price * size * (1 + spread) + _impact_dollars(price, parent_done, size, unit)
                    money -= value * (1 + fee)
                    left_purse -= value * (1 + fee)
                    coins += size
                    finished = size < limit
                else:
                    size = min(limit, left_load)
                    value = price * size * (1 - spread) - _impact_dollars(price, parent_done, size, unit)
                    money += value * (1 - fee)
                    left_load -= size
                    coins -= size
                    finished = left_load <= 1e-12 * load
                parent_done += size
                turnover += value
                if finished or rules.max_participation is None:
                    break
            spent[day] = turnover
            if side == "buy":
                money = max(money, 0.0)
                unfinished = left_purse >= rules.minimum_order
            else:
                unfinished = left_load > 1e-12 * load
                if goal == 0 and not unfinished:
                    coins = 0.0
        value = money + coins * float(data.close[day, 0])
        if constant:
            path.append(path[-1] * value / capital)
            money, coins = money / value * capital, coins / value * capital
        else:
            path.append(value)
        decision = float(targets[day, 0])
        if not math.isnan(decision):
            goal = decision
    return np.array(path)
