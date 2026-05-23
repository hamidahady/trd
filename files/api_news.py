"""Crypto news aggregator from two free, no-key sources:

  1. CoinDesk RSS — curated industry news
  2. Reddit r/CryptoCurrency hot.json — community headlines & links

CryptoCompare's free news endpoint started requiring an API key in 2025,
so we don't use it any more. Both sources here are still public.
"""

from __future__ import annotations

import datetime
import email.utils
import xml.etree.ElementTree as ET
from typing import Any

import requests

from project_logger import get_logger

log = get_logger(__name__)

COINDESK_RSS = "https://www.coindesk.com/arc/outboundfeeds/rss/"
REDDIT_HOT = "https://www.reddit.com/r/CryptoCurrency/hot.json"

# Reddit blocks requests without a descriptive User-Agent.
_UA = "ai_trade-trd/0.1 (Reddit + RSS reader)"


def _parse_rfc822(date_str: str) -> datetime.datetime:
    """Parse an RSS-style date ('Wed, 21 May 2026 14:32:00 +0000')."""
    try:
        return email.utils.parsedate_to_datetime(date_str).replace(tzinfo=None)
    except (TypeError, ValueError):
        return datetime.datetime.now()


def _fetch_coindesk_rss(limit: int) -> list[dict[str, Any]]:
    r = requests.get(COINDESK_RSS, headers={"User-Agent": _UA}, timeout=20)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    items: list[dict[str, Any]] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        desc = (item.findtext("description") or "").strip()
        cats = [c.text for c in item.findall("category") if c.text]
        items.append({
            "published_at": _parse_rfc822(pub),
            "source": "CoinDesk",
            "title": title,
            "url": link,
            "categories": cats,
            "body": desc[:400],
        })
        if len(items) >= limit:
            break
    log.info("CoinDesk RSS returned %d items", len(items))
    return items


def _fetch_reddit_hot(limit: int) -> list[dict[str, Any]]:
    r = requests.get(
        REDDIT_HOT,
        params={"limit": min(100, limit)},
        headers={"User-Agent": _UA},
        timeout=20,
    )
    r.raise_for_status()
    payload = r.json()
    posts = (payload.get("data") or {}).get("children") or []
    items: list[dict[str, Any]] = []
    for p in posts:
        d = p.get("data", {})
        flair = d.get("link_flair_text") or d.get("category")
        cats = [flair] if flair else []
        url = d.get("url_overridden_by_dest") or d.get("url") or ""
        body = (d.get("selftext") or "").strip()
        items.append({
            "published_at": datetime.datetime.fromtimestamp(
                int(d.get("created_utc") or 0)
            ),
            "source": f"r/{d.get('subreddit', 'CryptoCurrency')}",
            "title": d.get("title", ""),
            "url": url,
            "categories": cats,
            "body": body[:400],
        })
    log.info("Reddit hot returned %d items", len(items))
    return items


def news(lang: str = "EN", limit: int = 60) -> list[dict[str, Any]]:
    """Combined headlines from CoinDesk RSS and r/CryptoCurrency hot,
    sorted newest-first. `lang` is ignored — both sources are English-only.

    Failures of one source don't break the other.
    """
    items: list[dict[str, Any]] = []
    try:
        items.extend(_fetch_coindesk_rss(limit=max(20, limit // 2)))
    except Exception:  # noqa: BLE001
        log.exception("CoinDesk RSS fetch failed")
    try:
        items.extend(_fetch_reddit_hot(limit=max(30, limit // 2)))
    except Exception:  # noqa: BLE001
        log.exception("Reddit hot fetch failed")
    items.sort(key=lambda x: x["published_at"], reverse=True)
    return items[:limit]
