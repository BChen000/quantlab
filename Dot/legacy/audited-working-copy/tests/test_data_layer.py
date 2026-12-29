import io
import json
import zipfile
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest

from conftest import bars_frame
from quantlab.data.calendar import nyse_sessions
from quantlab.data.providers import (
    DataError,
    parse_fred,
    parse_lean,
    parse_market_returns,
    parse_yahoo,
)
from quantlab.data.quality import check_bars, check_monthly, compare_total_returns
from quantlab.data.store import build_market, fetch, frame_sha256, load, restore


def lean_zip(rows, name="spy.csv"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, "\n".join(rows))
    return buffer.getvalue()


def test_lean_prices_and_dividends():
    bars = lean_zip(
        ["20210318 00:00,3900000,3950000,3890000,3914800,100", "20210319 00:00,3895000,3910000,3880000,3900000,200"]
    )
    factors = b"20200101,0.9967360,1,1\n20210318,0.9967360,1,391.48\n20501231,1,1,0"
    frame = parse_lean("spy", bars, factors)
    assert frame["close"].tolist() == [391.48, 390.0]
    assert frame["dividend"].tolist() == [0.0, pytest.approx(1.2778, abs=1e-4)]


def test_lean_refuses_an_archive_with_other_files():
    with pytest.raises(DataError):
        parse_lean("spy", lean_zip(["x"], name="../evil.py"), b"")


def yahoo_payload(days, closes, dividends=None, splits=None):
    stamps = [int(datetime(d.year, d.month, d.day, 14, 30, tzinfo=timezone.utc).timestamp()) for d in days]
    events = {}
    if dividends:
        events["dividends"] = {str(stamps[i]): {"amount": a, "date": stamps[i]} for i, a in dividends.items()}
    if splits:
        events["splits"] = {str(stamps[i]): {"date": stamps[i], "splitRatio": r} for i, r in splits.items()}
    quote = {k: closes for k in ("open", "high", "low", "close")} | {"volume": [1000] * len(days)}
    result = {
        "meta": {"exchangeTimezoneName": "America/New_York", "currency": "USD", "instrumentType": "ETF"},
        "timestamp": stamps,
        "events": events,
        "indicators": {"quote": [quote]},
    }
    return json.dumps({"chart": {"result": [result], "error": None}}).encode()


def test_yahoo_format_dividends_and_unfinished_day():
    days = [date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7)]
    raw = yahoo_payload(days, [10.0, 11.0, 12.0], {1: 0.25}, {2: "2:1"})
    during = datetime(2026, 1, 7, 18, 0, tzinfo=timezone.utc)
    after = datetime(2026, 1, 8, 1, 0, tzinfo=timezone.utc)
    frame, meta = parse_yahoo(raw, now=during)
    assert frame["close"].tolist() == [10.0, 11.0]
    assert frame["dividend"].tolist() == [0.0, 0.25]
    frame, meta = parse_yahoo(raw, now=after)
    assert len(frame) == 3
    assert (frame["split"] == 1).all() and meta["price_basis"] == "split_adjusted"
    assert meta["splits_seen"] == ["2:1"]


def test_yahoo_error_is_reported():
    raw = json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}).encode()
    with pytest.raises(DataError):
        parse_yahoo(raw)


def test_monthly_returns_and_fred_parsing():
    text = b"month,market_return,market_excess_return,risk_free_rate,smb,hml,growth_of_1\n1926-07,3.11,2.89,0.22,0,0,1\n1926-08,2.89,2.64,0.25,0,0,1\n"
    frame = parse_market_returns(text)
    assert [str(d)[:10] for d in frame["date"]] == ["1926-07-31", "1926-08-31"]
    assert frame["bill"].tolist() == [0.0022, 0.0025]
    fred = parse_fred("DTB3", b"observation_date,DTB3\n2020-01-01,.\n2020-01-02,1.52\n")
    assert fred["value"].tolist() == [1.52]


def test_quality_gate_finds_missing_days_and_bad_prices():
    dates = nyse_sessions(date(2020, 1, 2), date(2020, 6, 30))
    frame = bars_frame(dates, np.zeros(len(dates)))
    assert check_bars(frame, "NYSE")["passed"]
    hole = check_bars(frame.drop(index=10).reset_index(drop=True), "NYSE")
    assert not hole["passed"] and hole["missing_sessions"] == [str(dates[10])]
    broken = frame.copy()
    broken.loc[5, "close"] = np.nan
    assert not check_bars(broken, "NYSE")["passed"]
    spike = frame.copy()
    spike.loc[20, ["open", "high", "low", "close"]] = 300.0
    assert check_bars(spike, "NYSE")["warnings"]


def test_monthly_gate_finds_a_gap():
    frame = pd.DataFrame(
        {"date": pd.to_datetime(["2020-01-31", "2020-03-31"]), "market": [0.0, 0.0], "bill": [0.0, 0.0]}
    )
    assert not check_monthly(frame)["passed"]


def test_snapshots_are_cached_hashed_and_tamper_evident(lab):
    con, paths = lab["con"], lab["paths"]
    digest = fetch(con, paths, "lean", "SYN")
    lab["state"]["moves"] = np.zeros(len(lab["dates"]))
    assert fetch(con, paths, "lean", "SYN") == digest
    refreshed = fetch(con, paths, "lean", "SYN", refresh=True)
    assert refreshed != digest
    assert fetch(con, paths, "lean", "SYN") == refreshed
    assert frame_sha256(load(paths, digest)) == digest
    target = paths.snapshots / f"{digest}.parquet"
    frame = pd.read_parquet(target)
    frame.loc[3, "close"] *= 1.0001
    frame.to_parquet(target, index=False)
    with pytest.raises(DataError, match="altered"):
        load(paths, digest)
    target.unlink()
    with pytest.raises(DataError, match="different numbers"):
        restore(con, paths, digest)


def test_market_is_built_from_snapshots(lab):
    con, paths = lab["con"], lab["paths"]
    asset, cash = fetch(con, paths, "lean", "SYN"), fetch(con, paths, "french_pinned", "US")
    market, note = build_market(con, paths, asset, cash)
    assert market.rows == len(lab["dates"]) and note["months_carried_forward"] == []
    monthly, _ = build_market(con, paths, cash, cash)
    assert monthly.calendar == "monthly" and monthly.open is None
    assert monthly.total_return_index()[-1, 0] == pytest.approx(1.005 ** (monthly.rows - 1))


def test_source_comparison_annualises_monthly_dates():
    months = np.arange("2010-01", "2020-02", dtype="datetime64[M]")
    index = 1.01 ** np.arange(len(months))
    out = compare_total_returns(months, index, months, index)
    assert out["annual_return_left"] == pytest.approx(1.01**12 - 1, rel=1e-3)
    assert out["largest_gap_bps"] == pytest.approx(0, abs=1e-9)
