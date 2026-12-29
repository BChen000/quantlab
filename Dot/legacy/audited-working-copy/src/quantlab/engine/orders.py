from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..data.market import MarketData
from ..data.minutes import MinuteData
from .types import BacktestResult

LARGEST_CONCESSION = 0.9


@dataclass(frozen=True)
class Liquidity:
    fee_tiers: tuple[tuple[float, float], ...] = ((0.0, 40.0),)
    half_spread_bps: float = 5.0
    impact_coefficient: float = 0.9
    max_participation: float | None = 0.1
    latency_bars: int = 5
    max_wait_bars: int = 1435
    flow_bars: int = 60
    trailing_days: int = 30
    fill_price: str = "average"
    minimum_order: float = 10.0
    rebalance_band: float = 0.01

    def __post_init__(self) -> None:
        tiers = tuple((float(a), float(b)) for a, b in self.fee_tiers)
        object.__setattr__(self, "fee_tiers", tiers)
        if not tiers or tiers[0][0] != 0 or any(a[0] >= b[0] for a, b in zip(tiers, tiers[1:])):
            raise ValueError("Fee tiers must start at 0 and rise.")
        if min(self.half_spread_bps, self.impact_coefficient, self.minimum_order, self.rebalance_band) < 0:
            raise ValueError("Costs and limits cannot be negative.")
        if any(not 0 <= rate < 10_000 for _, rate in tiers):
            raise ValueError("A fee must be between 0 and 100%.")
        if self.max_participation is not None and not 0 < self.max_participation <= 1:
            raise ValueError("max_participation must be in (0, 1].")
        if self.latency_bars < 0 or self.max_wait_bars <= self.latency_bars or self.flow_bars < 1:
            raise ValueError("An order must wait longer than its delay.")
        if self.trailing_days < 5 or self.fill_price not in ("average", "open"):
            raise ValueError("Use at least 5 trailing days and a known fill price.")

    def fee(self, recent_notional: float) -> float:
        rate = self.fee_tiers[0][1]
        for floor, bps in self.fee_tiers:
            if recent_notional >= floor:
                rate = bps
        return rate / 1e4


@dataclass(frozen=True)
class Tape:
    first_bar: np.ndarray
    price: np.ndarray
    ceiling: np.ndarray
    recent: np.ndarray
    daily_volume: np.ndarray
    volatility: np.ndarray
    average_volume: np.ndarray
    open_mark: np.ndarray | None = None

    @property
    def days(self) -> int:
        return len(self.first_bar) - 1


def trailing(values: np.ndarray, count: int, how: str) -> np.ndarray:
    out = np.full(len(values), np.nan)
    if len(values) >= count:
        windows = np.lib.stride_tricks.sliding_window_view(values, count)
        out[count - 1 :] = windows.mean(axis=1) if how == "mean" else windows.std(axis=1, ddof=1)
    return out


def _known(data: MarketData, daily_volume: np.ndarray, days: int) -> tuple[np.ndarray, np.ndarray]:
    wealth = np.log(data.total_return_index()[:, 0])
    moves = np.concatenate(([np.nan], np.diff(wealth)))
    shares = daily_volume / np.cumprod(data.split[:, 0])
    return trailing(moves, days, "std"), trailing(shares, days, "mean") * np.cumprod(data.split[:, 0])


def minute_tape(data: MarketData, minutes: MinuteData, rules: Liquidity) -> Tape:
    if data.calendar != "24x7" or data.close.shape[1] != 1:
        raise ValueError("Minute execution covers one round-the-clock asset.")
    starts = np.array([minutes.bar_of_day(d) for d in data.dates] + [minutes.bar_of_day(data.dates[-1]) + 1440])
    if starts[-1] > minutes.size:
        raise ValueError("The minutes end before the daily prices.")
    inside = starts[:-1] >= 0
    ends = minutes.close[starts[1:][inside] - 1]
    if np.abs(ends / data.close[inside, 0] - 1).max() > 1e-9:
        raise ValueError("The minute and daily prices disagree.")
    totals = np.concatenate(([0.0], np.cumsum(minutes.volume)))
    daily = np.full(data.rows, np.nan)
    daily[inside] = totals[starts[1:][inside]] - totals[starts[:-1][inside]]
    volatility, average = _known(data, daily, rules.trailing_days)
    price = minutes.average if rules.fill_price == "average" else minutes.open
    return Tape(starts, price, minutes.volume, minutes.recent_volume(rules.flow_bars), daily, volatility, average, minutes.open)


