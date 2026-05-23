"""FRED — Federal Reserve Economic Data (St. Louis Fed).

Requires FRED_API_KEY in api_info.csv. Get a free key in ~30 seconds at:
  https://fredaccount.stlouisfed.org/apikey

Common series for crypto macro context:
  CPIAUCSL    Consumer Price Index, All Urban Consumers (monthly, 1947+)
  DFF         Federal Funds Effective Rate (daily, 1954+)
  M2SL        M2 Money Supply (monthly, 1959+)
  DGS10       10-Year Treasury Constant Maturity Rate (daily, 1962+)
  T10Y2Y      10Y-2Y yield spread (daily, 1976+) — recession signal
  UNRATE      Unemployment rate (monthly, 1948+)
  DTWEXBGS    Broad Trade-Weighted Dollar (daily, 2006+)

Free tier limit is 120 requests/minute — comfortable for a desktop app.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

import requests

from project_logger import get_logger
from secrets_loader import get as get_secret

log = get_logger(__name__)

BASE = "https://api.stlouisfed.org/fred"
UA = "ai_trade-trd/0.1 (FRED consumer)"

# The four-series "macro pack" exposed to the dashboard. Per-series:
#   id           — FRED series ID
#   label        — human title for the card
#   unit         — y-axis label
#   granularity  — calendar cadence Kraken-style ("daily" / "monthly")
#   purpose      — one-line description used in the caption
SERIES: list[dict[str, str]] = [
    {"id": "CPIAUCSL", "label": "US CPI (headline inflation)",
     "unit": "Index 1982-84=100", "granularity": "monthly",
     "purpose": "inflation regime — CPI prints move BTC ±5% intraday"},
    {"id": "DFF",      "label": "Federal Funds Effective Rate",
     "unit": "%", "granularity": "daily",
     "purpose": "Fed policy rate — cut/hike regimes drive risk-asset cycles"},
    {"id": "M2SL",     "label": "M2 Money Supply",
     "unit": "Billions USD", "granularity": "monthly",
     "purpose": "broad money — expansions correlate with crypto bull runs"},
    {"id": "DGS10",    "label": "10-Year Treasury Yield",
     "unit": "%", "granularity": "daily",
     "purpose": "long-end risk-free rate — higher = headwind for risk assets"},
]


def _require_key() -> str:
    key = get_secret("FRED_API_KEY")
    if not key:
        raise RuntimeError(
            "FRED_API_KEY not found in api_info.csv. Add a row:\n"
            "  FRED_API_KEY,<your-key>\n"
            "Get a free key at https://fredaccount.stlouisfed.org/apikey"
        )
    return key


def observations(
    series_id: str,
    start: Optional[datetime.date] = None,
    end: Optional[datetime.date] = None,
) -> list[tuple[datetime.datetime, float]]:
    """Returns [(date, value)] for a FRED series, sorted ascending.
    Missing FRED observations (encoded as ".") are dropped silently."""
    key = _require_key()
    params: dict[str, Any] = {
        "series_id": series_id,
        "api_key": key,
        "file_type": "json",
    }
    if start is not None:
        params["observation_start"] = start.isoformat()
    if end is not None:
        params["observation_end"] = end.isoformat()

    log.info("FRED observations series=%s start=%s end=%s",
             series_id, start, end)
    r = requests.get(f"{BASE}/series/observations", params=params,
                     timeout=30, headers={"User-Agent": UA})
    r.raise_for_status()
    payload = r.json()

    out: list[tuple[datetime.datetime, float]] = []
    for obs in payload.get("observations", []):
        v = obs.get("value")
        if v in (None, "", "."):
            continue
        try:
            dt = datetime.datetime.strptime(obs["date"], "%Y-%m-%d")
            out.append((dt, float(v)))
        except (KeyError, ValueError):
            continue
    log.info("FRED %s returned %d observations", series_id, len(out))
    return out


def info(series_id: str) -> dict[str, Any]:
    """Series metadata: title, units, frequency, observation_start/end, ..."""
    key = _require_key()
    r = requests.get(
        f"{BASE}/series",
        params={"series_id": series_id, "api_key": key, "file_type": "json"},
        timeout=20, headers={"User-Agent": UA},
    )
    r.raise_for_status()
    series_list = r.json().get("seriess", [])
    return series_list[0] if series_list else {}
