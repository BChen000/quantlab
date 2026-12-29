from __future__ import annotations

from typing import Any

LIVE_PROVIDERS = ("yahoo", "french_latest", "bitstamp_latest", "bitstamp_minutes_latest")
LIVE_TWIN = {"lean": "yahoo", "french_pinned": "french_latest", "bitstamp_pinned": "bitstamp_latest"}
US_EQUITIES = frozenset(
    "SPY IVV VOO SPLG VTI ITOT SCHB RSP QQQ QQQM DIA IWM MDY SSO UPRO TQQQ "
    "^GSPC ^SP500TR ^DJI ^IXIC ^NDX ^RUT US".split()
)
NOT_A_FUND = {
    "INDEX": "an index cannot be bought",
    "FUTURE": "a continuous futures price cannot be bought",
    "MUTUALFUND": "a mutual fund trades at a price set after the order",
    "CURRENCY": "currency quotes are not executable prices",
}


def market_of(symbol: str) -> str:
    name = symbol.upper()
    return "us_equities" if name in US_EQUITIES else f"symbol:{name}"


def classify(spec: dict[str, Any], meta: dict[str, Any] | None = None) -> tuple[str, str]:
    asset = spec["data"]["asset"]
    symbol = asset["symbol"].upper()
    if asset["provider"].startswith("industries"):
        return "reference", "the series are returns of research portfolios that nobody could buy at these prices"
    if asset["provider"].startswith("french"):
        return "reference", "the series is a whole-market index with no fund behind it"
    if symbol.startswith("^"):
        return "reference", NOT_A_FUND["INDEX"]
    if symbol.endswith("=F"):
        return "reference", NOT_A_FUND["FUTURE"]
    kind = (meta or {}).get("instrument")
    if kind in NOT_A_FUND:
        return "reference", NOT_A_FUND[kind]
    if spec["execution"]["fill"] == "same_close":
        return "reference", "it trades at the same price that gives the signal"
    return "executable", "a listed instrument, traded after the signal is known"
