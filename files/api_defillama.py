"""DefiLlama — total stablecoin supply, free, no key.

Stablecoin supply growth is one of the strongest free leading indicators
for crypto price: new stables entering the system represent dry powder
ready to flow into BTC/ETH/alts.
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)
BASE = "https://stablecoins.llama.fi"


def total_stablecoin_history() -> list[tuple[datetime.datetime, float]]:
    """Returns [(date, total_circulating_usd), ...] sorted ascending,
    daily granularity from 2018 onward."""
    log.info("DefiLlama stablecoincharts/all")
    r = requests.get(
        f"{BASE}/stablecoincharts/all",
        timeout=30,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    raw = r.json()
    series: list[tuple[datetime.datetime, float]] = []
    for row in raw:
        ts = int(row["date"])
        tot = row.get("totalCirculatingUSD", {})
        # The field is a dict keyed by peg type ('peggedUSD', 'peggedEUR'...)
        # we want USD-equivalent regardless of peg.
        if isinstance(tot, dict):
            v = sum(float(x) for x in tot.values() if x is not None)
        else:
            v = float(tot or 0.0)
        if v:
            series.append((datetime.datetime.fromtimestamp(ts), v))
    log.info("DefiLlama stablecoin history: %d points", len(series))
    return series


def top_stablecoins(n: int = 10) -> list[dict[str, Any]]:
    """Top-n stablecoins by current USD circulating supply."""
    r = requests.get(
        f"{BASE}/stablecoins",
        timeout=20,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    raw = r.json()
    rows: list[dict[str, Any]] = []
    for item in raw.get("peggedAssets", []):
        circ = item.get("circulating", {})
        usd = 0.0
        if isinstance(circ, dict):
            usd = sum(float(x) for x in circ.values() if x is not None)
        rows.append({
            "name": item.get("name"),
            "symbol": item.get("symbol"),
            "circulating_usd": usd,
            "price": item.get("price"),
        })
    rows.sort(key=lambda r: r["circulating_usd"], reverse=True)
    return rows[:n]
