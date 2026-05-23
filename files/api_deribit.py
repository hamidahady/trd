"""Deribit options client — public endpoints, no API key needed.

Deribit dominates crypto options market share (~85% of BTC/ETH options).
For price prediction, the relevant Deribit signals are:

  * DVOL  — Deribit's forward-looking implied-volatility index, the
            "Bitcoin/Ethereum VIX". Spikes precede big moves.
  * Put / Call open-interest ratio — > 1 means more downside hedging
            than upside speculation = bearish positioning.

Both are derived from completely free public endpoints.
"""

from __future__ import annotations

import datetime
from collections import defaultdict
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)

BASE = "https://www.deribit.com/api/v2"
UA = "ai_trade-trd/0.1 (Deribit public consumer)"


def _get(path: str, params: dict[str, Any]) -> Any:
    url = f"{BASE}{path}"
    log.debug("GET %s params=%s", url, params)
    r = requests.get(url, params=params, timeout=20,
                     headers={"User-Agent": UA})
    r.raise_for_status()
    payload = r.json()
    if "error" in payload:
        raise RuntimeError(f"Deribit error: {payload['error']}")
    return payload.get("result")


# ----------------------------------------------------------------- DVOL
def dvol_history(
    currency: str = "BTC",
    days: int = 30,
    resolution_seconds: int = 3600,
) -> list[tuple[datetime.datetime, float]]:
    """Deribit Volatility Index (DVOL) — forward-looking implied vol.
    Returns [(time, close_iv)] sorted ascending. Resolution is in seconds
    (3600 = 1h; 86400 = 1d)."""
    now_ms = int(datetime.datetime.now().timestamp() * 1000)
    start_ms = now_ms - days * 86400 * 1000
    log.info("Deribit DVOL currency=%s days=%d resolution=%ds",
             currency, days, resolution_seconds)
    result = _get(
        "/public/get_volatility_index_data",
        {
            "currency": currency,
            "start_timestamp": start_ms,
            "end_timestamp": now_ms,
            "resolution": str(resolution_seconds),
        },
    ) or {}
    rows = result.get("data", [])
    out: list[tuple[datetime.datetime, float]] = []
    for r in rows:
        try:
            # Each row: [ts_ms, open, high, low, close]
            t = datetime.datetime.fromtimestamp(r[0] / 1000)
            out.append((t, float(r[4])))
        except (IndexError, ValueError, TypeError):
            continue
    log.info("Deribit DVOL returned %d points", len(out))
    return out


# --------------------------------------------------- put/call OI ratio
def put_call_oi_ratio(currency: str = "BTC") -> dict[str, Any]:
    """Current put/call open-interest ratio across ALL active options.

    Returns:
        {
          'put_oi': float,           # summed open interest on puts
          'call_oi': float,          # summed open interest on calls
          'put_call_ratio': float,   # put_oi / call_oi
          'expiries_grouped': {expiry: {'put_oi', 'call_oi', 'ratio'}},
          'underlying_price': float, # approx Deribit index price
          'fetched_at': datetime,
        }

    A ratio > 1 indicates more downside hedging (bearish positioning);
    > 0.8 is moderately bearish historically.
    """
    log.info("Deribit put/call OI ratio currency=%s", currency)
    options = _get("/public/get_book_summary_by_currency",
                   {"currency": currency, "kind": "option"}) or []

    put_oi_total = 0.0
    call_oi_total = 0.0
    by_expiry: dict[str, dict[str, float]] = defaultdict(
        lambda: {"put_oi": 0.0, "call_oi": 0.0})
    underlying = 0.0
    for opt in options:
        name = opt.get("instrument_name", "")
        # Names look like: BTC-12JUN26-86000-C   /  BTC-12JUN26-86000-P
        parts = name.split("-")
        if len(parts) != 4:
            continue
        _, expiry, _strike, side = parts
        oi = float(opt.get("open_interest") or 0)
        underlying = float(opt.get("underlying_price") or underlying)
        if side.upper() == "P":
            put_oi_total += oi
            by_expiry[expiry]["put_oi"] += oi
        elif side.upper() == "C":
            call_oi_total += oi
            by_expiry[expiry]["call_oi"] += oi

    ratio = (put_oi_total / call_oi_total) if call_oi_total > 0 else 0.0
    expiries_grouped = {}
    for exp, e in by_expiry.items():
        r = (e["put_oi"] / e["call_oi"]) if e["call_oi"] > 0 else 0.0
        expiries_grouped[exp] = {
            "put_oi": e["put_oi"], "call_oi": e["call_oi"], "ratio": r,
        }

    log.info("Deribit %s put OI=%.0f call OI=%.0f ratio=%.3f (%d expiries)",
             currency, put_oi_total, call_oi_total, ratio, len(expiries_grouped))
    return {
        "put_oi": put_oi_total,
        "call_oi": call_oi_total,
        "put_call_ratio": ratio,
        "expiries_grouped": expiries_grouped,
        "underlying_price": underlying,
        "fetched_at": datetime.datetime.now(),
    }
