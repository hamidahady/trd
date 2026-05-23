"""Shared loader for api_info.csv — the single secrets file that sits beside
trd.py and holds API keys for every service the dashboard talks to.

File format (CSV, one KEY,VALUE per line; blank/comment lines OK):

    KRAKEN_API_KEY,...
    KRAKEN_API_SECRET,...
    FRED_API_KEY,...
    CRYPTOPANIC_TOKEN,...
    HF_TOKEN,...

The CSV lives in the project root (next to trd.py), NOT in the files/
folder, so the files/ tree can be pushed to a public Git remote without
leaking keys.
"""

from __future__ import annotations

import csv
from typing import Optional

from project_logger import get_logger, project_root

log = get_logger(__name__)

SECRETS_FILENAME = "api_info.csv"
SECRETS_PATH = project_root() / SECRETS_FILENAME

_cache: dict[str, str] | None = None


def load_secrets(refresh: bool = False) -> dict[str, str]:
    """Return all secrets as a dict {KEY: VALUE}.

    Cached after the first call; pass refresh=True to re-read from disk.
    If the file is missing, returns an empty dict — callers should handle
    the absence of any specific key gracefully (e.g. fall back to public
    endpoints).
    """
    global _cache
    if _cache is not None and not refresh:
        return _cache

    secrets: dict[str, str] = {}
    if not SECRETS_PATH.exists():
        log.warning(
            "no %s beside trd.py — API-key-requiring services will be skipped",
            SECRETS_FILENAME,
        )
        _cache = secrets
        return secrets

    with SECRETS_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or not row[0].strip() or row[0].strip().startswith("#"):
                continue
            if len(row) >= 2:
                secrets[row[0].strip()] = row[1].strip()

    if secrets:
        masked = {
            k: (f"{v[:4]}…{v[-4:]}" if len(v) > 8 else "(short)")
            for k, v in secrets.items()
        }
        log.info("loaded %d secrets from %s: %s",
                 len(secrets), SECRETS_FILENAME, list(secrets.keys()))
        log.debug("masked secret values: %s", masked)
    _cache = secrets
    return secrets


def get(key: str, default: Optional[str] = None) -> Optional[str]:
    """Convenience: load_secrets().get(key, default)."""
    return load_secrets().get(key, default)