def daily_tape(data: MarketData, rules: Liquidity) -> Tape:
    if data.open is None or data.volume is None or data.close.shape[1] != 1:
        raise ValueError("Daily execution needs opening prices and volume for one asset.")
    if rules.fill_price != "open":
        raise ValueError("With daily bars an order fills at the open.")
    volume = data.volume[:, 0]
    volatility, average = _known(data, volume, rules.trailing_days)
    recent = np.concatenate(([np.nan], average[:-1])) * data.split[:, 0]
    return Tape(np.arange(data.rows + 1), data.open[:, 0], recent, recent, volume, volatility, average)


@dataclass
class Fill:
    bars: np.ndarray
    quantity: np.ndarray
    price: np.ndarray
    concession: np.ndarray

    @property
    def total(self) -> float:
        return float(self.quantity.sum())


EMPTY = Fill(np.empty(0, dtype=np.int64), np.empty(0), np.empty(0), np.empty(0))


def available(tape: Tape, first: int, last: int, rules: Liquidity) -> np.ndarray:
    if last <= first:
        return np.empty(0)
    quoted = np.isfinite(tape.price[first:last]) & (tape.price[first:last] > 0)
    if tape.open_mark is not None:
        quoted &= tape.ceiling[first:last] > 0
    if rules.max_participation is None:
        out = np.zeros(last - first)
        first_live = np.flatnonzero(quoted)
        if len(first_live):
            out[first_live[0]] = np.inf
        return out
    counted = np.minimum(tape.recent[first:last], tape.ceiling[first:last])
    return np.where(quoted, rules.max_participation * np.nan_to_num(counted), 0.0)


class Allowance:
    def __init__(self, tape: Tape, rules: Liquidity) -> None:
        self.tape = tape
        self.rules = rules
        self.used = np.zeros(len(tape.price))

    def room(self, first: int, last: int) -> np.ndarray:
        if last <= first:
            return np.empty(0)
        return np.maximum(available(self.tape, first, last, self.rules) - self.used[first:last], 0.0)

    def at(self, bar: int) -> float:
        if not np.isfinite(self.tape.price[bar]) or self.tape.price[bar] <= 0:
            return 0.0
        if self.rules.max_participation is None:
            return np.inf if self.tape.open_mark is None or self.tape.ceiling[bar] > 0 else 0.0
        counted = min(self.tape.recent[bar], self.tape.ceiling[bar])
        return max(self.rules.max_participation * counted - self.used[bar], 0.0) if counted > 0 else 0.0

    def take(self, fill: "Fill") -> None:
        np.add.at(self.used, fill.bars, fill.quantity)


def impact_scale(rules: Liquidity, volatility: float, average_volume: float) -> float:
    if rules.impact_coefficient == 0:
        return 0.0
    if not (np.isfinite(volatility) and np.isfinite(average_volume) and average_volume > 0):
        raise ValueError("Not enough history to estimate market impact.")
    return 2 / 3 * rules.impact_coefficient * volatility / np.sqrt(average_volume)


def _concession(done: np.ndarray, quantity: np.ndarray, scale: float) -> np.ndarray:
    if scale == 0:
        return np.zeros(len(quantity))
    moved = (done + quantity) ** 1.5 - done**1.5
    return np.minimum(scale * moved / quantity, LARGEST_CONCESSION)


def _prices(tape: Tape, first: int, hit: np.ndarray, lead: float | None) -> np.ndarray:
    base = tape.price[first + hit]
    if lead is not None and len(hit) and hit[0] == 0:
        base[0] = lead
    return base


