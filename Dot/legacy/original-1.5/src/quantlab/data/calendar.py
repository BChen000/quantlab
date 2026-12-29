from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import numpy as np

FIRST_SUPPORTED_YEAR = 1990

SPECIAL_CLOSURES = {
    date(1994, 4, 27),
    date(2001, 9, 11),
    date(2001, 9, 12),
    date(2001, 9, 13),
    date(2001, 9, 14),
    date(2004, 6, 11),
    date(2007, 1, 2),
    date(2012, 10, 29),
    date(2012, 10, 30),
    date(2018, 12, 5),
    date(2025, 1, 9),
}


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)


def _observed(day: date) -> date:
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


@lru_cache(maxsize=None)
def nyse_holidays(year: int) -> frozenset[date]:
    days = {
        _nth_weekday(year, 2, 0, 3),
        _easter(year) - timedelta(days=2),
        _last_weekday(year, 5, 0),
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
        _observed(date(year, 12, 25)),
    }
    new_year = date(year, 1, 1)
    if new_year.weekday() != 5:
        days.add(_observed(new_year))
    if year >= 1998:
        days.add(_nth_weekday(year, 1, 0, 3))
    if year >= 2022:
        days.add(_observed(date(year, 6, 19)))
    return frozenset(days | {d for d in SPECIAL_CLOSURES if d.year == year})


def is_nyse_session(day: date) -> bool:
    return day.weekday() < 5 and day not in nyse_holidays(day.year)


def nyse_sessions(first: date, last: date) -> np.ndarray:
    if first.year < FIRST_SUPPORTED_YEAR:
        raise ValueError(f"The NYSE calendar here starts in {FIRST_SUPPORTED_YEAR}.")
    span = (last - first).days + 1
    days = (first + timedelta(days=i) for i in range(span))
    return np.array([d for d in days if is_nyse_session(d)], dtype="datetime64[D]")


def _next_session(day: date, calendar: str) -> date:
    candidate = day + timedelta(days=1)
    if calendar == "24x7":
        return candidate
    while not is_nyse_session(candidate):
        candidate += timedelta(days=1)
    return candidate


def sessions_after_month_end(dates: np.ndarray, calendar: str) -> np.ndarray:
    if calendar == "monthly":
        return np.zeros(len(dates), dtype=np.int64)
    out = np.empty(len(dates), dtype=np.int64)
    days = [d.item() for d in dates.astype("datetime64[D]")]
    for row, day in enumerate(days):
        if _next_session(day, calendar).month != day.month:
            out[row] = 0
        elif calendar == "24x7":
            out[row] = day.day
        else:
            out[row] = sum(is_nyse_session(day.replace(day=k)) for k in range(1, day.day + 1))
    return out
