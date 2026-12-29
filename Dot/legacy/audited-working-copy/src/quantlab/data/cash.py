from __future__ import annotations

import calendar as month_calendar

import numpy as np


def growth_from_monthly_bill(
    dates: np.ndarray, bill_months: np.ndarray, bill_returns: np.ndarray
) -> tuple[np.ndarray, dict[str, object]]:
    table = {str(m): float(r) for m, r in zip(bill_months.astype("datetime64[M]"), bill_returns)}
    known = sorted(table)
    days = dates.astype("datetime64[D]")
    if str(days[0].astype("datetime64[M]")) < known[0]:
        raise ValueError(f"T-bill returns start in {known[0]}, after the first price.")
    carried: set[str] = set()

    def log_daily(month: str) -> float:
        if month in table:
            rate = table[month]
        elif month > known[-1]:
            carried.add(month)
            rate = table[known[-1]]
        else:
            raise ValueError(f"T-bill return missing for {month}.")
        year, number = map(int, month.split("-"))
        return np.log1p(rate) / month_calendar.monthrange(year, number)[1]

    span = np.arange(days[0], days[-1] + np.timedelta64(1, "D"), dtype="datetime64[D]")
    span_months = span.astype("datetime64[M]")
    unique, inverse = np.unique(span_months, return_inverse=True)
    daily = np.array([log_daily(str(m)) for m in unique])[inverse]
    cumulative = np.cumsum(daily)
    at_dates = cumulative[(days - days[0]).astype(int)]
    growth = np.ones(len(days))
    growth[1:] = np.exp(np.diff(at_dates))
    note = {
        "bill_last_month": known[-1],
        "months_carried_forward": sorted(carried),
        "carried_month_details": [
            {"month": month, "source_month": known[-1], "age_months": int(
                np.datetime64(month, "M").astype(int) - np.datetime64(known[-1], "M").astype(int)
            )}
            for month in sorted(carried)
        ],
    }
    return growth, note


def haircut(cash_growth: np.ndarray, dates: np.ndarray, annual_rate: float) -> np.ndarray:
    gaps = np.concatenate(([0], np.diff(dates.astype("datetime64[D]")).astype(int)))
    return cash_growth * np.exp(-annual_rate * gaps / 365.0)
