from __future__ import annotations

import io

import numpy as np
import pandas as pd

from quantlab.canon import pretty_json
from quantlab.data.providers import _get
from quantlab.data.quality import compare_total_returns
from quantlab.data.store import build_market, dataset_row, fetch
from quantlab.db import connect
from quantlab.paths import Paths, find_root

INDEX_URL = (
    "https://raw.githubusercontent.com/SteelCerberus/us-market-data/"
    "f018e734c2c0b81981e100cb180802a5ef83a0c5/data/us_market_data.csv"
)


def main() -> None:
    paths = Paths(find_root()).ensure()
    con = connect(paths.db)
    spy = fetch(con, paths, "lean", "SPY")
    french = fetch(con, paths, "french_pinned", "US")
    daily, _ = build_market(con, paths, spy, french)
    monthly, _ = build_market(con, paths, french, french)
    other = pd.read_csv(io.BytesIO(_get(INDEX_URL)))
    other_dates = other["Date"].to_numpy().astype("datetime64[D]")
    ends = np.flatnonzero(daily.is_month_end)
    report = {
        "spy_quality": dataset_row(con, spy)["quality"],
        "spy_vs_independent_sp500_total_return_daily": compare_total_returns(
            daily.dates, daily.total_return_index()[:, 0], other_dates, other["Adjusted Close"].to_numpy()
        ),
        "spy_vs_us_total_market_monthly": compare_total_returns(
            daily.dates[ends].astype("datetime64[M]"),
            daily.total_return_index()[ends, 0],
            monthly.dates.astype("datetime64[M]"),
            monthly.total_return_index()[:, 0],
        ),
        "dividends_by_year": {
            str(y): float(daily.dividend[daily.dates.astype("datetime64[Y]") == y].sum())
            for y in np.unique(daily.dates.astype("datetime64[Y]"))
        },
    }
    years = {}
    index = daily.total_return_index()[:, 0]
    for y in range(1999, 2021):
        a = np.searchsorted(daily.dates, np.datetime64(f"{y}-01-01")) - 1
        b = np.searchsorted(daily.dates, np.datetime64(f"{y + 1}-01-01")) - 1
        years[str(y)] = float(index[b] / index[a] - 1)
    report["spy_total_return_by_year"] = years
    print(pretty_json(report))
    con.close()


if __name__ == "__main__":
    main()
