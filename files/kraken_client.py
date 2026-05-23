"""Minimal Kraken REST wrapper used by the dashboard.

Credentials are loaded via secrets_loader from api_info.csv, which sits
beside trd.py in the project root (NOT in this `files/` folder), so the
contents of `files/` can be safely pushed to a public Git remote without
leaking keys. The CSV holds one KEY,VALUE per line; for Kraken we read:
  KRAKEN_API_KEY,<key>
  KRAKEN_API_SECRET,<secret>

Only public endpoints are used here; the credentials are kept on the
client object so private endpoints can be wired in later without
changing the public surface.
"""

from __future__ import annotations

import time
from typing import Any

import requests

from project_logger import get_logger
from secrets_loader import load_secrets

log = get_logger(__name__)

KRAKEN_PUBLIC = "https://api.kraken.com/0/public"


def load_kraken_credentials() -> dict[str, str]:
    """Return only the Kraken-relevant rows from api_info.csv (the keys
    starting with KRAKEN_). Returns an empty dict if api_info.csv is
    missing or has no Kraken keys — the dashboard still works against
    public endpoints in that case.
    """
    secrets = load_secrets()
    creds = {k: v for k, v in secrets.items() if k.startswith("KRAKEN_")}
    if not creds:
        log.warning(
            "no KRAKEN_* keys in api_info.csv — using public endpoints only"
        )
    return creds


class KrakenClient:
    def __init__(self, creds: dict[str, str] | None = None, timeout: float = 15.0):
        self.creds = creds or {}
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "ai_trade-trd/0.1"})
        self._pairs_cache: dict[str, Any] | None = None
        self._pairs_cache_at: float = 0.0

    def _public(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{KRAKEN_PUBLIC}/{endpoint}"
        log.debug("GET %s params=%s", url, params)
        r = self.session.get(url, params=params, timeout=self.timeout)
        r.raise_for_status()
        payload = r.json()
        if payload.get("error"):
            raise RuntimeError(f"Kraken error: {payload['error']}")
        return payload["result"]

    def asset_pairs(self, ttl_seconds: float = 600.0) -> dict[str, Any]:
        """All tradable pairs. Cached for `ttl_seconds` to be polite to the API."""
        now = time.time()
        if self._pairs_cache and (now - self._pairs_cache_at) < ttl_seconds:
            return self._pairs_cache
        log.info("fetching Kraken AssetPairs")
        result = self._public("AssetPairs")
        self._pairs_cache = result
        self._pairs_cache_at = now
        log.info("Kraken returned %d pairs", len(result))
        return result

    def ticker(self, pair: str) -> dict[str, Any]:
        return self._public("Ticker", {"pair": pair})

    def ohlc(
        self,
        pair: str,
        interval: int = 60,
        since: int | None = None,
    ) -> dict[str, Any]:
        """OHLC candles. interval is Kraken's value in minutes
        (valid: 1, 5, 15, 30, 60, 240, 1440, 10080, 21600).

        When `since` (Unix seconds) is provided, Kraken returns candles
        whose period start is on or after that time. Kraken still caps the
        response at ~720 candles, so very wide windows are silently
        truncated — callers should warn or paginate (see ohlc_window).
        """
        params: dict[str, Any] = {"pair": pair, "interval": interval}
        if since is not None:
            params["since"] = int(since)
        return self._public("OHLC", params)

    def ohlc_window(
        self,
        pair: str,
        interval: int = 60,
        since: int | None = None,
        until: int | None = None,
    ) -> list[list]:
        """Fetch OHLC and optionally trim to <= `until`.

        Important Kraken behaviour: the OHLC endpoint returns at most ~720
        candles AND silently caps `since` at `now - 720*interval`. Asking
        for older history at a fine interval gives you the most-recent
        720 candles instead — paginating does not help, the data simply
        isn't exposed at that interval. Callers must check that the
        requested window fits before calling (see max_history_seconds).
        """
        result = self.ohlc(pair, interval=interval, since=since)
        rows = next((v for k, v in result.items() if k != "last"), None) or []
        if until is not None:
            rows = [r for r in rows if int(r[0]) <= until]
        return list(rows)

    @staticmethod
    def max_history_seconds(interval_minutes: int) -> int:
        """How far back Kraken's OHLC endpoint can reach at this interval."""
        return 720 * interval_minutes * 60
