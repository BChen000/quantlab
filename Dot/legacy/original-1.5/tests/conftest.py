from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from quantlab.data import providers
from quantlab.data.calendar import nyse_sessions
from quantlab.data.market import MarketData
from quantlab.data.providers import Fetched
from quantlab.db import connect
from quantlab.intake import submit
from quantlab.paths import Paths
from quantlab.planning import draft_plan, freeze_plan_file
from quantlab.stats.timing import MonthlySchedule


def random_market(seed: int, assets: int = 1, first=date(2000, 1, 3), last=date(2009, 12, 31)) -> MarketData:
    rng = np.random.default_rng(seed)
    dates = nyse_sessions(first, last)
    rows = len(dates)
    overnight = np.exp(rng.normal(0.0001, 0.006, (rows, assets)))
    session = np.exp(rng.normal(0.0002, 0.009, (rows, assets)))
    dividend = np.zeros((rows, assets))
    dividend[45::63] = 0.35
    split = np.ones((rows, assets))
    split[rows // 3, 0] = 2.0
    split[rows // 2, -1] = 0.25
    opens = np.empty((rows, assets))
    closes = np.empty((rows, assets))
    price = np.full(assets, 80.0)
    for row in range(rows):
        opens[row] = price * overnight[row] / split[row]
        closes[row] = opens[row] * session[row]
        price = closes[row]
    return MarketData(
        dates=dates,
        symbols=tuple(f"A{k}" for k in range(assets)),
        open=opens,
        close=closes,
        volume=np.full((rows, assets), 5e6),
        dividend=dividend,
        split=split,
        cash_growth=np.concatenate(([1.0], np.exp(rng.uniform(0, 0.0002, rows - 1)))),
        calendar="NYSE",
    )


@pytest.fixture
def market():
    return random_market(7)


def flat_schedule(asset: np.ndarray, cash: np.ndarray, lookback: int, rate: float = 0.0) -> MonthlySchedule:
    ones = np.ones(len(asset))
    return MonthlySchedule(
        before=ones,
        after=1 + asset,
        cash_before=ones,
        cash_after=1 + cash,
        signal_ratio=ones,
        lookback=lookback,
        first_scored=lookback - 1,
        rate=rate,
        trades_at_close=False,
    )


def freeze_current_ideas(con, name: str = "Plan") -> str:
    return freeze_plan_file(con, draft_plan(con, name))["id"]


def bars_frame(dates: np.ndarray, log_moves: np.ndarray) -> pd.DataFrame:
    close = 100 * np.exp(np.cumsum(log_moves))
    opens = np.concatenate(([100.0], close[:-1]))
    return pd.DataFrame(
        {
            "date": dates.astype("datetime64[s]"),
            "open": opens,
            "high": np.maximum(opens, close) * 1.001,
            "low": np.minimum(opens, close) * 0.999,
            "close": close,
            "volume": np.full(len(dates), 1e7),
            "dividend": np.zeros(len(dates)),
            "split": np.ones(len(dates)),
        }
    )


def bills_frame(first: str, last: str, rate: float = 0.001) -> pd.DataFrame:
    months = pd.period_range(first, last, freq="M")
    return pd.DataFrame(
        {
            "date": months.to_timestamp(how="end").normalize().to_numpy().astype("datetime64[s]"),
            "market": np.full(len(months), 0.005),
            "bill": np.full(len(months), rate),
        }
    )


@pytest.fixture
def lab(tmp_path, monkeypatch):
    paths = Paths(tmp_path).ensure()
    con = connect(paths.db)
    state = {"moves": None}
    dates = nyse_sessions(date(1995, 1, 3), date(2014, 12, 31))

    def fake_bars(symbol: str) -> Fetched:
        moves = state["moves"]
        if moves is None:
            moves = np.random.default_rng(3).normal(0.0003, 0.01, len(dates))
        frame = bars_frame(dates, moves)
        meta = {"price_basis": "raw"}
        return Fetched(frame, "bars", "NYSE", "https://example.test/bars", b"bars", meta)

    def fake_bills(symbol: str) -> Fetched:
        frame = bills_frame("1994-12", "2014-12")
        return Fetched(frame, "monthly_returns", "monthly", "https://example.test/bills", b"bills", {})

    monkeypatch.setitem(providers.PROVIDERS, "lean", fake_bars)
    monkeypatch.setitem(providers.PROVIDERS, "french_pinned", fake_bills)
    yield {"paths": paths, "con": con, "state": state, "dates": dates}
    con.close()


def idea(external_id: str = "T-1", **changes) -> dict:
    base = {
        "external_id": external_id,
        "title": "Trend rule",
        "claim": f"A moving average rule beats holding the index, version {external_id}.",
        "family": "trend",
        "mechanism": "Slow reaction to news.",
        "asset_class": "etf",
        "universe": {"kind": "single_instrument", "symbols": ["SPY"]},
        "bar_frequency": "monthly",
        "signal": {
            "definition": f"Hold when price is above its average {external_id}.",
            "parameters": [{"name": "months", "value": 12, "stated_by_source": True}],
        },
        "position_rule": "All in or all cash.",
        "benchmark": "Buy and hold",
        "data_needed": ["daily_prices"],
        "first_public_date": "2004-01-01",
        "sources": [
            {"url": "https://example.com/a", "kind": "paper", "title": "A", "published_at": "2004-01-01"}
        ],
    }
    return {**base, **changes}


def batch(*items: dict, author: str = "openai-dot") -> dict:
    return {"schema_version": "1.0", "submitted_by": author, "hypotheses": list(items)}


def spec(**changes) -> dict:
    base = {
        "schema_version": "1.0",
        "name": "Synthetic timing test",
        "hypothesis": "H-0001",
        "stage": "exploratory",
        "strategy": {"key": "ma_timing", "params": {"lookback_months": 12}},
        "data": {
            "market": "synthetic",
            "asset": {"provider": "lean", "symbol": "SYN"},
            "cash": {"provider": "french_pinned", "symbol": "US"},
        },
        "window": {"start": None, "end": None},
        "execution": {"fill": "next_open", "half_spread_bps": 2, "slippage_bps": 3},
        "inference": {
            "primary_metric": "sharpe_difference_vs_buy_and_hold",
            "alpha": 0.05,
            "reps": 300,
            "seed": 11,
            "minimum_block_months": 3,
        },
        "sensitivity": {
            "rule_params": {"lookback_months": [6, 10, 12, 14]},
            "cost_bps": [0, 20],
            "fills": ["next_open", "next_close", "same_close"],
            "cash_haircuts": [0, 0.01],
            "blocks_months": [1, 6],
            "split_dates": ["2004-12-31"],
        },
        "notes": ["Synthetic data."],
    }
    return {**base, **changes}


@pytest.fixture
def seeded_lab(lab):
    submit(lab["con"], batch(idea()))
    freeze_current_ideas(lab["con"])
    return lab
