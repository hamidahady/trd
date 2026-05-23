"""Crypto Fear & Greed Index — https://alternative.me/crypto/fear-and-greed-index/

Free, no API key. Daily reading from 2018-02-01 onwards.
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)
ENDPOINT = "https://api.alternative.me/fng/"


def fetch_fng_history(limit: int = 365) -> list[dict[str, Any]]:
    """Return list of {date, value, classification} sorted oldest-first.

    `limit=0` returns the whole history (back to 2018-02-01).
    """
    log.info("alt.me FnG fetch limit=%d", limit)
    r = requests.get(
        ENDPOINT,
        params={"limit": limit, "format": "json"},
        timeout=15,
        headers={"User-Agent": "ai_trade-trd/0.1"},
    )
    r.raise_for_status()
    payload = r.json()
    rows = []
    for entry in payload.get("data", []):
        rows.append({
            "date": datetime.datetime.fromtimestamp(int(entry["timestamp"])),
            "value": int(entry["value"]),
            "classification": entry["value_classification"],
        })
    rows.sort(key=lambda r: r["date"])
    log.info("alt.me FnG returned %d points", len(rows))
    return rows
