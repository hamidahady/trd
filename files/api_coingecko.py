"""CoinGecko free API — https://www.coingecko.com/en/api/documentation

Public endpoints, no key required, ~30 req/min.
We use this for cross-market context Kraken doesn't expose:
  - Total crypto market cap & BTC dominance (current snapshot via /global)
  - Per-coin historical price & market cap via /coins/{id}/market_chart
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)
BASE = "https://api.coingecko.com/api/v3"


def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{BASE}{path}"
    log.debug("GET %s params=%s", url, params)
    r = requests.get(
        url, params=params, timeout=20,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    return r.json()


def global_overview() -> dict[str, Any]:
    """Returns a flattened snapshot:
        total_market_cap_usd, total_volume_usd,
        market_cap_percentage (dict by coin), btc_dominance, eth_dominance,
        active_cryptocurrencies, markets, updated_at."""
    raw = _get("/global")
    d = raw.get("data", {})
    pct = d.get("market_cap_percentage", {}) or {}
    return {
        "total_market_cap_usd": (d.get("total_market_cap") or {}).get("usd"),
        "total_volume_usd": (d.get("total_volume") or {}).get("usd"),
        "market_cap_percentage": pct,
        "btc_dominance": pct.get("btc"),
        "eth_dominance": pct.get("eth"),
        "active_cryptocurrencies": d.get("active_cryptocurrencies"),
        "markets": d.get("markets"),
        "updated_at": datetime.datetime.fromtimestamp(d["updated_at"])
        if d.get("updated_at") else None,
    }


def coin_market_chart(coin_id: str, days: int = 90) -> dict[str, list]:
    """Returns dict with 'prices', 'market_caps', 'total_volumes', each a
    list of [time_ms, value] tuples. `days` ≤ 90 yields hourly, longer is
    daily on the free tier."""
    raw = _get(
        f"/coins/{coin_id}/market_chart",
        {"vs_currency": "usd", "days": days},
    )
    return {
        "prices": [(datetime.datetime.fromtimestamp(t / 1000), v)
                   for t, v in raw.get("prices", [])],
        "market_caps": [(datetime.datetime.fromtimestamp(t / 1000), v)
                        for t, v in raw.get("market_caps", [])],
        "total_volumes": [(datetime.datetime.fromtimestamp(t / 1000), v)
                          for t, v in raw.get("total_volumes", [])],
    }
