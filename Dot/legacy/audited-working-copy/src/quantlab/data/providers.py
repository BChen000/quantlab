from __future__ import annotations

import bz2
import io
import json
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

import numpy as np
import pandas as pd
import requests

from ..canon import canonical_json, sha256_bytes
from .minutes import carried_mark_summary

LEAN_COMMIT = "b07eecfc0dfcb1cf375acface16fa080288327cb"
LEAN_ROOT = f"https://raw.githubusercontent.com/QuantConnect/Lean/{LEAN_COMMIT}/Data/equity/usa"
MARKET_COMMIT = "c8a2ce447b9e7669bd1e0103a5949224fb3cd2fe"
MARKET_URL = (
    "https://raw.githubusercontent.com/datasets/us-market-returns/{ref}"
    "/data/us-market-returns-monthly.csv"
)
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={symbol}"
BITSTAMP_COMMIT = "ad7813bb6f8a5dd21c86565ad8f65d79f6bf031e"
BITSTAMP_ROOT = "https://raw.githubusercontent.com/ff137/bitstamp-btcusd-minute-data/{ref}/data"
BITSTAMP_FILES = (
    "historical/btcusd_bitstamp_1min_2012-2025.csv.gz",
    "updates/btcusd_bitstamp_1min_latest.csv",
)
BITSTAMP_DELAY = 300
MINUTES_FROM = 1364774400
INDUSTRY_COMMIT = "fce0e34a202d76ad61269b407d9c8507be2d8b58"
INDUSTRY_URL = (
    f"https://raw.githubusercontent.com/bashtage/linearmodels/{INDUSTRY_COMMIT}"
    "/linearmodels/datasets/french/french.csv.bz2"
)
INDUSTRIES = ("NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other")
MAX_BYTES = 60_000_000
MAX_MINUTE_BYTES = 250_000_000
BAR_COLUMNS = ["date", "open", "high", "low", "close", "volume", "dividend", "split"]


class DataError(RuntimeError):
    pass


@dataclass(frozen=True)
class Fetched:
    frame: pd.DataFrame
    kind: str
    calendar: str
    source_url: str
    raw: bytes
    meta: dict[str, Any]


def _get(
    url: str, params: dict[str, Any] | None = None, attempts: int = 4, limit: int = MAX_BYTES
) -> bytes:
    headers = {"User-Agent": "Mozilla/5.0 (QuantLab personal research)"}
    problem = "no response"
    for attempt in range(attempts):
        try:
            reply = requests.get(url, params=params, headers=headers, timeout=60)
            if reply.status_code == 200:
                if len(reply.content) > limit:
                    raise DataError(f"{url} returned more than {limit} bytes.")
                return reply.content
            problem = f"HTTP {reply.status_code}"
            if reply.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as error:
            problem = type(error).__name__
        if attempt + 1 < attempts:
            time.sleep(2.0 * 2**attempt)
    raise DataError(f"Could not download {url}: {problem}")


