"""GDELT Project — global news event stream with sentiment scoring.

Free, no API key, no signup. The /doc API at api.gdeltproject.org accepts
any Boolean query string ("bitcoin", "Coinbase AND SEC", phrases, themes,
country filters, ...) and returns several useful views:

  * TimelineTone     — average article tone per time bucket (sentiment)
  * TimelineVol      — article volume as % of all global articles
  * ArtList          — recent matching articles with title/source/url

GDELT 2.0 history reaches back to 2015-02-01. Granularity is 15 minutes
for the recent window and degrades to hourly/daily as the timespan widens.
"""

from __future__ import annotations

import datetime
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)

BASE = "https://api.gdeltproject.org/api/v2/doc/doc"
UA = "ai_trade-trd/0.1 (GDELT public-API consumer)"

# Valid timespans for the doc API. The free service caps recent-mode
# requests at roughly the most-recent few years for some metrics.
VALID_TIMESPANS = ["1d", "3d", "7d", "1m", "3m", "6m", "1y"]


def _parse_gdelt_date(s: str) -> datetime.datetime:
    # GDELT date strings look like '20260522T143000Z' (UTC).
    return datetime.datetime.strptime(s, "%Y%m%dT%H%M%SZ")


def _get(params: dict[str, Any]) -> dict[str, Any]:
    full = dict(params, format="json")
    log.debug("GET %s params=%s", BASE, full)
    r = requests.get(BASE, params=full, timeout=30,
                     headers={"User-Agent": UA})
    r.raise_for_status()
    text = r.text.strip()
    if not text.startswith("{"):
        # GDELT occasionally returns HTML when rate-limited or when a query
        # is malformed. Surface that as a clean RuntimeError.
        raise RuntimeError(
            f"GDELT returned non-JSON (status {r.status_code}): "
            f"{text[:120]!r}"
        )
    return r.json() or {}


def _timeline(query: str, mode: str, timespan: str) -> list[tuple[datetime.datetime, float]]:
    payload = _get({"query": query, "mode": mode, "timespan": timespan})
    timeline = payload.get("timeline") or []
    if not timeline:
        return []
    data = timeline[0].get("data", [])
    out: list[tuple[datetime.datetime, float]] = []
    for d in data:
        try:
            out.append((_parse_gdelt_date(d["date"]), float(d["value"])))
        except (KeyError, ValueError):
            continue
    return out


def timeline_tone(query: str, timespan: str = "7d") -> list[tuple[datetime.datetime, float]]:
    """Returns [(time, average_tone)] for the query. Tone is roughly the
    sentiment of all matching articles, range ~ -10 (very negative) to
    +10 (very positive); typical day-to-day moves are between -3 and +3.
    """
    log.info("GDELT TimelineTone q=%r timespan=%s", query, timespan)
    return _timeline(query, "TimelineTone", timespan)


def timeline_volume(query: str, timespan: str = "7d") -> list[tuple[datetime.datetime, float]]:
    """Returns [(time, volume_percent)] — fraction of all articles GDELT
    monitored that matched the query in this time bucket. Useful as an
    attention/coverage proxy."""
    log.info("GDELT TimelineVol q=%r timespan=%s", query, timespan)
    return _timeline(query, "TimelineVol", timespan)


def article_list(
    query: str,
    timespan: str = "24h",
    max_records: int = 30,
) -> list[dict[str, Any]]:
    """Recent matching articles. Returns list of dicts with date, source,
    title, url, language."""
    log.info("GDELT ArtList q=%r timespan=%s max=%d", query, timespan, max_records)
    payload = _get({
        "query": query, "mode": "ArtList",
        "timespan": timespan, "maxrecords": max_records,
        "sort": "datedesc",
    })
    rows: list[dict[str, Any]] = []
    for a in payload.get("articles", []):
        try:
            seen = _parse_gdelt_date(a["seendate"])
        except (KeyError, ValueError):
            continue
        rows.append({
            "published_at": seen,
            "source": a.get("sourcecountry") or a.get("domain", ""),
            "title": a.get("title", ""),
            "url": a.get("url", ""),
            "language": a.get("language", ""),
            "categories": [a.get("domain")] if a.get("domain") else [],
        })
    return rows
