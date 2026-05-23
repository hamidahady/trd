"""Central registry of every data source the dashboard talks to.

Used to drive the "Data Sources & Cadence" info pane and to keep the
metadata about each source in one place (history depth, granularity,
docs link) so the UI never lies about what the dashboard actually has.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field


@dataclass
class DataSource:
    name: str
    endpoint: str
    granularity: str
    history: str
    purpose: str
    docs: str = ""
    last_fetched: datetime.datetime | None = None


CATALOG: dict[str, DataSource] = {
    "kraken_ohlc": DataSource(
        name="Kraken OHLC + Ticker",
        endpoint="api.kraken.com/0/public/{OHLC,Ticker,AssetPairs}",
        granularity="1m / 5m / 15m / 30m / 1h / 4h / 1d / 1w / 15d",
        history="last 720 candles per interval (e.g. 30 d at 1h, 14 yr at 1w)",
        purpose="primary price + per-pair historical OHLC for the dashboard",
        docs="https://docs.kraken.com/api/",
    ),
    "alt_me_fng": DataSource(
        name="Crypto Fear & Greed Index",
        endpoint="api.alternative.me/fng/",
        granularity="1 day",
        history="2018-02-01 onward",
        purpose="sentiment gauge — contrarian at extremes (<15 / >85)",
        docs="https://alternative.me/crypto/fear-and-greed-index/",
    ),
    "coingecko_global": DataSource(
        name="CoinGecko global market",
        endpoint="api.coingecko.com/api/v3/global",
        granularity="live snapshot",
        history="current value only",
        purpose="total crypto market cap, BTC & ETH dominance",
        docs="https://www.coingecko.com/api/documentation",
    ),
    "coingecko_coin_chart": DataSource(
        name="CoinGecko per-coin history",
        endpoint="api.coingecko.com/api/v3/coins/{id}/market_chart",
        granularity="hourly (≤90 d) / daily (older)",
        history="back to coin's listing on CoinGecko",
        purpose="price / mcap / volume for coins Kraken does not list",
        docs="https://www.coingecko.com/api/documentation",
    ),
    "blockchain_charts": DataSource(
        name="Bitcoin on-chain (blockchain.info)",
        endpoint="api.blockchain.info/charts/{hash-rate, difficulty, ...}",
        granularity="1 day",
        history="2009-01-03 onward (Bitcoin genesis)",
        purpose="hash rate, difficulty, active addresses, fees, mempool",
        docs="https://www.blockchain.com/explorer/api/charts_api",
    ),
    "mempool_space": DataSource(
        name="Mempool.space fee snapshot",
        endpoint="mempool.space/api/v1/fees/recommended",
        granularity="live",
        history="current values only",
        purpose="live Bitcoin fee market (sat/vB)",
        docs="https://mempool.space/docs/api",
    ),
    "news_aggregator": DataSource(
        name="News aggregator (CoinDesk RSS + Reddit)",
        endpoint="coindesk.com/.../rss + reddit.com/r/CryptoCurrency/hot.json",
        granularity="live (refresh on demand)",
        history="rolling — newest ~60 stories merged across sources",
        purpose="headlines & community signals with publish timestamps",
        docs="https://www.coindesk.com/  +  https://www.reddit.com/dev/api/",
    ),
    "defillama_stables": DataSource(
        name="DefiLlama stablecoins",
        endpoint="stablecoins.llama.fi/{stablecoincharts/all, stablecoins}",
        granularity="1 day (history) / live (snapshot)",
        history="2018 onward",
        purpose="total stablecoin supply (leading-indicator for dry-powder)",
        docs="https://defillama.com/docs/api",
    ),
    "binance_us": DataSource(
        name="Binance.US — spot OHLC + 24h ticker",
        endpoint="api.binance.us/api/v3/{klines, ticker/24hr, exchangeInfo}",
        granularity="1m / 5m / 15m / 30m / 1h / 4h / 1d / 1w / 1mo",
        history="back to coin's listing on Binance.US",
        purpose="alternate spot source — coverage of pairs Kraken doesn't list",
        docs="https://docs.binance.us/",
    ),
    "okx_derivatives": DataSource(
        name="OKX — perp funding / OI / long-short",
        endpoint="okx.com/api/v5/public/funding-rate-history + /rubik/stat/contracts/*",
        granularity="8h (funding), 5m–1d (OI, long/short Rubik buckets)",
        history="last 100 funding intervals (~33 d), 720 Rubik buckets",
        purpose="derivatives positioning — strongest sub-week signal for crypto price",
        docs="https://www.okx.com/docs-v5/en/",
    ),
    "deribit_options": DataSource(
        name="Deribit — DVOL + put/call OI",
        endpoint="deribit.com/api/v2/public/{get_volatility_index_data, get_book_summary_by_currency}",
        granularity="1h (DVOL), live snapshot (put/call OI)",
        history="~3 years on DVOL, live snapshot on book summary",
        purpose="forward-looking implied volatility + options positioning",
        docs="https://docs.deribit.com/",
    ),
    "fred": DataSource(
        name="FRED — US macro (CPI, Fed Funds, M2, 10Y)",
        endpoint="api.stlouisfed.org/fred/series/observations",
        granularity="daily (DFF, DGS10) / monthly (CPI, M2)",
        history="50-90 years (CPI 1947+, DFF 1954+, M2 1959+, DGS10 1962+)",
        purpose="macro liquidity + risk-free rate context for crypto",
        docs="https://fred.stlouisfed.org/docs/api/fred/",
    ),
    "gdelt": DataSource(
        name="GDELT (news tone + volume)",
        endpoint="api.gdeltproject.org/api/v2/doc/doc",
        granularity="15 minutes (recent windows) / hourly / daily as timespan widens",
        history="2015-02-01 onward",
        purpose="customizable news tone + article volume for any query / keyword / phrase",
        docs="https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/",
    ),
    "yfinance_macro": DataSource(
        name="Yahoo Finance (macro tickers)",
        endpoint="yfinance (DX-Y.NYB, ^GSPC, ^IXIC, ^VIX, GC=F, ^TNX, CL=F)",
        granularity="1m / 1h / 1d / 1wk / 1mo",
        history="decades (1971+ for DXY, 1928+ for S&P, 1990+ for VIX)",
        purpose="cross-asset macro context (dollar, stocks, vol, gold, yields)",
        docs="https://pypi.org/project/yfinance/",
    ),
}


def mark_fetched(key: str) -> None:
    src = CATALOG.get(key)
    if src is not None:
        src.last_fetched = datetime.datetime.now()