def sell(
    tape: Tape,
    first: int,
    last: int,
    quantity: float,
    done: float,
    scale: float,
    rules: Liquidity,
    lead: float | None = None,
    room: np.ndarray | None = None,
) -> Fill:
    room = available(tape, first, last, rules) if room is None else room
    if len(room) == 0 or quantity <= 0:
        return EMPTY
    before = np.concatenate(([0.0], np.cumsum(room)[:-1]))
    taken = np.clip(quantity - before, 0.0, room)
    hit = np.flatnonzero(taken > 0)
    taken = taken[hit]
    if len(hit) == 0:
        return EMPTY
    ahead = done + np.concatenate(([0.0], np.cumsum(taken)[:-1]))
    give = _concession(ahead, taken, scale)
    base = _prices(tape, first, hit, lead)
    return Fill(first + hit, taken, base * (1 - rules.half_spread_bps / 1e4 - give), give)


def _spend(price: float, quantity: float, done: float, scale: float, half: float, fee: float) -> float:
    give = scale * ((done + quantity) ** 1.5 - done**1.5) / quantity if quantity > 0 and scale else 0.0
    return price * quantity * (1 + half + min(give, LARGEST_CONCESSION)) * (1 + fee)


def _affordable(price: float, money: float, most: float, done: float, scale: float, half: float, fee: float) -> float:
    high = min(most, money / (price * (1 + half) * (1 + fee)))
    if _spend(price, high, done, scale, half, fee) <= money:
        return high
    low = 0.0
    for _ in range(200):
        middle = 0.5 * (low + high)
        if middle in (low, high):
            break
        if _spend(price, middle, done, scale, half, fee) <= money:
            low = middle
        else:
            high = middle
    return low


def buy(
    tape: Tape,
    first: int,
    last: int,
    budget: float,
    done: float,
    scale: float,
    rules: Liquidity,
    fee: float,
    lead: float | None = None,
    room: np.ndarray | None = None,
) -> Fill:
    room = available(tape, first, last, rules) if room is None else room
    if len(room) == 0 or budget <= 0:
        return EMPTY
    half = rules.half_spread_bps / 1e4
    if rules.max_participation is None:
        live = np.flatnonzero(room > 0)
        if not len(live):
            return EMPTY
        offset = int(live[0])
        price = float(tape.price[first + offset]) if lead is None or offset else lead
        room[offset] = budget / (price * (1 + half) * (1 + fee))
    hit = np.flatnonzero(room > 0)
    if len(hit) == 0:
        return EMPTY
    room = room[hit]
    base = _prices(tape, first, hit, lead)
    ahead = done + np.concatenate(([0.0], np.cumsum(room)[:-1]))
    give = _concession(ahead, room, scale)
    paid = np.cumsum(base * room * (1 + half + give) * (1 + fee))
    stop = int(np.searchsorted(paid, budget, side="right"))
    if stop < len(hit):
        left = budget - (paid[stop - 1] if stop else 0.0)
        part = _affordable(float(base[stop]), left, float(room[stop]), float(ahead[stop]), scale, half, fee)
        if part > 0:
            room = np.append(room[:stop], part)
            stop += 1
            give = _concession(ahead[:stop], room, scale)
    room, base, give, hit = room[:stop], base[:stop], give[:stop], hit[:stop]
    if len(hit) == 0:
        return EMPTY
    return Fill(first + hit, room, base * (1 + half + give), give)


