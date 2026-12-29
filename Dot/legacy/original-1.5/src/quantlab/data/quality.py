from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .calendar import nyse_sessions

MAX_DAILY_MOVE = 0.35


def check_bars(frame: pd.DataFrame, calendar: str) -> dict[str, Any]:
    problems: list[str] = []
    warnings: list[str] = []
    dates = frame["date"].to_numpy().astype("datetime64[D]")
    if len(dates) < 2:
        problems.append("fewer than two rows")
    if (np.diff(dates).astype(int) <= 0).any():
        problems.append("dates are not strictly increasing")
    prices = frame[["open", "high", "low", "close"]].to_numpy(dtype=float)
    if not np.isfinite(prices).all():
        problems.append("missing or non-finite prices")
    if (prices <= 0).any():
        problems.append("non-positive prices")
    o, h, l, c = prices.T
    tolerance = 1e-6
    broken = (h + tolerance < np.maximum(o, c)) | (l - tolerance > np.minimum(o, c))
    if broken.any():
        warnings.append(f"{int(broken.sum())} bars where open or close sits outside high-low")
    gross = frame["split"].to_numpy(dtype=float)[1:] * (
        c[1:] + frame["dividend"].to_numpy(dtype=float)[1:]
    ) / c[:-1]
    jumps = np.abs(gross - 1) > MAX_DAILY_MOVE
    if jumps.any():
        worst = str(dates[1:][jumps][0])
        warnings.append(f"{int(jumps.sum())} daily moves above {MAX_DAILY_MOVE:.0%}, first {worst}")
    missing: list[str] = []
    extra: list[str] = []
    if calendar == "24x7" and not problems:
        every_day = np.arange(dates[0], dates[-1] + np.timedelta64(1, "D"))
        missing = [str(d) for d in np.setdiff1d(every_day, dates)]
        if missing:
            problems.append(f"{len(missing)} days missing, first {missing[0]}")
    if calendar == "NYSE" and not problems:
        expected = nyse_sessions(dates[0].item(), dates[-1].item())
        missing = [str(d) for d in np.setdiff1d(expected, dates)]
        extra = [str(d) for d in np.setdiff1d(dates, expected)]
        if missing:
            problems.append(f"{len(missing)} trading days missing, first {missing[0]}")
        if extra:
            problems.append(f"{len(extra)} rows on non-trading days, first {extra[0]}")
    return {
        "passed": not problems,
        "problems": problems,
        "warnings": warnings,
        "rows": int(len(dates)),
        "missing_sessions": missing[:20],
        "extra_sessions": extra[:20],
        "dividends": int((frame["dividend"] > 0).sum()),
        "splits": int((frame["split"] != 1).sum()),
    }


def check_monthly(frame: pd.DataFrame) -> dict[str, Any]:
    problems = []
    months = frame["date"].to_numpy().astype("datetime64[M]").astype(int)
    if (np.diff(months) != 1).any():
        problems.append("months are not consecutive")
    values = frame.drop(columns="date").to_numpy(dtype=float)
    if not np.isfinite(values).all():
        problems.append("missing or non-finite values")
    if (values <= -1).any():
        problems.append("a monthly return is -100% or worse")
    return {"passed": not problems, "problems": problems, "warnings": [], "rows": int(len(months))}


def compare_total_returns(
    left_dates: np.ndarray,
    left_index: np.ndarray,
    right_dates: np.ndarray,
    right_index: np.ndarray,
) -> dict[str, Any]:
    shared, i, j = np.intersect1d(left_dates, right_dates, return_indices=True)
    a = left_index[i][1:] / left_index[i][:-1] - 1
    b = right_index[j][1:] / right_index[j][:-1] - 1
    gap = np.abs(a - b)
    span = shared[-1].astype("datetime64[D]") - shared[0].astype("datetime64[D]")
    years = span.astype(int) / 365.25
    return {
        "shared_dates": int(len(shared)),
        "first": str(shared[0]),
        "last": str(shared[-1]),
        "correlation": float(np.corrcoef(a, b)[0, 1]),
        "median_abs_gap_bps": float(np.median(gap) * 1e4),
        "largest_gap_bps": float(gap.max() * 1e4),
        "largest_gap_date": str(shared[1:][gap.argmax()]),
        "annual_return_left": float((left_index[i][-1] / left_index[i][0]) ** (1 / years) - 1),
        "annual_return_right": float((right_index[j][-1] / right_index[j][0]) ** (1 / years) - 1),
    }


def check_minutes(frame: pd.DataFrame) -> dict[str, Any]:
    problems: list[str] = []
    warnings: list[str] = []
    if len(frame) < 1440:
        return {"passed": False, "problems": ["less than one day of minutes"], "warnings": [], "rows": len(frame)}
    step = np.diff(frame["minute"].to_numpy())
    if (step != 1).any():
        problems.append(f"{int((step != 1).sum())} breaks in the minutes")
    prices = frame[["open", "high", "low", "close"]].to_numpy()
    if not np.isfinite(prices).all() or (prices <= 0).any():
        problems.append("missing or non-positive prices")
    top = np.maximum(prices[:, 0], prices[:, 3])
    bottom = np.minimum(prices[:, 0], prices[:, 3])
    if (prices[:, 1] < top).any() or (prices[:, 2] > bottom).any():
        problems.append("a high or low does not contain the open and close")
    volume = frame["volume"].to_numpy()
    if not np.isfinite(volume).all() or (volume < 0).any():
        problems.append("missing or negative volume")
    empty = volume == 0
    moved = empty & ((prices[:, 0] != prices[:, 3]) | (prices[:, 1] != prices[:, 2]))
    if moved.any():
        problems.append(f"{int(moved.sum())} minutes show a price move without any trade")
    jumps = np.abs(np.diff(np.log(prices[:, 3])))
    if (jumps > 0.2).any():
        warnings.append(f"{int((jumps > 0.2).sum())} minute moves above 20%")
    if int(frame["minute"].iloc[0]) % 1440 or (int(frame["minute"].iloc[-1]) + 1) % 1440:
        problems.append("the minutes do not cover whole UTC days")
    return {
        "passed": not problems,
        "problems": problems,
        "warnings": warnings,
        "rows": int(len(frame)),
        "empty_minutes": int(empty.sum()),
    }
