"""Bitcoin on-chain metrics:
  * blockchain.info /charts — historical daily series (back to 2009)
  * mempool.space — current mempool / fee snapshot

Both are free and unauthenticated.
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)
BCI_BASE = "https://api.blockchain.info"
MEMPOOL_BASE = "https://mempool.space/api"

# Charts we'll expose with friendly labels and units.
ON_CHAIN_CHARTS: list[dict[str, str]] = [
    {"key": "hash-rate", "label": "BTC Hash Rate", "unit": "TH/s"},
    {"key": "difficulty", "label": "BTC Difficulty", "unit": ""},
    {"key": "n-unique-addresses", "label": "BTC Active Addresses",
     "unit": "addresses"},
    {"key": "estimated-transaction-volume-usd",
     "label": "BTC Tx Volume", "unit": "USD"},
    {"key": "transaction-fees-usd",
     "label": "BTC Total Fees", "unit": "USD"},
    {"key": "mempool-size",
     "label": "BTC Mempool Size", "unit": "bytes"},
]


def chart(name: str, timespan: str = "1year") -> list[tuple[datetime.datetime, float]]:
    """Fetch a blockchain.info chart series. `timespan` is e.g. "30days",
    "180days", "1year", "5years", "all"."""
    log.info("blockchain.info chart=%s timespan=%s", name, timespan)
    r = requests.get(
        f"{BCI_BASE}/charts/{name}",
        params={"timespan": timespan, "format": "json", "cors": "true"},
        timeout=20,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    payload = r.json()
    series = [
        (datetime.datetime.fromtimestamp(int(p["x"])), float(p["y"]))
        for p in payload.get("values", [])
    ]
    log.info("blockchain.info %s returned %d points", name, len(series))
    return series


def mempool_fees() -> dict[str, Any]:
    """Current recommended fees in sat/vB. Returns the raw dict plus a
    `fetched_at` timestamp for the info pane."""
    r = requests.get(
        f"{MEMPOOL_BASE}/v1/fees/recommended",
        timeout=10,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    payload = r.json()
    payload["fetched_at"] = datetime.datetime.now()
    return payload
