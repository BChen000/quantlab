from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from ..data.calendar import nyse_sessions
from ..data.market import MarketData
from ..data.minutes import MinuteData
from .orders import (
    EMPTY,
    Allowance,
    Fill,
    Liquidity,
    Tape,
    Trip,
    _affordable,
    _concession,
    closed_trip,
    impact_scale,
    minute_exposure,
    sell,
)
from .types import BacktestResult

EXIT_LEAD = 5
TICK = 0.01
CLOCKS = {"utc": ("UTC", 0, 720, 1440), "new_york": ("America/New_York", 570, 720, 960)}


@dataclass(frozen=True)
class Sessions:
    day: np.ndarray
    open: np.ndarray
    cutoff: np.ndarray
    end: np.ndarray


def session_table(data: MarketData, minutes: MinuteData, session: str, start: int) -> Sessions:
    zone, opens, noon, closes = CLOCKS[session]
    days = data.dates[start + 1 :]
    if session == "new_york":
        trading = nyse_sessions(days[0].astype(object), days[-1].astype(object))
        days = days[np.isin(days, trading)]
    index = np.searchsorted(data.dates, days)
    out = []
    for day in days:
        moment = day.astype(object)
        midnight = datetime(moment.year, moment.month, moment.day, tzinfo=ZoneInfo(zone))
        base = midnight + timedelta(minutes=opens)
        out.append(int(base.astimezone(timezone.utc).timestamp()) // 60 - minutes.first)
    first = np.array(out, dtype=np.int64)
    return Sessions(index, first, first + noon - opens, first + closes - opens)


def session_filter(name: str, data: MarketData, minutes: MinuteData, table: Sessions, length: int) -> np.ndarray:
    allowed = np.ones(len(table.day), dtype=bool)
    if name == "none":
        return allowed
    if name == "trend":
        close = data.close[:, 0]
        for number, day in enumerate(table.day):
            allowed[number] = day >= 20 and close[day - 1] > close[day - 20 : day].mean()
        return allowed
    if name == "relative_volume":
        totals = np.array([minutes.volume[a : a + length].sum() for a in table.open])
        for number in range(len(totals)):
            allowed[number] = number >= 20 and totals[number] > totals[number - 20 : number].mean()
        return allowed
    widths = np.array(
        [np.log(minutes.high[a : a + length].max() / minutes.low[a : a + length].min()) for a in table.open]
    )
    for number in range(len(widths)):
        allowed[number] = number >= 60 and widths[number] < np.median(widths[number - 60 : number])
    return allowed


@dataclass
class SessionRun:
    result: BacktestResult
    trades: list[dict[str, Any]] = field(default_factory=list)
    fills: list[tuple[int, str, Fill]] = field(default_factory=list)
    totals: dict[str, float] = field(default_factory=dict)
    volume_use: dict[str, float] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    half_spread: float = 0.0
    session_outcomes: list[dict[str, Any]] = field(default_factory=list)


class Book:
    def __init__(self, data: MarketData, tape: Tape, start: int, capital: float, constant: bool) -> None:
        self.close = data.close[:, 0]
        self.idle = data.idle
        self.tape = tape
        self.start = start
        self.rows = data.rows
        self.capital = float(capital)
        self.constant = constant
        self.day = start
        self.cash = float(capital)
        self.held = 0.0
        self.last = float(capital)
        self.chain = float(capital)
        self.equity = np.empty(data.rows - start)
        self.traded = np.zeros(data.rows - start)
        self.costs = np.zeros(data.rows - start)
        self.notional = np.zeros(data.rows)
        self.exposed = np.zeros(data.rows - start)
        self.marked = np.zeros(data.rows - start)
        self.opening_cash, self.opening_held = self.cash, self.held
        self.day_fills: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
        self.totals = dict.fromkeys(("fees", "spread", "impact", "notional"), 0.0)

    def day_of(self, bar: int) -> int:
        return self.start + int(np.searchsorted(self.tape.first_bar[self.start :], bar, side="right")) - 1

    def settle(self, day: int) -> None:
        while self.day < day:
            value = self.cash + self.held * self.close[self.day]
            slot = self.day - self.start
            low, high = int(self.tape.first_bar[self.day]), int(self.tape.first_bar[self.day + 1])
            if self.tape.open_mark is None:
                raise ValueError("Session exposure requires minute opening marks.")
            exposure, cash, held = minute_exposure(
                self.tape.open_mark[low:high], low, self.opening_cash, self.opening_held, self.day_fills
            )
            if not np.isclose(cash, self.cash, rtol=1e-10, atol=1e-7) or not np.isclose(held, self.held, rtol=1e-10, atol=1e-8):
                raise RuntimeError("Session minute exposure fill replay did not reconcile.")
            self.exposed[slot] = exposure
            self.marked[slot] = self.held * self.close[self.day] / value
            self.chain *= value / self.last
            self.equity[slot] = self.chain if self.constant else value
            if self.constant and self.held == 0:
                self.cash = self.capital
                value = self.capital
            self.last = value
            self.day += 1
            if self.day < self.rows:
                self.cash *= self.idle[self.day]
            self.opening_cash, self.opening_held = self.cash, self.held
            self.day_fills = []

    def level(self) -> float:
        return self.chain * self.cash / self.last if self.constant else self.cash

    def fee(self, day: int, rules: Liquidity) -> float:
        return rules.fee(float(self.notional[max(day - 30, 0) : day].sum()))

    def scale(self, day: int, rules: Liquidity) -> float:
        return impact_scale(rules, self.tape.volatility[day - 1], self.tape.average_volume[day - 1])

    def book(self, side: int, fill: Fill, fee: float, half: float) -> float:
        paid = 0.0
        if len(fill.bars) == 0:
            return paid
        days = np.searchsorted(self.tape.first_bar, fill.bars, side="right") - 1
        for day in np.unique(days):
            part = days == day
            self.settle(int(day))
            money = float((fill.quantity[part] * fill.price[part]).sum())
            amount = float(fill.quantity[part].sum())
            base = fill.price[part] / (1 + side * (half + fill.concession[part]))
            charge = fee * money
            self.day_fills.append((fill.bars[part], side * fill.quantity[part], -(side + fee) * fill.quantity[part] * fill.price[part]))
            wealth = self.cash + self.held * self.close[day - 1]
            if side > 0:
                self.cash -= money + charge
                self.held += amount
            else:
                self.cash += money - charge
                self.held -= amount
            self.notional[day] += money
            spread = float((fill.quantity[part] * base).sum()) * half
            impact = float((fill.quantity[part] * base * fill.concession[part]).sum())
            for name, value in (("fees", charge), ("spread", spread), ("impact", impact), ("notional", money)):
                self.totals[name] += value
            slot = day - self.start
            self.traded[slot] += money / wealth
            self.costs[slot] = min(self.costs[slot] + (charge + spread + impact) / wealth, 0.999)
            paid += charge
        return paid


def _first(mask: np.ndarray) -> int | None:
    spot = int(mask.argmax()) if len(mask) else 0
    return spot if len(mask) and mask[spot] else None


def _first_low(minutes: MinuteData, begin: int, stop: int, level: float) -> int | None:
    step = 1440
    while begin < stop:
        edge = min(begin + step, stop)
        spot = _first((minutes.low[begin:edge] <= level) & (minutes.volume[begin:edge] > 0))
        if spot is not None:
            return begin + spot
        begin, step = edge, step * 4
    return None


def _joined(parts: list[tuple[int, float, float, float]]) -> Fill:
    if not parts:
        return EMPTY
    bars, amounts, prices, given = zip(*parts)
    return Fill(np.array(bars, dtype=np.int64), np.array(amounts), np.array(prices), np.array(given))


@dataclass
class Opening:
    bought: Fill
    targets: Fill
    goal: float | None
    after: int
    stopped: int | None = None
    void: int | None = None
    cancelled_by: str | None = None


def _open_position(
    minutes: MinuteData,
    tape: Tape,
    allowance: Allowance,
    first: int,
    last: int,
    budget: float,
    fee: float,
    scale: float,
    rules: Liquidity,
    lead: float | None,
    bottom: float,
    multiple: float,
) -> Opening:
    half = rules.half_spread_bps / 1e4
    buys: list[tuple[int, float, float, float]] = []
    held = value = paid = 0.0
    goal: float | None = None
    for bar in range(first, last):
        resting, resting_goal = held, goal
        room = allowance.at(bar)
        done = False
        live = minutes.volume[bar] > 0
        broken = live and minutes.open[bar] <= bottom and (lead is None or bar != first)
        if room > 0 and not broken:
            base = lead if lead is not None and bar == first else float(tape.price[bar])
            part = _affordable(base, budget - paid, room, held, scale, half, fee)
            if part > 0:
                give = float(_concession(np.array([held]), np.array([part]), scale)[0])
                price = base * (1 + half + give)
                buys.append((bar, part, price, give))
                held += part
                value += part * price
                paid += part * price * (1 + fee)
                goal = value / held + multiple * (value / held - bottom)
            done = part < room or budget - paid <= 1e-12 * budget
            room = max(room - part, 0.0)
        if live and minutes.low[bar] <= bottom:
            if held == 0:
                return Opening(EMPTY, EMPTY, None, bar + 1, void=bar)
            return Opening(_joined(buys), EMPTY, goal, bar + 1, stopped=bar, cancelled_by=None if done else "stop")
        if resting > 0 and live and minutes.high[bar] > resting_goal:
            sold = min(room, resting)
            target = _joined([(bar, sold, resting_goal, 0.0)] if sold > 0 else [])
            return Opening(_joined(buys), target, goal, bar + 1, cancelled_by=None if done else "target")
        if done:
            return Opening(_joined(buys), EMPTY, goal, bar + 1)
    return Opening(_joined(buys), EMPTY, goal, last)


def _target_fills(
    minutes: MinuteData, allowance: Allowance, begin: int, stop: int, level: float, quantity: float
) -> Fill:
    parts = []
    left, step = quantity, 1440
    while begin < stop and left > 1e-12 * quantity:
        edge = min(begin + step, stop)
        hit = begin + np.flatnonzero((minutes.high[begin:edge] > level) & (minutes.volume[begin:edge] > 0))
        for bar in hit.tolist():
            take = min(allowance.at(bar), left)
            if take > 0:
                parts.append((bar, take, level, 0.0))
                left -= take
            if left <= 1e-12 * quantity:
                break
        begin, step = edge, step * 4
    return _joined(parts)


def _sell_out(
    tape: Tape, allowance: Allowance, first: int, quantity: float, scale: float, rules: Liquidity, lead: float | None
) -> Fill:
    final = int(tape.first_bar[-1])
    width = 1440
    while True:
        last = min(first + width, final)
        fill = sell(tape, first, last, quantity, 0.0, scale, rules, lead, allowance.room(first, last))
        if last == final or quantity - fill.total <= 1e-12 * quantity:
            return fill
        width *= 4


def _both(first: Fill, second: Fill) -> Fill:
    if len(first.bars) == 0 or len(second.bars) == 0:
        return second if len(first.bars) == 0 else first
    return Fill(*(np.concatenate((getattr(first, n), getattr(second, n))) for n in ("bars", "quantity", "price", "concession")))


def run_sessions(
    data: MarketData,
    minutes: MinuteData,
    tape: Tape,
    params: dict[str, Any],
    rules: Liquidity,
    start: int,
    capital: float,
    constant: bool = False,
    offsets: np.ndarray | None = None,
) -> SessionRun:
    table = session_table(data, minutes, params["session"], start)
    length = int(params["range_minutes"])
    allowed = session_filter(params["filter"], data, minutes, table, length)
    book = Book(data, tape, start, capital, constant)
    half = rules.half_spread_bps / 1e4
    final = int(tape.first_bar[-1])
    risk = params["daily_risk"] / params["max_entries"]
    resting = params["entry"] == "stop_order"
    forced = params["exit"] == "session_end"
    trades: list[dict[str, Any]] = []
    records: list[tuple[int, str, Fill]] = []
    trips: list[dict[str, Any]] = []
    counts = dict.fromkeys(("sessions", "filtered", "no_range", "busy", "no_signal", "too_late", "unfilled", "cancelled_before_a_fill",
                            "eligible_sessions", "entry_attempts", "entered_positions", "completed_trades", "open_positions"), 0)
    outcomes: list[dict[str, Any]] = []
    allowance = Allowance(tape, rules)
    free = 0
    for number in range(len(table.day)):
        begin, cutoff, end = int(table.open[number]), int(table.cutoff[number]), int(table.end[number])
        if end > final:
            break
        counts["sessions"] += 1
        outcome = {"session": str(data.dates[table.day[number]]), "session_open": begin,
                   "eligible": False, "attempts": 0, "entered": 0, "completed": 0,
                   "residual_quantity": 0.0, "reasons": []}
        outcomes.append(outcome)
        if free > begin:
            counts["busy"] += 1
            outcome["reasons"].append("busy")
            continue
        window = slice(begin, begin + length)
        top, bottom = float(minutes.high[window].max()), float(minutes.low[window].min())
        if not (top > bottom and minutes.volume[window].sum() > 0):
            counts["no_range"] += 1
            outcome["reasons"].append("no_range")
            continue
        if not allowed[number]:
            counts["filtered"] += 1
            outcome["reasons"].append("filtered")
            continue
        counts["eligible_sessions"] += 1
        outcome["eligible"] = True
        look = begin + length
        entries = attempts = 0
        while entries < params["max_entries"] and look < cutoff:
            span = slice(look, cutoff)
            live = minutes.volume[span] > 0
            attempts += 1
            if offsets is not None:
                spot = int(offsets[number]) - length if attempts == 1 and offsets[number] >= 0 else None
            elif resting:
                spot = _first((minutes.high[span] >= top + TICK) & live)
            else:
                spot = _first((minutes.close[span] > top) & (minutes.open[span] <= top) & live)
            if spot is None:
                counts["no_signal"] += attempts == 1
                if attempts == 1:
                    outcome["reasons"].append("no_signal")
                break
            if not 0 <= spot < cutoff - look:
                outcome["reasons"].append("offset_outside_eligible_window")
                break
            counts["entry_attempts"] += 1
            outcome["attempts"] += 1
            signal = look + spot
            if resting:
                known = top + TICK
                first, lead = signal, max(known, minutes.open[signal], minutes.average_at(signal))
            else:
                first, lead = signal + 1 + rules.latency_bars, None
                known = float(minutes.close[signal])
            if first >= cutoff:
                counts["too_late"] += 1
                outcome["reasons"].append("too_late")
                break
            early = _first_low(minutes, signal + 1, first, bottom)
            if early is not None or known <= bottom:
                counts["cancelled_before_a_fill"] += 1
                outcome["reasons"].append("cancelled_before_a_fill")
                look = signal + 1 if early is None else early + 1
                continue
            day = book.day_of(first)
            book.settle(day)
            wealth = book.capital if constant else book.cash
            budget = min(book.cash, wealth * min(1.0, risk / ((known - bottom) / known)))
            fee, scale = book.fee(day, rules), book.scale(day, rules)
            last = min(first + int(params["entry_wait"]), cutoff)
            if budget < rules.minimum_order:
                counts["unfilled"] += 1
                outcome["reasons"].append("unfilled")
                look = last
                continue
            opened = _open_position(
                minutes, tape, allowance, first, last, budget, fee, scale, rules, lead, bottom, params["target_multiple"]
            )
            bought = opened.bought
            if len(bought.bars) == 0:
                reason = "unfilled" if opened.void is None else "cancelled_before_a_fill"
                counts[reason] += 1
                outcome["reasons"].append(reason)
                look = opened.after
                continue
            entries += 1
            counts["entered_positions"] += 1
            outcome["entered"] += 1
            leave = end - EXIT_LEAD if forced else final
            quantity = bought.total
            average = float((bought.quantity * bought.price).sum() / quantity)
            target = opened.goal
            before = book.cash
            level = book.level()
            allowance.take(bought)
            allowance.take(opened.targets)
            entry_fee = book.book(1, bought, fee, half)
            left = quantity - opened.targets.total
            done, hit = opened.targets, opened.stopped
            if hit is None:
                hit = _first_low(minutes, opened.after, leave, bottom)
                later = _target_fills(minutes, allowance, opened.after, leave if hit is None else hit, target, left)
                allowance.take(later)
                left -= later.total
                done = _both(done, later)
            exit_fee = 0.0
            if len(done.bars):
                exit_fee += book.book(-1, done, book.fee(book.day_of(int(done.bars[0])), rules), 0.0)
            how = "target"
            rest = EMPTY
            if left > 1e-12 * quantity:
                how = "stop" if hit is not None else "session end" if forced else "still open"
                if hit is not None or forced:
                    at = hit if hit is not None else leave
                    day_out = book.day_of(at)
                    lead_out = min(bottom, minutes.open[at], minutes.average_at(at)) if hit is not None else None
                    rest = _sell_out(tape, allowance, at, left, book.scale(day_out, rules), rules, lead_out)
                    allowance.take(rest)
                    exit_fee += book.book(-1, rest, book.fee(day_out, rules), half)
                    left -= rest.total
            closed = left <= 1e-12 * quantity
            if closed:
                book.held = 0.0
                counts["completed_trades"] += 1
                outcome["completed"] += 1
            else:
                counts["open_positions"] += 1
                outcome["residual_quantity"] = max(float(left), 0.0)
                outcome["reasons"].append("residual_inventory")
            exits = np.concatenate((done.bars, rest.bars))
            finish = int(exits.max()) if len(exits) else final - 1
            free = finish + 1 if closed else final
            gained = float((done.quantity * done.price).sum() + (rest.quantity * rest.price).sum())
            spent = float((bought.quantity * bought.price).sum())
            name = len(trades)
            records += [(name, "entry", bought), (name, "target", done), (name, "stop" if hit is not None else "session end", rest)]
            trades.append(
                {
                    "session": str(data.dates[table.day[number]]),
                    "session_open": begin,
                    "signal": signal,
                    "range_high": top,
                    "range_low": bottom,
                    "first_fill": int(bought.bars[0]),
                    "last_entry_fill": int(bought.bars[-1]),
                    "exit": finish,
                    "how": how,
                    "stop_bar": hit if how == "stop" else None,
                    "entry_cancelled_by": opened.cancelled_by,
                    "quantity": quantity,
                    "entry_price": average,
                    "target_price": target,
                    "budget": budget,
                    "spent": spent,
                    "received": gained,
                    "fees": entry_fee + exit_fee,
                    "filled_share": spent * (1 + fee) / budget,
                    "closed": closed,
                }
            )
            trips.append((book.day_of(int(bought.bars[0])), book.day_of(finish), level, level * book.cash / before, closed))
            look = free
    book.settle(book.rows)
    ledger = []
    for first_day, last_day, before, after, closed in trips:
        value = after if closed else before * float(book.equity[-1] / book.equity[max(first_day - 1 - start, 0)])
        item = closed_trip(Trip(first_day, before), last_day, value, book.idle)
        item["entry"] -= start
        item["exit"] -= start
        ledger.append(item)
    result = BacktestResult(
        dates=data.dates[start:],
        equity=book.equity,
        cash_growth=np.concatenate(([1.0], data.cash_growth[start + 1 :])),
        weights=book.marked[:, None],
        exposure_weights=book.exposed[:, None],
        traded=book.traded,
        costs=book.costs,
        trips=tuple(ledger),
        idle_growth=np.concatenate(([1.0], data.idle[start + 1 :])),
    )
    return SessionRun(result, trades, records, book.totals, counts=counts, half_spread=half, session_outcomes=outcomes)
