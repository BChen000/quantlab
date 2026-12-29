from datetime import date

import numpy as np
import pytest

from conftest import random_market
from quantlab.data.calendar import is_nyse_session, nyse_sessions, sessions_after_month_end
from quantlab.data.cash import growth_from_monthly_bill, haircut
from quantlab.data.market import MarketData


@pytest.mark.parametrize(
    "year, sessions",
    [(1999, 252), (2001, 248), (2008, 253), (2012, 250), (2018, 251), (2020, 253), (2022, 251), (2025, 250)],
)
def test_nyse_session_counts(year, sessions):
    assert len(nyse_sessions(date(year, 1, 1), date(year, 12, 31))) == sessions


def test_known_closures():
    for closed in ("2021-12-24", "2022-06-20", "2018-12-05", "2024-03-29", "2023-01-02"):
        assert not is_nyse_session(date.fromisoformat(closed))
    for opened in ("2021-12-31", "2021-06-18", "2010-12-31"):
        assert is_nyse_session(date.fromisoformat(opened))


def test_month_end_flag_uses_the_calendar_not_the_next_row():
    dates = nyse_sessions(date(2020, 1, 2), date(2020, 3, 31))
    flags = sessions_after_month_end(dates, "NYSE")
    ends = [str(d) for d in dates[flags == 0]]
    assert ends == ["2020-01-31", "2020-02-28", "2020-03-31"]
    cut = np.searchsorted(dates, np.datetime64("2020-02-14")) + 1
    assert (sessions_after_month_end(dates[:cut], "NYSE") == flags[:cut]).all()


def test_month_end_flag_on_round_the_clock_market():
    dates = np.arange("2024-02-01", "2024-03-03", dtype="datetime64[D]")
    flags = sessions_after_month_end(dates, "24x7")
    assert [str(d) for d in dates[flags == 0]] == ["2024-02-29"]


def test_total_return_with_dividend_and_split():
    close = np.array([[100.0], [52.0], [51.0]])
    data = MarketData(
        dates=np.array(["2020-01-02", "2020-01-03", "2020-01-06"], dtype="datetime64[D]"),
        symbols=("X",),
        close=close,
        dividend=np.array([[0.0], [0.0], [2.0]]),
        split=np.array([[1.0], [2.0], [1.0]]),
        cash_growth=np.ones(3),
        calendar="NYSE",
    )
    assert np.allclose(data.total_return_index()[:, 0], [1.0, 1.04, 1.04 * 53 / 52])
    assert np.allclose(data.price_index()[:, 0], [1.0, 1.04, 1.04 * 51 / 52])


def test_index_is_unchanged_by_future_dividends(market):
    cut = market.rows // 2
    assert np.array_equal(market.head(cut).total_return_index(), market.total_return_index()[:cut])


def test_bill_return_compounds_to_the_published_month():
    dates = nyse_sessions(date(2019, 12, 31), date(2020, 3, 31))
    months = np.array(["2019-12", "2020-01", "2020-02"], dtype="datetime64[M]")
    growth, note = growth_from_monthly_bill(dates, months, np.array([0.01, 0.02, 0.03]))
    index = np.cumprod(growth)
    at = {str(d): v for d, v in zip(dates, index)}
    assert at["2020-01-31"] == pytest.approx(1.02, rel=1e-12)
    assert note["months_carried_forward"] == ["2020-03"]
    assert at["2020-03-31"] / at["2020-02-28"] == pytest.approx(1.03 ** (1 / 29) * 1.03, rel=1e-12)


def test_haircut_is_an_annual_rate():
    dates = np.array(["2020-01-01", "2020-12-31"], dtype="datetime64[D]")
    assert haircut(np.array([1.0, 1.05]), dates, 0.01)[1] == pytest.approx(1.05 * np.exp(-0.01))


def test_bad_market_data_is_refused():
    good = random_market(1)
    with pytest.raises(ValueError):
        MarketData(
            dates=good.dates[::-1], symbols=good.symbols, close=good.close, dividend=good.dividend,
            split=good.split, cash_growth=good.cash_growth, calendar="NYSE",
        )
