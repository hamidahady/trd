"""binance.us spot client.

binance.us is the US-regulated affiliate of Binance — separate exchange,
separate API key system. binance.com is blocked from US IPs, so this is
the practical Binance source from this project's location.

Public endpoints work without authentication. We still send the API key
in X-MBX-APIKEY when available, because binance.us gives higher rate
limits to authenticated requests (1200 req/min instead of 600). The
secret is unused here but kept in api_info.csv for future signed
endpoints (account, orders, trade history).

Get a binance.us API key:
  https://www.binance.us → log in → API Management → Create New Key
Store as:
  BINANCE_API_KEY,<key>
  BINANCE_API_SECRET,<secret>
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

import requests

from project_logger import get_logger
from secrets_loader import get as get_secret

log = get_logger(__name__)

BASE = "https://api.binance.us"
UA = "ai_trade-trd/0.1 (binance.us consumer)"

# Valid kline intervals on binance.us.
INTERVAL_CHOICES = [
    ("1m", "1m"), ("5m", "5m"), ("15m", "15m"), ("30m", "30m"),
    ("1h", "1h"), ("4h", "4h"), ("1d", "1d"), ("1w", "1w"), ("1mo", "1M"),
]


def _headers() -> dict[str, str]:
    h = {"User-Agent": UA}
    key = get_secret("BINANCE_API_KEY")
    if key:
        h["X-MBX-APIKEY"] = key
    return h


def klines(
    symbol: str = "BTCUSDT",
    interval: str = "1d",
    limit: int = 500,
    start_time: Optional[datetime.datetime] = None,
    end_time: Optional[datetime.datetime] = None,
) -> list[tuple[datetime.datetime, float, float, float, float, float]]:
    """Return [(open_time, open, high, low, close, volume), ...] sorted
    ascending. Max 1000 candles per call."""
    params: dict[str, Any] = {
        "symbol": symbol.upper(), "interval": interval, "limit": min(1000, limit),
    }
    if start_time is not None:
        params["startTime"] = int(start_time.timestamp() * 1000)
    if end_time is not None:
        params["endTime"] = int(end_time.timestamp() * 1000)
    log.info("binance.us klines symbol=%s interval=%s limit=%d",
             params["symbol"], interval, params["limit"])
    r = requests.get(f"{BASE}/api/v3/klines", params=params,
                     headers=_headers(), timeout=20)
    r.raise_for_status()
    out: list[tuple] = []
    for row in r.json():
        try:
            t = datetime.datetime.fromtimestamp(row[0] / 1000)
            out.append((t, float(row[1]), float(row[2]),
                        float(row[3]), float(row[4]), float(row[5])))
        except (IndexError, ValueError, TypeError):
            continue
    log.info("binance.us klines returned %d candles", len(out))
    return out


def ticker_24h(symbol: str = "BTCUSDT") -> dict[str, Any]:
    """24h rolling-window stats for one symbol."""
    log.info("binance.us ticker_24h symbol=%s", symbol)
    r = requests.get(f"{BASE}/api/v3/ticker/24hr",
                     params={"symbol": symbol.upper()},
                     headers=_headers(), timeout=15)
    r.raise_for_status()
    return r.json()


def exchange_info() -> dict[str, Any]:
    """Full symbol catalogue. Filter `data['symbols']` for the
    pairs your dashboard wants to support."""
    log.info("binance.us exchangeInfo")
    r = requests.get(f"{BASE}/api/v3/exchangeInfo",
                     headers=_headers(), timeout=20)
    r.raise_for_status()
    return r.json()


def list_usdt_symbols(limit: int = 200) -> list[str]:
    """Convenience: every TRADING symbol that quotes in USDT, sorted."""
    info = exchange_info()
    out = []
    for s in info.get("symbols", []):
        if (s.get("quoteAsset") == "USDT"
                and s.get("status") == "TRADING"):
            out.append(s["symbol"])
    return sorted(out)[:limit]
