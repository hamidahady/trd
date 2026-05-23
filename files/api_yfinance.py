"""Macro market data via yfinance.

Covers the cross-asset signals most predictive of crypto prices:
DXY (dollar), S&P 500, NASDAQ, VIX, gold, 10y yield, crude.
"""

from __future__ import annotations

import datetime
from typing import Any

import yfinance as yf

from project_logger import get_logger

log = get_logger(__name__)

# (label, yfinance symbol, what it measures)
MACRO_SYMBOLS: list[tuple[str, str, str]] = [
    ("DXY",        "DX-Y.NYB", "US Dollar Index"),
    ("S&P 500",    "^GSPC",    "S&P 500 index"),
    ("NASDAQ",     "^IXIC",    "NASDAQ composite"),
    ("VIX",        "^VIX",     "S&P 500 volatility index"),
    ("Gold",       "GC=F",     "Gold futures"),
    ("10Y Yield",  "^TNX",     "US 10-year Treasury yield"),
    ("Crude Oil",  "CL=F",     "WTI crude oil futures"),
]


def history(
    symbol: str,
    period: str = "6mo",
    interval: str = "1d",
) -> list[tuple[datetime.datetime, float]]:
    """Return [(time, close), ...] sorted ascending.

    `period` is yfinance's keyword ("1d","5d","1mo","3mo","6mo","1y","2y",
    "5y","10y","ytd","max"). `interval`: "1m","5m","15m","30m","60m","1d","1wk","1mo".
    """
    log.info("yfinance %s period=%s interval=%s", symbol, period, interval)
    df = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=False)
    if df is None or df.empty:
        log.warning("yfinance returned empty for %s", symbol)
        return []
    out: list[tuple[datetime.datetime, float]] = []
    for idx, close in df["Close"].items():
        # idx may be tz-aware; strip to naive local for plotting consistency.
        try:
            ts = idx.to_pydatetime().replace(tzinfo=None)
        except AttributeError:
            ts = datetime.datetime.utcfromtimestamp(int(idx.timestamp()))
        if close is not None:
            out.append((ts, float(close)))
    log.info("yfinance %s returned %d closes", symbol, len(out))
    return out