def minute_exposure(
    marks: np.ndarray,
    first: int,
    cash: float,
    held: float,
    fills: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> tuple[float, float, float]:
    if not len(marks):
        raise ValueError("Exposure needs at least one opening mark.")
    if not fills:
        weights = held * marks / (cash + held * marks) if held else np.zeros(1)
        return float(weights.mean()), cash, held
    bars = np.concatenate([f[0] for f in fills]) - first
    quantities = np.concatenate([f[1] for f in fills])
    cash_changes = np.concatenate([f[2] for f in fills])
    if ((bars < 0) | (bars >= len(marks))).any():
        raise ValueError("Fill lies outside the exposure interval.")
    order = np.argsort(bars, kind="stable")
    running = held + np.cumsum(quantities[order])
    tolerance = 1e-10 * max(abs(held), float(np.abs(quantities).sum()), 1.0)
    if running.min(initial=0.0) < -tolerance:
        raise ValueError("Fill replay sold more inventory than held.")
    changes = np.bincount(bars, weights=quantities, minlength=len(marks))
    spend = np.bincount(bars, weights=cash_changes, minlength=len(marks))
    positions = held + np.cumsum(np.r_[0.0, changes[:-1]])
    positions = np.maximum(positions, 0.0)
    purses = cash + np.cumsum(np.r_[0.0, spend[:-1]])
    invested = positions * marks
    nav = purses + invested
    if (nav <= 0).any() or not np.isfinite(nav).all():
        raise ValueError("Nonpositive or invalid opening NAV in fill replay.")
    return float((invested / nav).mean()), cash + float(spend.sum()), max(held + float(changes.sum()), 0.0)


@dataclass
class OrderRun:
    result: BacktestResult
    orders: list[dict[str, Any]] = field(default_factory=list)
    fills: list[tuple[int, Fill]] = field(default_factory=list)
    trips: list[dict[str, Any]] = field(default_factory=list)
    totals: dict[str, float] = field(default_factory=dict)
    volume_use: dict[str, float] = field(default_factory=dict)


@dataclass
class Trip:
    entry: int
    before: float


def recent_notional(notional: np.ndarray, day: int, days: int = 30) -> float:
    return float(notional[max(day - days, 0) : day].sum())


def run_orders(
    data: MarketData,
    tape: Tape,
    targets: np.ndarray,
    rules: Liquidity,
    start: int,
    capital: float,
    constant: bool = False,
    keep: bool = True,
) -> OrderRun:
    rows = data.rows
    idle = data.idle
    split, dividend, close = data.split[:, 0], data.dividend[:, 0], data.close[:, 0]
    half = rules.half_spread_bps / 1e4
    wanted = targets[:, 0]
    if np.isnan(wanted[start]):
        raise ValueError("There is no decision on the first day.")
    if np.nanmin(wanted) < 0 or np.nanmax(wanted) > 1 + 1e-12:
        raise ValueError("Targets must lie between 0 and 1.")
    cash, held = float(capital), 0.0
    equity = np.empty(rows - start)
    weights = np.zeros(rows - start)
    exposed = np.zeros(rows - start) if tape.open_mark is not None else None
    traded = np.zeros(rows - start)
    costs = np.zeros(rows - start)
    notional = np.zeros(rows)
    equity[0] = capital
    chain = float(capital)
    run = OrderRun(result=None)
    totals = dict.fromkeys(("fees", "spread", "impact", "delay", "notional"), 0.0)
    goal = float(wanted[start])
    side, done, open_order = 0, 0.0, False
    trip: Trip | None = None
    allowance = Allowance(tape, rules)
    for day in range(start + 1, rows):
        slot = day - start
        cash *= idle[day]
        held *= split[day]
        cash += held * dividend[day]
        done *= split[day]
        reference = close[day - 1] / split[day]
        wealth = cash + held * reference
        weight = held * reference / wealth
        gap = goal - weight
        opening_cash, opening_held = cash, held
        day_fills = []
        direction, budget, quantity = 0, 0.0, 0.0
        carry = open_order and np.sign(gap) == side and gap != 0
        if goal == 0:
            if held * reference >= rules.minimum_order:
                direction, quantity = -1, held
        elif gap > rules.rebalance_band or (carry and gap > 0):
            budget = min(cash, gap * wealth)
            direction = 1 if budget >= rules.minimum_order else 0
        elif gap < -rules.rebalance_band or (carry and gap < 0):
            quantity = -gap * wealth / reference
            direction = -1 if quantity * reference >= rules.minimum_order else 0
        open_order = False
        if direction:
            if direction != side or not carry:
                done = 0.0
            side = direction
            first = int(tape.first_bar[day]) + rules.latency_bars
            last = min(int(tape.first_bar[day]) + rules.max_wait_bars, int(tape.first_bar[day + 1]))
            volatility = tape.volatility[day - 1]
            average = tape.average_volume[day - 1] * split[day]
            scale = impact_scale(rules, volatility, average)
            fee = rules.fee(recent_notional(notional, day))
            if direction > 0:
                fill = buy(tape, first, last, budget, done, scale, rules, fee, room=allowance.room(first, last))
            else:
                fill = sell(tape, first, last, quantity, done, scale, rules, room=allowance.room(first, last))
            allowance.take(fill)
            money = float((fill.quantity * fill.price).sum())
            base = tape.price[fill.bars]
            amount = fill.total
            paid = fee * money
            if len(fill.bars):
                day_fills.append((fill.bars, direction * fill.quantity, -(direction + fee) * fill.quantity * fill.price))
            if direction > 0:
                if held == 0 and amount > 0 and trip is None:
                    trip = Trip(day, wealth * (chain / capital if constant else 1.0))
                cash = max(cash - money - paid, 0.0)
                held += amount
                open_order = budget - money - paid >= rules.minimum_order
            else:
                cash += money - paid
                held = held - amount
                if quantity - amount <= 1e-12 * quantity:
                    held = 0.0 if goal == 0 else held
                    open_order = False
                else:
                    open_order = True
            done += amount
            notional[day] = money
            pieces = {
                "fees": paid,
                "spread": float((fill.quantity * base).sum()) * half,
                "impact": float((fill.quantity * base * fill.concession).sum()),
                "delay": direction * float((fill.quantity * (base - reference)).sum()),
                "notional": money,
            }
            for name, value in pieces.items():
                totals[name] += value
            traded[slot] = money / wealth
            costs[slot] = min((pieces["fees"] + pieces["spread"] + pieces["impact"]) / wealth, 0.999)
            run.fills.append((len(run.fills), fill))
            if keep:
                run.orders.append(
                    {
                        "decided": str(data.dates[day - 1]),
                        "side": "buy" if direction > 0 else "sell",
                        "continues": bool(carry),
                        "wanted": float(budget if direction > 0 else quantity * reference),
                        "filled": money + paid if direction > 0 else money,
                        "quantity": amount,
                        "average_price": money / amount if amount else None,
                        "reference_price": float(reference),
                        "first_bar": int(first),
                        "last_bar": int(last),
                        "first_fill": int(fill.bars[0]) if len(fill.bars) else None,
                        "last_fill": int(fill.bars[-1]) if len(fill.bars) else None,
                        "fee_rate": fee,
                        "impact_scale": scale,
                        "quantity_before": done - amount,
                        "complete": not open_order,
                        "share_of_average_day": amount / average if average > 0 else None,
                        **{k: pieces[k] for k in ("fees", "spread", "impact", "delay")},
                    }
                )
        value = cash + held * close[day]
        weights[slot] = held * close[day] / value
        if exposed is not None:
            first, last = int(tape.first_bar[day]), int(tape.first_bar[day + 1])
            exposed[slot], replay_cash, replay_held = minute_exposure(
                tape.open_mark[first:last], first, opening_cash, opening_held, day_fills
            )
            if not np.isclose(replay_cash, cash, rtol=1e-10, atol=1e-7) or not np.isclose(replay_held, held, rtol=1e-10, atol=1e-8):
                raise RuntimeError("Minute exposure fill replay did not reconcile.")
        if constant:
            chain *= value / capital
            equity[slot] = chain
            cash, held = cash * capital / value, held * capital / value
        else:
            equity[slot] = value
        if trip is not None and held == 0:
            run.trips.append(closed_trip(trip, day, equity[slot], idle))
            trip = None
        if not np.isnan(wanted[day]):
            goal = float(wanted[day])
    if trip is not None:
        run.trips.append(closed_trip(trip, rows - 1, equity[-1], idle))
    for item in run.trips:
        item["entry"] -= start
        item["exit"] -= start
    run.totals = totals
    run.result = BacktestResult(
        dates=data.dates[start:],
        equity=equity,
        cash_growth=np.concatenate(([1.0], data.cash_growth[start + 1 :])),
        weights=weights[:, None],
        traded=traded,
        costs=costs,
        trips=tuple(run.trips),
        idle_growth=np.concatenate(([1.0], idle[start + 1 :])),
        exposure_weights=exposed[:, None] if exposed is not None else None,
    )
    return run


def closed_trip(trip: Trip, day: int, after: float, idle: np.ndarray) -> dict[str, Any]:
    return {
        "entry": trip.entry,
        "exit": day,
        "before": trip.before,
        "after": float(after),
        "idle": float(np.prod(idle[trip.entry + 1 : day + 1])),
    }
