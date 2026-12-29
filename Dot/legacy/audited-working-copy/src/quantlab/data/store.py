from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from ..canon import canonical_json, sha256_bytes, utc_now
from ..db import log_event
from ..paths import Paths
from ..audit_safety import sealed, check_snapshot_access
from .cash import growth_from_monthly_bill, haircut
from .market import MarketData
from .minutes import MinuteData
from .providers import PROVIDERS, DataError, Fetched
from .quality import check_bars, check_minutes, check_monthly


def frame_sha256(frame: pd.DataFrame) -> str:
    digest = hashlib.sha256()
    for name in frame.columns:
        digest.update(name.encode("utf-8") + b"\0")
        column = frame[name].to_numpy()
        if np.issubdtype(column.dtype, np.datetime64):
            digest.update(column.astype("datetime64[D]").astype("<i8").tobytes())
        else:
            digest.update(column.astype("<f8").tobytes())
    return digest.hexdigest()


def _quality(fetched: Fetched) -> dict[str, Any]:
    if fetched.kind == "bars":
        return check_bars(fetched.frame, fetched.calendar)
    if fetched.kind in ("monthly_returns", "monthly_panel"):
        return check_monthly(fetched.frame)
    if fetched.kind == "minutes":
        return check_minutes(fetched.frame)
    return {"passed": len(fetched.frame) > 1, "problems": [], "warnings": []}


def save(con: sqlite3.Connection, paths: Paths, provider: str, symbol: str, item: Fetched) -> str:
    quality = _quality(item)
    if not quality["passed"]:
        raise DataError(f"{provider}:{symbol} failed its checks: {'; '.join(quality['problems'])}")
    digest = frame_sha256(item.frame)
    known = con.execute("SELECT 1 FROM datasets WHERE sha256 = ?", (digest,)).fetchone()
    target = paths.snapshots / f"{digest}.parquet"
    if not target.exists():
        paths.snapshots.mkdir(parents=True, exist_ok=True)
        if item.kind == "minutes":
            item.frame.to_parquet(target, index=False, compression="zstd")
        else:
            item.frame.to_parquet(target, index=False)
    raw_digest = sha256_bytes(item.raw)
    raw_target = paths.raw / f"{raw_digest}.gz"
    if not raw_target.exists():
        paths.raw.mkdir(parents=True, exist_ok=True)
        raw_target.write_bytes(gzip.compress(item.raw, mtime=0))
    if known is None:
        if item.kind == "minutes":
            dates = item.frame["minute"].to_numpy().astype("datetime64[m]").astype("datetime64[D]")
        else:
            dates = item.frame["date"].to_numpy().astype("datetime64[D]")
        con.execute(
            "INSERT INTO datasets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                digest,
                provider,
                symbol,
                item.kind,
                str(dates[0]),
                str(dates[-1]),
                len(dates),
                item.source_url,
                raw_digest,
                canonical_json(quality),
                canonical_json({**item.meta, "calendar": item.calendar}),
                utc_now(),
            ),
        )
        log_event(con, "dataset_saved", digest, {"provider": provider, "symbol": symbol})
    con.execute(
        "INSERT INTO downloads (dataset_sha256, provider, symbol, source_url, raw_sha256, meta_json, "
        "fetched_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            digest,
            provider,
            symbol,
            item.source_url,
            raw_digest,
            canonical_json({**item.meta, "calendar": item.calendar}),
            utc_now(),
        ),
    )
    con.commit()
    return digest


def fetch(
    con: sqlite3.Connection, paths: Paths, provider: str, symbol: str, refresh: bool = False
) -> str:
    if sealed(paths):
        raise DataError("Sealed audit: external data fetch is disabled; use an existing registered development experiment.")
    if provider not in PROVIDERS:
        raise DataError(f"Unknown data provider {provider}. Choose from {sorted(PROVIDERS)}.")
    if not refresh:
        row = con.execute(
            "SELECT dataset_sha256 AS sha256 FROM downloads WHERE provider = ? AND symbol = ? "
            "ORDER BY id DESC LIMIT 1",
            (provider, symbol),
        ).fetchone()
        if row and (paths.snapshots / f"{row['sha256']}.parquet").exists():
            return row["sha256"]
    return save(con, paths, provider, symbol, PROVIDERS[provider](symbol))


def load(paths: Paths, digest: str) -> pd.DataFrame:
    check_snapshot_access(paths, digest, "asset")
    target = paths.snapshots / f"{digest}.parquet"
    if not target.exists():
        raise DataError(f"Snapshot {digest[:12]} is not on this computer.")
    frame = pd.read_parquet(target)
    if frame_sha256(frame) != digest:
        raise DataError(f"Snapshot {digest[:12]} has been altered since it was saved.")
    return frame


