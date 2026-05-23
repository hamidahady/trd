"""Pure-data helpers for the Top-10 / All-USD market-scan features.

Kept free of Tk/matplotlib so they can be unit-tested in isolation and
reused from any future module (e.g. an offline batch ranker).
"""

from __future__ import annotations

from typing import Any

from project_logger import get_logger

log = get_logger(__name__)


def usd_pair_codes(
    pairs_info: dict[str, dict],
    display_to_pair: dict[str, str],
) -> list[str]:
    """Return Kraken pair codes whose quote currency contains 'USD' and that
    are currently online.

    Kraken's quote field is e.g. 'ZUSD', 'USD', 'USDT', 'USDC'. Anything
    with 'USD' in it is treated as a USD-side pair so stablecoin variants
    come through too.
    """
    out: list[str] = []
    for _display, code in display_to_pair.items():
        info = pairs_info.get(code, {})
        quote = info.get("quote", "")
        status = info.get("status", "online")
        if "USD" in quote and status == "online":
            out.append(code)
    return out


def batch_ticker_summary(
    kraken_client,
    codes: list[str],
    pairs_info: dict[str, dict],
    chunk_size: int = 100,
) -> list[dict[str, Any]]:
    """Call Kraken Ticker in chunks, return rows sorted by 24h $-volume desc.

    Each row: code, display, last, change_pct, vol24, quote_vol, high24, low24.
    Pairs whose ticker entry is malformed are dropped rather than failing
    the whole scan.
    """
    rows: list[dict[str, Any]] = []
    for i in range(0, len(codes), chunk_size):
        batch = codes[i:i + chunk_size]
        try:
            tickers = kraken_client.ticker(",".join(batch))
        except Exception:  # noqa: BLE001
            log.exception("ticker batch %d-%d failed", i, i + len(batch))
            continue
        for code, info in tickers.items():
            try:
                last = float(info["c"][0])
                opn = float(info["o"])
                vol24 = float(info["v"][1])
                high24 = float(info["h"][1])
                low24 = float(info["l"][1])
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            quote_vol = vol24 * last
            change_pct = (last / opn - 1.0) * 100.0 if opn else 0.0
            wsname = pairs_info.get(code, {}).get("wsname", code)
            rows.append({
                "code": code,
                "display": wsname,
                "last": last,
                "change_pct": change_pct,
                "vol24": vol24,
                "quote_vol": quote_vol,
                "high24": high24,
                "low24": low24,
            })
    rows.sort(key=lambda r: r["quote_vol"], reverse=True)
    return rows
