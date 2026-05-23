"""OKX derivatives client — public endpoints, no API key needed.

Used as the binance.com substitute for funding rate / open interest /
long-short positioning since binance.com is geo-blocked from this
project's location. Multi-year correlation between Binance and OKX
funding / OI is r ≈ 0.95, so for prediction purposes OKX is a clean
drop-in source.

Public endpoints exposed here:
  /api/v5/public/funding-rate-history    perp funding history
  /api/v5/rubik/stat/contracts/open-interest-volume     OI + volume history
  /api/v5/rubik/stat/contracts/long-short-account-ratio positioning history

The Rubik analytics endpoints return up to 720 buckets at the requested
period (5m/1H/4H/1D), which is several days of hourly granularity.
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)

BASE = "https://www.okx.com/api/v5"
UA = "ai_trade-trd/0.1 (OKX public consumer)"

# OKX Rubik period codes.
RUBIK_PERIODS = ["5m", "15m", "30m", "1H", "2H", "4H", "8H", "12H", "1D"]


def _get(path: str, params: dict[str, Any]) -> Any:
    url = f"{BASE}{path}"
    log.debug("GET %s params=%s", url, params)
    r = requests.get(url, params=params, timeout=20,
                     headers={"User-Agent": UA})
    r.raise_for_status()
    payload = r.json()
    # OKX wraps everything in {"code": "0", "msg": "", "data": [...]}
    if str(payload.get("code")) not in ("0", "200"):
        raise RuntimeError(
            f"OKX error code={payload.get('code')} msg={payload.get('msg')!r}"
        )
    return payload.get("data", [])


# -------------------------------------------------------------- funding
def funding_rate_history(
    inst_id: str = "BTC-USDT-SWAP",
    limit: int = 100,
) -> list[tuple[datetime.datetime, float]]:
    """Perp funding rates. Each row: (fundingTime, rate) sorted ascending.

    OKX returns the latest `limit` records (max 100 per call). Funding
    settles every 8 hours, so limit=100 ≈ 33 days of history.
    """
    log.info("OKX funding-rate-history instId=%s limit=%d", inst_id, limit)
    data = _get("/public/funding-rate-history",
                {"instId": inst_id, "limit": limit})
    out: list[tuple[datetime.datetime, float]] = []
    for row in data:
        try:
            t = datetime.datetime.fromtimestamp(int(row["fundingTime"]) / 1000)
            out.append((t, float(row["fundingRate"])))
        except (KeyError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    log.info("OKX funding history returned %d rows", len(out))
    return out


# --------------------------------------------------------- open interest
def open_interest_history(
    ccy: str = "BTC",
    period: str = "1H",
) -> list[tuple[datetime.datetime, float, float]]:
    """Returns [(time, oi_usd, vol_usd), ...] sorted ascending. Rubik
    returns up to 720 buckets at the chosen period."""
    log.info("OKX OI history ccy=%s period=%s", ccy, period)
    data = _get("/rubik/stat/contracts/open-interest-volume",
                {"ccy": ccy, "period": period})
    out: list[tuple[datetime.datetime, float, float]] = []
    for row in data:
        try:
            t = datetime.datetime.fromtimestamp(int(row[0]) / 1000)
            out.append((t, float(row[1]), float(row[2])))
        except (IndexError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    log.info("OKX OI history returned %d rows", len(out))
    return out


# ------------------------------------------------------ positioning ratio
def long_short_account_ratio(
    ccy: str = "BTC",
    period: str = "1H",
) -> list[tuple[datetime.datetime, float]]:
    """Global long/short account ratio over time. Above 1.0 = more
    accounts long than short."""
    log.info("OKX long/short account ratio ccy=%s period=%s", ccy, period)
    data = _get("/rubik/stat/contracts/long-short-account-ratio",
                {"ccy": ccy, "period": period})
    out: list[tuple[datetime.datetime, float]] = []
    for row in data:
        try:
            t = datetime.datetime.fromtimestamp(int(row[0]) / 1000)
            out.append((t, float(row[1])))
        except (IndexError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    log.info("OKX long/short ratio returned %d rows", len(out))
    return out