def _bars(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame[BAR_COLUMNS].copy()
    frame["date"] = frame["date"].to_numpy().astype("datetime64[D]").astype("datetime64[s]")
    for column in BAR_COLUMNS[1:]:
        frame[column] = frame[column].astype("float64")
    return frame.reset_index(drop=True)


def parse_lean(symbol: str, bars: bytes, factors: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(bars)) as archive:
        names = archive.namelist()
        if names != [f"{symbol}.csv"] or archive.getinfo(names[0]).file_size > MAX_BYTES:
            raise DataError("Unexpected contents in the LEAN archive.")
        text = archive.read(names[0]).decode("ascii")
    frame = pd.read_csv(
        io.StringIO(text), header=None, names=["date", "open", "high", "low", "close", "volume"]
    )
    frame["date"] = pd.to_datetime(frame["date"].str.slice(0, 8), format="%Y%m%d")
    for column in ("open", "high", "low", "close"):
        frame[column] = frame[column] / 10_000.0
    frame["dividend"] = 0.0
    frame["split"] = 1.0
    table = pd.read_csv(
        io.StringIO(factors.decode("ascii")),
        header=None,
        names=["date", "price_factor", "split_factor", "reference"],
    )
    table["date"] = pd.to_datetime(table["date"].astype(str), format="%Y%m%d")
    if not (table["split_factor"] == 1).all():
        raise DataError("This LEAN symbol has splits, which this parser does not support.")
    dates = frame["date"].to_numpy()
    closes = frame["close"].to_numpy()
    for now, after in zip(table.itertuples(), table.iloc[1:].itertuples()):
        if now.price_factor == after.price_factor:
            continue
        previous = np.searchsorted(dates, np.datetime64(now.date), side="right") - 1
        if previous < 0 or previous + 1 >= len(dates):
            continue
        if abs(closes[previous] / now.reference - 1) > 0.02:
            raise DataError(f"LEAN factor row {now.date.date()} disagrees with the close.")
        amount = now.reference * (1 - now.price_factor / after.price_factor)
        frame.loc[previous + 1, "dividend"] = round(amount, 4)
    return _bars(frame)


def fetch_lean(symbol: str) -> Fetched:
    ticker = symbol.lower()
    bars_url = f"{LEAN_ROOT}/daily/{ticker}.zip"
    bars = _get(bars_url)
    factors = _get(f"{LEAN_ROOT}/factor_files/{ticker}.csv")
    return Fetched(
        frame=parse_lean(ticker, bars, factors),
        kind="bars",
        calendar="NYSE",
        source_url=bars_url,
        raw=bars + b"\0" + factors,
        meta={"price_basis": "raw", "commit": LEAN_COMMIT, "dividends": "from factor file"},
    )


def parse_yahoo(payload: bytes, now: datetime | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    chart = json.loads(payload)["chart"]
    if chart.get("error"):
        raise DataError(f"Yahoo refused the request: {canonical_json(chart['error'])[:200]}")
    result = chart["result"][0]
    meta = result["meta"]
    zone = meta["exchangeTimezoneName"]
    stamps = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(zone)
    quote = result["indicators"]["quote"][0]
    frame = pd.DataFrame({k: quote[k] for k in ("open", "high", "low", "close", "volume")})
    frame["date"] = stamps.tz_localize(None).normalize()
    frame["dividend"] = 0.0
    frame["split"] = 1.0
    events = result.get("events", {})
    for item in events.get("dividends", {}).values():
        day = pd.Timestamp(item["date"], unit="s", tz="UTC").tz_convert(zone)
        hit = frame["date"] == day.tz_localize(None).normalize()
        if hit.sum() != 1:
            raise DataError(f"Yahoo dividend on {day.date()} has no matching bar.")
        frame.loc[hit, "dividend"] += float(item["amount"])
    today = pd.Timestamp(now or datetime.now(timezone.utc)).tz_convert(zone)
    finished = today.hour >= 18
    last_allowed = today.tz_localize(None).normalize() - pd.Timedelta(days=0 if finished else 1)
    frame = frame[(frame["date"] <= last_allowed) & frame["close"].notna()]
    frame = frame.drop_duplicates("date", keep="last").sort_values("date")
    note = {
        "price_basis": "split_adjusted",
        "splits_seen": sorted(s["splitRatio"] for s in events.get("splits", {}).values()),
        "currency": meta.get("currency"),
        "instrument": meta.get("instrumentType"),
    }
    return _bars(frame), note


def fetch_yahoo(symbol: str) -> Fetched:
    url = YAHOO_URL.format(symbol=symbol)
    params = {
        "period1": 0,
        "period2": int(time.time()),
        "interval": "1d",
        "events": "div,splits",
        "includeAdjustedClose": "true",
    }
    raw = _get(url, params)
    frame, meta = parse_yahoo(raw)
    calendar = "24x7" if meta["instrument"] == "CRYPTOCURRENCY" else "NYSE"
    return Fetched(frame, "bars", calendar, url, raw, meta)


def parse_market_returns(payload: bytes) -> pd.DataFrame:
    table = pd.read_csv(io.BytesIO(payload))
    months = pd.PeriodIndex(table["month"], freq="M")
    return pd.DataFrame(
        {
            "date": months.to_timestamp(how="end").normalize().to_numpy().astype("datetime64[s]"),
            "market": table["market_return"].to_numpy(dtype=float) / 100.0,
            "bill": table["risk_free_rate"].to_numpy(dtype=float) / 100.0,
        }
    )


def _market(ref: str) -> Fetched:
    url = MARKET_URL.format(ref=ref)
    raw = _get(url)
    meta = {"origin": "Kenneth R. French Data Library", "ref": ref}
    return Fetched(parse_market_returns(raw), "monthly_returns", "monthly", url, raw, meta)


def fetch_market_pinned(symbol: str) -> Fetched:
    return _market(MARKET_COMMIT)


def fetch_market_latest(symbol: str) -> Fetched:
    return _market("main")


def parse_industries(payload: bytes) -> pd.DataFrame:
    unpacker = bz2.BZ2Decompressor()
    text = unpacker.decompress(payload, MAX_BYTES)
    if not unpacker.eof:
        raise DataError("The industry file is larger than expected.")
    table = pd.read_csv(io.BytesIO(text))
    missing = [n for n in ("dates", "RF", *INDUSTRIES) if n not in table]
    if missing:
        raise DataError(f"The industry file has no column {missing[0]}.")
    months = pd.PeriodIndex(pd.to_datetime(table["dates"]), freq="M")
    out = {"date": months.to_timestamp(how="end").normalize().to_numpy().astype("datetime64[s]")}
    for name in INDUSTRIES:
        out[name] = table[name].to_numpy(dtype=float)
    out["bill"] = table["RF"].to_numpy(dtype=float)
    return pd.DataFrame(out)


def fetch_industries_pinned(symbol: str) -> Fetched:
    if symbol != "US12":
        raise DataError("The industry file holds one set, US12.")
    raw = _get(INDUSTRY_URL)
    meta = {
        "origin": "Kenneth R. French Data Library, as shipped with the linearmodels package",
        "ref": INDUSTRY_COMMIT,
        "calendar": "monthly",
    }
    return Fetched(parse_industries(raw), "monthly_panel", "monthly", INDUSTRY_URL, raw, meta)


def _days_from_minutes(minutes: pd.DataFrame) -> pd.DataFrame:
    stamp = minutes["timestamp"].to_numpy(dtype=np.int64)
    if (np.diff(stamp) <= 0).any() or (stamp % 60 != 0).any():
        raise DataError("Minute rows are out of order.")
    second = stamp % 86400
    work = pd.DataFrame(
        {
            "day": stamp // 86400,
            "high": minutes["high"].to_numpy(dtype=float),
            "low": minutes["low"].to_numpy(dtype=float),
            "volume": minutes["volume"].to_numpy(dtype=float),
            "rows": 1,
            "quiet": (minutes["volume"].to_numpy(dtype=float) == 0).astype(int),
            "open_carried": ((second == BITSTAMP_DELAY) & (minutes["volume"].to_numpy(dtype=float) == 0)).astype(int),
            "close_carried": ((second == 86340) & (minutes["volume"].to_numpy(dtype=float) == 0)).astype(int),
            "open": np.where(second == BITSTAMP_DELAY, minutes["open"].to_numpy(dtype=float), np.nan),
            "close": np.where(second == 86340, minutes["close"].to_numpy(dtype=float), np.nan),
        }
    )
    return _merge_days(work)


def _merge_days(parts: pd.DataFrame) -> pd.DataFrame:
    return parts.groupby("day", as_index=False).agg(
        {
            "high": "max",
            "low": "min",
            "volume": "sum",
            "rows": "sum",
            "quiet": "sum",
            "open_carried": "sum",
            "close_carried": "sum",
            "open": "max",
            "close": "max",
        }
    )


def parse_bitstamp(files: tuple[bytes, ...]) -> tuple[pd.DataFrame, dict[str, Any]]:
    parts = []
    newest = -1
    for payload in files:
        packed = payload[:2] == b"\x1f\x8b"
        reader = pd.read_csv(
            io.BytesIO(payload), compression="gzip" if packed else None, chunksize=1_000_000
        )
        for chunk in reader:
            if list(chunk.columns) != ["timestamp", "open", "high", "low", "close", "volume"]:
                raise DataError("The Bitstamp file has an unexpected layout.")
            chunk = chunk[chunk["timestamp"] > newest]
            if len(chunk):
                newest = int(chunk["timestamp"].iloc[-1])
                parts.append(_days_from_minutes(chunk))
    days = _merge_days(pd.concat(parts, ignore_index=True))
    whole = days["open"].notna() & days["close"].notna()
    whole &= (days["rows"] == 1440) | (days.index == 0)
    if not whole.iloc[:-1].all():
        first = pd.Timestamp(int(days.loc[~whole, "day"].iloc[0]) * 86400, unit="s").date()
        raise DataError(f"Minutes are missing on {first}.")
    days = days[whole].reset_index(drop=True)
    days["date"] = pd.to_datetime(days["day"] * 86400, unit="s")
    days["dividend"] = 0.0
    days["split"] = 1.0
    recent = days[days["date"] >= "2013-04-01"]
    closed = recent[recent["quiet"] >= recent["rows"]]
    note = {
        "price_basis": "raw",
        "instrument": "CRYPTOCURRENCY",
        "exchange": "Bitstamp",
        "day": "00:00 to 24:00 UTC",
        "open_is": "price at 00:05 UTC, five minutes after the signal",
        "days_without_a_trade_since_april_2013": [str(d.date()) for d in closed["date"]],
        "days_mostly_without_trades_since_april_2013": int((recent["quiet"] >= 720).sum()),
        "stale_00_05_open_dates": [str(d.date()) for d in days.loc[days["open_carried"] > 0, "date"]],
        "stale_daily_close_dates": [str(d.date()) for d in days.loc[days["close_carried"] > 0, "date"]],
        "daily_price_freshness": "zero-volume source minutes are carried marks; minute-level age not recoverable from the daily snapshot",

    }
    return _bars(days), note


def _bitstamp(ref: str) -> Fetched:
    root = BITSTAMP_ROOT.format(ref=ref)
    files = tuple(_get(f"{root}/{name}", limit=MAX_MINUTE_BYTES) for name in BITSTAMP_FILES)
    frame, note = parse_bitstamp(files)
    note["ref"] = ref
    note["minute_files_sha256"] = {n: sha256_bytes(f) for n, f in zip(BITSTAMP_FILES, files)}
    raw = frame.assign(date=frame["date"].dt.strftime("%Y-%m-%d")).to_csv(
        index=False, float_format="%.10g", lineterminator="\n"
    ).encode("ascii")
    return Fetched(frame, "bars", "24x7", root, raw, note)


def parse_bitstamp_minutes(files: tuple[bytes, ...]) -> tuple[pd.DataFrame, dict[str, Any]]:
    parts = []
    newest = MINUTES_FROM - 1
    for payload in files:
        packed = payload[:2] == b"\x1f\x8b"
        reader = pd.read_csv(
            io.BytesIO(payload), compression="gzip" if packed else None, chunksize=1_000_000
        )
        for chunk in reader:
            if list(chunk.columns) != ["timestamp", "open", "high", "low", "close", "volume"]:
                raise DataError("The Bitstamp file has an unexpected layout.")
            chunk = chunk[chunk["timestamp"] > newest]
            if len(chunk):
                newest = int(chunk["timestamp"].iloc[-1])
                parts.append(chunk)
    if not parts:
        raise DataError("The Bitstamp files hold no usable minutes.")
    table = pd.concat(parts, ignore_index=True)
    whole = len(table) - (int(table["timestamp"].iloc[-1]) // 60 + 1) % 1440
    table = table.iloc[:whole] if whole > 0 else table.iloc[:0]
    frame = pd.DataFrame({"minute": table["timestamp"].to_numpy(dtype=np.int64) // 60})
    for name in ("open", "high", "low", "close", "volume"):
        frame[name] = table[name].to_numpy(dtype=float)
    if (table["timestamp"].to_numpy(dtype=np.int64) % 60 != 0).any():
        raise DataError("Minute rows are not on whole minutes.")
    note = {
        "exchange": "Bitstamp",
        "instrument": "CRYPTOCURRENCY",
        "volume_unit": "bitcoin",
        "empty_minutes": "no trade; the source repeats the last price and sets the volume to 0",
        "share_of_empty_minutes": round(float((frame["volume"] == 0).mean()), 6) if len(frame) else None,
        "carried_mark_age": carried_mark_summary(frame["volume"].to_numpy(dtype=float)),
    }
    return frame, note


def _bitstamp_minutes(ref: str) -> Fetched:
    root = BITSTAMP_ROOT.format(ref=ref)
    files = tuple(_get(f"{root}/{name}", limit=MAX_MINUTE_BYTES) for name in BITSTAMP_FILES)
    frame, note = parse_bitstamp_minutes(files)
    digests = {n: sha256_bytes(f) for n, f in zip(BITSTAMP_FILES, files)}
    note.update({"ref": ref, "minute_files_sha256": digests, "raw_archive": "holds only the two file hashes"})
    raw = canonical_json({"ref": ref, "files": digests}).encode("utf-8")
    return Fetched(frame, "minutes", "24x7", root, raw, note)


def fetch_bitstamp_minutes_pinned(symbol: str) -> Fetched:
    if symbol.upper() != "BTCUSD":
        raise DataError("The Bitstamp minute files hold only BTCUSD.")
    return _bitstamp_minutes(BITSTAMP_COMMIT)


def fetch_bitstamp_minutes_latest(symbol: str) -> Fetched:
    if symbol.upper() != "BTCUSD":
        raise DataError("The Bitstamp minute files hold only BTCUSD.")
    return _bitstamp_minutes("main")


def fetch_bitstamp_pinned(symbol: str) -> Fetched:
    if symbol.upper() != "BTCUSD":
        raise DataError("The Bitstamp minute files hold only BTCUSD.")
    return _bitstamp(BITSTAMP_COMMIT)


def fetch_bitstamp_latest(symbol: str) -> Fetched:
    if symbol.upper() != "BTCUSD":
        raise DataError("The Bitstamp minute files hold only BTCUSD.")
    return _bitstamp("main")


def parse_fred(symbol: str, payload: bytes) -> pd.DataFrame:
    table = pd.read_csv(io.BytesIO(payload), na_values=["."])
    if table.shape[1] != 2:
        raise DataError("FRED returned an unexpected layout.")
    table.columns = ["date", "value"]
    table["date"] = pd.to_datetime(table["date"]).to_numpy().astype("datetime64[s]")
    return table.dropna().reset_index(drop=True)


def fetch_fred(symbol: str) -> Fetched:
    url = FRED_URL.format(symbol=symbol)
    raw = _get(url)
    return Fetched(parse_fred(symbol, raw), "series", "none", url, raw, {"unit": "percent"})


PROVIDERS: dict[str, Callable[[str], Fetched]] = {
    "lean": fetch_lean,
    "yahoo": fetch_yahoo,
    "french_pinned": fetch_market_pinned,
    "french_latest": fetch_market_latest,
    "industries_pinned": fetch_industries_pinned,
    "fred": fetch_fred,
    "bitstamp_pinned": fetch_bitstamp_pinned,
    "bitstamp_latest": fetch_bitstamp_latest,
    "bitstamp_minutes_pinned": fetch_bitstamp_minutes_pinned,
    "bitstamp_minutes_latest": fetch_bitstamp_minutes_latest,
}
