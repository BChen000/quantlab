from __future__ import annotations

from typing import Any

import numpy as np

from .data.market import MarketData
from .data.minutes import MinuteData
from .engine.orders import trailing
from .stats.events import adjusted_difference, event_contrast
from .strategies.daily_rules import level_events

FEWEST = 10
SHOWN = ("difference", "low", "high", "p_value", "first_average", "second_average", "first_events", "second_events")


def _forward(level: np.ndarray, days: int) -> np.ndarray:
    out = np.full(len(level), np.nan)
    out[: len(level) - days - 1] = level[1 + days :] - level[1:-days]
    return out


def event_mark_freshness(
    dates: np.ndarray, events: np.ndarray, horizon: int, minutes: MinuteData | None
) -> dict[str, Any]:
    if minutes is None:
        return {"event_count": int(len(events)), "events_with_carried_endpoint": None,
                "carried_start_marks": None, "carried_end_marks": None, "reason": "source minutes unavailable"}
    first = np.array([minutes.bar_of_day(dates[i + 1]) + 5 for i in events], dtype=int)
    final = np.array([minutes.bar_of_day(dates[i + 1 + horizon]) + 5 for i in events], dtype=int)
    if np.any(first < 0) or np.any(final >= minutes.size):
        return {"event_count": int(len(events)), "events_with_carried_endpoint": None,
                "carried_start_marks": None, "carried_end_marks": None, "reason": "source minute coverage incomplete"}
    a, b = minutes.volume[first] <= 0, minutes.volume[final] <= 0
    return {"event_count": int(len(events)), "events_with_carried_endpoint": int((a | b).sum()),
            "carried_start_marks": int(a.sum()), "carried_end_marks": int(b.sum()), "reason": None}


def event_study(
    spec: dict[str, Any], data: MarketData, params: dict[str, Any], start: int,
    minutes: MinuteData | None = None,
) -> dict[str, Any]:
    plan, inference = spec["events"], spec["inference"]
    reps, seed, alpha = inference["reps"], inference["seed"], inference["alpha"]
    crossed, failed = level_events(data, params)
    level = np.log(data.adjusted("open")[:, 0])
    close = np.log(data.total_return_index()[:, 0])
    horizon, block = int(plan["horizon_days"]), int(plan["block_days"])

    def sample(days: int, sides: tuple[int, ...] = (1, -1)) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        span = slice(start, data.rows - days - 1)
        side = np.where(crossed != 0, crossed, failed)[span]
        kept = np.isin(side, sides)
        moves = _forward(level, days)[span] * side
        return moves, (crossed[span] != 0) & kept, (failed[span] != 0) & kept

    def test(days: int, sides: tuple[int, ...], length: int, offset: int, only: str | None = None) -> dict[str, Any] | None:
        moves, first, second = sample(days, sides)
        pair = {None: (first, second), "crossing": (first, None), "failed": (second, None)}[only]
        if min(int(g.sum()) for g in pair if g is not None) < FEWEST:
            return None
        return event_contrast(moves, *pair, max(length, 2 * days), reps, seed + offset, alpha)

    def shown(result: dict[str, Any] | None, **label: Any) -> dict[str, Any]:
        return {**label, **{k: None if result is None else result[k] for k in SHOWN}}

    primary = test(horizon, (1, -1), block, 0)
    if primary is None:
        raise ValueError("There are too few crossings or failed approaches to compare.")
    names = {(1, -1): "both directions", (1,): "from below", (-1,): "from above"}
    sides = [
        shown(primary if way == (1, -1) else test(horizon, way, block, 60 + n), direction=names[way])
        for n, way in enumerate(names)
    ]
    alone = [
        shown(test(horizon, way, block, 70 + 2 * n + k, only), direction=names[way], event=only)
        for n, way in enumerate(names)
        for k, only in enumerate(("crossing", "failed"))
    ]
    moves, first, second = sample(horizon)
    dates = data.dates[start : data.rows - horizon - 1]
    edges = [dates[0], *[np.datetime64(d) for d in spec["sensitivity"].get("split_dates", [])], dates[-1] + np.timedelta64(1, "D")]
    periods = []
    for left, right in zip(edges[:-1], edges[1:]):
        inside = (dates >= left) & (dates < right)
        a, b = first & inside, second & inside
        periods.append(
            {
                "first": str(dates[inside][0]),
                "last": str(dates[inside][-1]),
                "first_events": int(a.sum()),
                "second_events": int(b.sum()),
                "first_average": float(moves[a].mean()) if a.any() else None,
                "second_average": float(moves[b].mean()) if b.any() else None,
                "difference": float(moves[a].mean() - moves[b].mean()) if a.any() and b.any() else None,
            }
        )
    span = slice(start, data.rows - horizon - 1)
    side = np.where(crossed != 0, crossed, failed)
    before = np.full(data.rows, np.nan)
    before[horizon:] = close[horizon:] - close[:-horizon]
    wild = trailing(np.concatenate(([np.nan], np.diff(close))), 30, "std")
    controls = np.column_stack((before * side, wild))[span]
    likeness = {
        name: {
            f"{label}_average": float(controls[group, column].mean())
            for label, group in (("crossing", first), ("failed", second))
        }
        for column, name in enumerate(("move_before_the_event", "volatility_of_30_days"))
    }
    return {
        "primary": primary,
        "horizon_days": horizon,
        "block_days": primary["block_periods"],
        "price": f"from the 00:05 UTC minute-open mark after the event's day ends to the same mark {horizon} days later; zero-volume marks are carried prices, not trades",
        "price_freshness": event_mark_freshness(data.dates, np.flatnonzero(first | second) + start, horizon, minutes),
        "directions": sides,
        "against_zero": alone,
        "other_horizons": [
            shown(test(days, (1, -1), block, 80 + n), horizon_days=days)
            for n, days in enumerate(plan.get("other_horizons", []))
        ],
        "other_blocks": [
            shown(test(horizon, (1, -1), days, 0), block_days=days) for days in plan.get("other_blocks", [])
        ],
        "periods": periods,
        "likeness": likeness,
        "adjusted_for_likeness": adjusted_difference(moves, first, second, np.nan_to_num(controls), 2 * horizon),
    }