def load_minutes(paths: Paths, digest: str) -> MinuteData:
    return MinuteData.from_frame(load(paths, digest))


def restore(con: sqlite3.Connection, paths: Paths, digest: str) -> None:
    if (paths.snapshots / f"{digest}.parquet").exists():
        return
    if sealed(paths):
        raise DataError(f"Sealed audit: snapshot {digest[:12]} is missing; automatic download is disabled.")
    sources = con.execute(
        "SELECT DISTINCT provider, symbol FROM downloads WHERE dataset_sha256 = ? ORDER BY id", (digest,)
    ).fetchall()
    if not sources:
        raise DataError(f"Snapshot {digest[:12]} is unknown to this database.")
    for row in sources:
        item = PROVIDERS[row["provider"]](row["symbol"])
        if frame_sha256(item.frame) == digest:
            save(con, paths, row["provider"], row["symbol"], item)
            return
    raise DataError(
        f"{sources[0]['provider']}:{sources[0]['symbol']} now returns different numbers than "
        f"{digest[:12]}, so the old run cannot be repeated from it."
    )


def dataset_row(
    con: sqlite3.Connection, digest: str, provider: str | None = None, symbol: str | None = None
) -> dict[str, Any]:
    row = con.execute("SELECT * FROM datasets WHERE sha256 = ?", (digest,)).fetchone()
    if row is None:
        raise DataError(f"Snapshot {digest[:12]} is unknown to this database.")
    record = dict(row)
    download = con.execute(
        "SELECT * FROM downloads WHERE dataset_sha256 = ? AND provider = ? AND symbol = ? "
        "ORDER BY id LIMIT 1",
        (digest, provider or row["provider"], symbol or row["symbol"]),
    ).fetchone()
    if download:
        record.update({k: download[k] for k in ("provider", "symbol", "source_url", "raw_sha256", "meta_json", "fetched_at")})
    record["meta"] = json.loads(record.pop("meta_json"))
    record["quality"] = json.loads(record.pop("quality_json"))
    return record


def build_market(
    con: sqlite3.Connection,
    paths: Paths,
    asset_sha: str,
    cash_sha: str,
    cash_haircut: float = 0.0,
) -> tuple[MarketData, dict[str, Any]]:
    asset_row = dataset_row(con, asset_sha)
    asset = load(paths, asset_sha)
    dates = asset["date"].to_numpy().astype("datetime64[D]")
    if asset_row["kind"] in ("monthly_returns", "monthly_panel"):
        single = asset_row["kind"] == "monthly_returns"
        names = ["market"] if single else [n for n in asset.columns if n not in ("date", "bill")]
        growth = np.cumprod(1 + asset[names].to_numpy(dtype=float), axis=0)
        index = np.vstack((np.ones(len(names)), growth))
        first = dates[0].astype("datetime64[M]").astype("datetime64[D]") - np.timedelta64(1, "D")
        dates = np.concatenate(([first], dates))
        cash = np.concatenate(([1.0], 1 + asset["bill"].to_numpy()))
        cash = haircut(cash, dates, cash_haircut)
        shape = index.shape
        market = MarketData(
            dates=dates,
            symbols=(asset_row["symbol"],) if single else tuple(names),
            close=index,
            dividend=np.zeros(shape),
            split=np.ones(shape),
            cash_growth=cash,
            calendar="monthly",
        )
        return market, {"months_carried_forward": []}
    if sealed(paths):
        # Verify exact frozen file bytes, then read ONLY the cash columns. The US
        # market-proxy return column extends into quarantine and must not be loaded.
        target = paths.snapshots / f"{cash_sha}.parquet"
        check_snapshot_access(paths, cash_sha, "cash")
        bills = pd.read_parquet(target, columns=["date", "bill"])
        bills = bills[bills["date"].to_numpy().astype("datetime64[M]") <= dates[-1].astype("datetime64[M]")]
    else:
        bills = load(paths, cash_sha)
    bill_months = bills["date"].to_numpy().astype("datetime64[M]")
    growth, note = growth_from_monthly_bill(dates, bill_months, bills["bill"].to_numpy())
    market = MarketData(
        dates=dates,
        symbols=(asset_row["symbol"],),
        open=asset["open"].to_numpy()[:, None],
        close=asset["close"].to_numpy()[:, None],
        volume=asset["volume"].to_numpy()[:, None],
        high=asset["high"].to_numpy()[:, None],
        low=asset["low"].to_numpy()[:, None],
        dividend=asset["dividend"].to_numpy()[:, None],
        split=asset["split"].to_numpy()[:, None],
        cash_growth=haircut(growth, dates, cash_haircut),
        calendar=asset_row["meta"]["calendar"],
    )
    return market, note
