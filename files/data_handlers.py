"""Tier-0 data card handlers — Fear & Greed, BTC dominance, stablecoin
supply, BTC on-chain pack, news feed, macro overlay.

Each public function takes the dashboard as its first arg, runs the
network call on a worker thread (via card_utils.spawn), and renders the
result as a card (via card_utils.attach_card). Extracted from trd.py to
keep that file focused on UI wiring.
"""

from __future__ import annotations

from tkinter import messagebox, ttk

import api_alt_me
import api_blockchain
import api_coingecko
import api_binance_us
import api_defillama
import api_deribit
import api_fred
import api_gdelt
import api_news
import api_okx
import api_yfinance
import cards
from card_utils import attach_card, spawn
from data_catalog import mark_fetched
from project_logger import get_logger

log = get_logger(__name__)


# ---------------------------------------------------------------- Fear & Greed
def on_add_fng(dash) -> None:
    dash.status.set("fetching Fear & Greed history…")

    def fetch():
        history = api_alt_me.fetch_fng_history(limit=0)  # full history
        mark_fetched("alt_me_fng")
        return history

    def render(history):
        fig = cards.build_fng_figure(history)
        title = (
            f"Fear & Greed Index   |   alternative.me   |   "
            f"{len(history)} daily points"
        )
        if history:
            oldest = history[0]["date"].strftime("%Y-%m-%d")
            newest = history[-1]["date"].strftime("%Y-%m-%d")
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(history)} daily points (one per day)   |   "
                f"source: alternative.me  ·  granularity: 1 day"
            )
        else:
            info = "no Fear & Greed data fetched"
        attach_card(dash, title, fig, kind="fng", info_text=info)

    spawn(dash, fetch, render)


# ---------------------------------------------------------------- BTC dominance
def on_add_dominance(dash) -> None:
    dash.status.set("fetching CoinGecko global overview…")

    def fetch():
        overview = api_coingecko.global_overview()
        mark_fetched("coingecko_global")
        return overview

    def render(overview):
        fig = cards.build_dominance_figure(overview)
        title = (
            "Crypto Market Overview   |   CoinGecko /global   |   "
            "snapshot (refresh to update)"
        )
        updated = overview.get("updated_at")
        info = (
            f"Live snapshot — no history exposed by CoinGecko's free /global "
            f"endpoint.   |   Last update: "
            f"{updated:%Y-%m-%d %H:%M:%S}" if updated else
            "Live snapshot — no history exposed by CoinGecko's free /global endpoint."
        )
        info += "   |   source: CoinGecko /global  ·  granularity: live"
        attach_card(dash, title, fig, kind="dominance", info_text=info)

    spawn(dash, fetch, render)


# ------------------------------------------------------------ stablecoin supply
def on_add_stablecoin_supply(dash) -> None:
    dash.status.set("fetching DefiLlama stablecoin history…")

    def fetch():
        series = api_defillama.total_stablecoin_history()
        mark_fetched("defillama_stables")
        return series

    def render(series):
        fig = cards.build_simple_line_figure(
            "Total stablecoin supply (DefiLlama)", series, y_label="USD",
        )
        if series:
            oldest = series[0][0].strftime("%Y-%m-%d")
            newest = series[-1][0].strftime("%Y-%m-%d")
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(series)} daily points   |   "
                f"source: DefiLlama stablecoincharts/all  ·  granularity: 1 day"
            )
        else:
            info = "no stablecoin data fetched"
        attach_card(
            dash, "Stablecoin Supply — DefiLlama (daily)", fig,
            kind="stables", info_text=info,
        )

    spawn(dash, fetch, render)


# ------------------------------------------------------- BTC on-chain pack
def on_add_btc_onchain(dash) -> None:
    dash.status.set("fetching BTC on-chain pack from blockchain.info…")

    def fetch():
        results: list[tuple[dict, list]] = []
        for spec in api_blockchain.ON_CHAIN_CHARTS:
            try:
                series = api_blockchain.chart(spec["key"], timespan="1year")
            except Exception:  # noqa: BLE001
                log.exception("on-chain fetch failed for %s", spec["key"])
                series = []
            results.append((spec, series))
        try:
            fees = api_blockchain.mempool_fees()
        except Exception:  # noqa: BLE001
            log.exception("mempool.space fees failed")
            fees = None
        mark_fetched("blockchain_charts")
        if fees is not None:
            mark_fetched("mempool_space")
        return results, fees

    def render(payload):
        results, fees = payload
        for spec, series in results:
            if not series:
                continue
            fig = cards.build_simple_line_figure(
                spec["label"], series, y_label=spec["unit"],
            )
            oldest = series[0][0].strftime("%Y-%m-%d")
            newest = series[-1][0].strftime("%Y-%m-%d")
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(series)} daily points   |   "
                f"source: blockchain.info /charts/{spec['key']}  ·  "
                f"granularity: 1 day  ·  unit: {spec['unit'] or '—'}"
            )
            attach_card(
                dash,
                f"{spec['label']} — blockchain.info (1y daily)",
                fig, kind="onchain", info_text=info,
            )
        if fees:
            summary = (
                f"Live BTC fees (mempool.space, {fees['fetched_at']:%H:%M:%S}) — "
                f"fastest={fees['fastestFee']} sat/vB · "
                f"½h={fees['halfHourFee']} · "
                f"1h={fees['hourFee']} · "
                f"economy={fees['economyFee']} · "
                f"min={fees['minimumFee']}"
            )
            log.info(summary)
            dash.status.set(summary)

    spawn(dash, fetch, render)


# ----------------------------------------------------------------------- news
def on_add_news(dash) -> None:
    dash.status.set("fetching news (CoinDesk RSS + Reddit)…")

    def fetch():
        items = api_news.news(limit=60)
        mark_fetched("news_aggregator")
        return items

    def render(items):
        if dash.placeholder is not None:
            dash.placeholder.destroy()
            dash.placeholder = None
        frame = ttk.LabelFrame(
            dash.chart_holder,
            text=f"News Feed — CoinDesk RSS + r/CryptoCurrency "
                 f"({len(items)} stories, double-click row to open)",
            padding=6,
        )
        frame.pack(side="top", fill="both", expand=True, padx=8, pady=6)

        # Bottom caption — packed first so it claims the bottom row.
        if items:
            ordered = sorted(items, key=lambda x: x["published_at"], reverse=True)
            newest = ordered[0]["published_at"]
            oldest = ordered[-1]["published_at"]
            info = (
                f"Newest: {newest:%Y-%m-%d %H:%M}   |   "
                f"Oldest: {oldest:%Y-%m-%d %H:%M}   |   "
                f"{len(items)} stories merged   |   "
                f"sources: CoinDesk RSS  +  reddit.com/r/CryptoCurrency  ·  "
                f"granularity: live"
            )
        else:
            info = "no stories fetched"
        caption = ttk.Label(
            frame, text=info, foreground="#555",
            anchor="w", padding=(4, 2, 4, 0),
        )
        caption.pack(side="bottom", fill="x")

        inner = cards.build_news_panel(frame, items)
        inner.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(frame)
        side.pack(side="right", fill="y", padx=(6, 0))
        entry = {
            "kind": "news",
            "frame": frame,
            "display": "News Feed",
            "info_text": info,
            "pdf_figure": cards.build_news_pdf_figure(items),
        }
        ttk.Button(
            side, text="Refresh",
            command=lambda c=entry: (dash._remove_chart(c), on_add_news(dash)),
        ).pack(pady=2, fill="x")
        ttk.Button(
            side, text="Remove",
            command=lambda c=entry: dash._remove_chart(c),
        ).pack(pady=2, fill="x")
        dash.added_charts.append(entry)
        log.info("attached card: News Feed (%d items)", len(items))
        dash.status.set(f"news feed: {len(items)} stories")
        if dash._info_pane_visible:
            dash.info_pane.refresh()

    spawn(dash, fetch, render)


# ---------------------------------------------------------------- macro overlay
def on_add_macro(dash) -> None:
    label = dash.macro_var.get().strip()
    symbol = next(
        (s for lab, s, _d in api_yfinance.MACRO_SYMBOLS if lab == label),
        None,
    )
    if symbol is None:
        messagebox.showinfo("Macro", "Pick a macro ticker first.")
        return
    window = dash._read_window() or (None, None)
    since, until = window
    if since is not None and until is not None:
        days = max(7, int((until - since) / 86400) + 1)
        period = (
            f"{days}d" if days <= 60
            else "1y" if days <= 365
            else f"{days // 365 + 1}y"
        )
    else:
        period = "1y"
    dash.status.set(f"fetching macro {label} ({symbol}) period={period}…")

    def fetch():
        series = api_yfinance.history(symbol, period=period, interval="1d")
        mark_fetched("yfinance_macro")
        return series

    def render(series):
        fig = cards.build_simple_line_figure(
            f"{label} ({symbol})", series, y_label="Close",
        )
        if series:
            oldest = series[0][0].strftime("%Y-%m-%d")
            newest = series[-1][0].strftime("%Y-%m-%d")
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(series)} daily closes   |   "
                f"source: Yahoo Finance ({symbol})  ·  "
                f"granularity: 1 day  ·  period requested: {period}"
            )
        else:
            info = f"no data returned by yfinance for {symbol}"
        attach_card(
            dash,
            f"Macro — {label} [{symbol}]   |   yfinance (1d, {period})",
            fig, kind="macro", info_text=info,
        )

    spawn(dash, fetch, render)


# ---------------------------------------------------------------- GDELT
def on_add_gdelt(dash) -> None:
    """Fetch GDELT TimelineTone + TimelineVol for whatever the user typed
    in the GDELT query box. If the box is empty, default to the base of
    the currently selected pair (e.g. 'BNB/USD' → 'BNB'), falling back to
    'bitcoin' if no pair is picked yet."""
    query = (dash.gdelt_query_var.get() or "").strip()
    if not query:
        selected = (dash.search_var.get() or "").strip()
        if selected and "/" in selected:
            query = selected.split("/")[0]
        else:
            query = "bitcoin"
        dash.gdelt_query_var.set(query)
    timespan = (dash.gdelt_timespan_var.get() or "").strip() or "7d"

    dash.status.set(f"fetching GDELT for {query!r} (timespan={timespan})…")
    log.info("GDELT card requested: q=%r timespan=%s", query, timespan)

    def fetch():
        tone = api_gdelt.timeline_tone(query, timespan=timespan)
        # Volume can occasionally fail when the query is too narrow; don't
        # let that break the whole card.
        try:
            volume = api_gdelt.timeline_volume(query, timespan=timespan)
        except Exception:  # noqa: BLE001
            log.exception("GDELT TimelineVol failed for %r", query)
            volume = []
        mark_fetched("gdelt")
        return query, timespan, tone, volume

    def render(payload):
        q, ts, tone, vol = payload
        fig = cards.build_gdelt_figure(q, ts, tone, vol)
        if tone:
            oldest = tone[0][0].strftime("%Y-%m-%d %H:%M")
            newest = tone[-1][0].strftime("%Y-%m-%d %H:%M")
            recent = tone[-1][1]
            sentiment = ("bullish" if recent > 0.3
                         else "bearish" if recent < -0.3
                         else "neutral")
            info = (
                f"Data range: {oldest} UTC  →  {newest} UTC   |   "
                f"{len(tone)} sentiment buckets, {len(vol)} volume buckets   |   "
                f"latest tone = {recent:+.2f} ({sentiment})   |   "
                f"source: GDELT 2.0 doc/doc  ·  granularity: 15 min – 1d "
                f"(scales with timespan)  ·  query: {q!r}"
            )
        else:
            info = f"no data returned by GDELT for query {q!r} over {ts}"
        attach_card(
            dash, f"GDELT — \"{q}\" ({ts})", fig, kind="gdelt", info_text=info,
        )

    spawn(dash, fetch, render)


# ----------------------------------------------------------------------- FRED
def on_add_fred(dash) -> None:
    """Fetch the four-series FRED macro pack (CPI, Fed Funds, M2, 10Y yield)
    and drop each as its own line card with a data-range caption."""
    dash.status.set("fetching FRED macro pack (CPI / Fed Funds / M2 / 10Y)…")

    def fetch():
        results: list[tuple[dict, list]] = []
        for spec in api_fred.SERIES:
            try:
                series = api_fred.observations(spec["id"])
            except Exception:  # noqa: BLE001
                log.exception("FRED fetch failed for %s", spec["id"])
                series = []
            results.append((spec, series))
        mark_fetched("fred")
        return results

    def render(payload):
        for spec, series in payload:
            if not series:
                log.warning("no data returned for FRED %s — skipping card",
                            spec["id"])
                continue
            fig = cards.build_simple_line_figure(
                f"{spec['label']} ({spec['id']})",
                series, y_label=spec["unit"],
            )
            oldest = series[0][0].strftime("%Y-%m-%d")
            newest = series[-1][0].strftime("%Y-%m-%d")
            latest = series[-1][1]
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(series)} observations   |   "
                f"latest = {latest:,.4g} {spec['unit']}   |   "
                f"source: FRED ({spec['id']})  ·  granularity: {spec['granularity']}  ·  "
                f"{spec['purpose']}"
            )
            attach_card(
                dash,
                f"FRED — {spec['label']} ({spec['id']})",
                fig, kind="fred", info_text=info,
            )

    spawn(dash, fetch, render)


# ============================================================ BINANCE.US
def on_add_binance_us_spot(dash) -> None:
    """OHLC chart from Binance.US for the symbol typed in the Binance.US
    entry box (default BTCUSDT). Interval comes from the same row."""
    symbol = (dash.binance_us_symbol_var.get() or "BTCUSDT").upper().strip()
    interval = (dash.binance_us_interval_var.get() or "1d").strip()
    limit = 500

    dash.status.set(f"fetching Binance.US {symbol} {interval}…")

    def fetch():
        candles = api_binance_us.klines(symbol, interval=interval, limit=limit)
        ticker = api_binance_us.ticker_24h(symbol)
        mark_fetched("binance_us")
        return symbol, interval, candles, ticker

    def render(payload):
        sym, ivl, candles, ticker = payload
        if not candles:
            from tkinter import messagebox
            messagebox.showerror("Binance.US",
                                 f"No data returned for {sym}.")
            return
        # Build a Close-series for the line figure.
        close_series = [(t, c) for (t, o, h, l, c, v) in candles]
        fig = cards.build_simple_line_figure(
            f"Binance.US {sym} ({ivl})",
            close_series, y_label="Close (USDT)",
        )
        oldest = candles[0][0].strftime("%Y-%m-%d %H:%M")
        newest = candles[-1][0].strftime("%Y-%m-%d %H:%M")
        last_price = candles[-1][4]
        change_pct = float(ticker.get("priceChangePercent") or 0)
        vol_quote = float(ticker.get("quoteVolume") or 0)
        info = (
            f"Data range: {oldest}  →  {newest}   |   "
            f"{len(candles)} {ivl} candles   |   "
            f"last = {last_price:,.4g}   |   24h change = {change_pct:+.2f}%   |   "
            f"24h volume = {vol_quote/1e6:,.1f} M USDT   |   "
            f"source: Binance.US /api/v3/klines"
        )
        attach_card(
            dash, f"Binance.US — {sym} ({ivl})", fig,
            kind="binance_us", info_text=info,
        )

    spawn(dash, fetch, render)


# ================================================================ OKX
def on_add_okx_derivatives(dash) -> None:
    """One click → three cards: funding rate history, open-interest
    history, and long/short account ratio. Symbol drives instId (BTC, ETH,
    SOL, ...). Default BTC."""
    ccy = (dash.okx_ccy_var.get() or "BTC").upper().strip()
    period = (dash.okx_period_var.get() or "1H").strip()
    inst_id = f"{ccy}-USDT-SWAP"

    dash.status.set(f"fetching OKX derivatives pack for {ccy} ({period})…")

    def fetch():
        results = {}
        try:
            results["funding"] = api_okx.funding_rate_history(inst_id, limit=100)
        except Exception:  # noqa: BLE001
            log.exception("OKX funding fetch failed")
            results["funding"] = []
        try:
            results["oi"] = api_okx.open_interest_history(ccy, period=period)
        except Exception:  # noqa: BLE001
            log.exception("OKX OI fetch failed")
            results["oi"] = []
        try:
            results["ls"] = api_okx.long_short_account_ratio(ccy, period=period)
        except Exception:  # noqa: BLE001
            log.exception("OKX long/short fetch failed")
            results["ls"] = []
        mark_fetched("okx_derivatives")
        return ccy, period, inst_id, results

    def render(payload):
        ccy, per, inst, r = payload

        # ---- funding rate card
        if r["funding"]:
            # Convert decimal funding to % per 8h equivalent for readability.
            pct_series = [(t, v * 100.0) for (t, v) in r["funding"]]
            fig = cards.build_simple_line_figure(
                f"OKX perp funding rate — {inst}",
                pct_series, y_label="Funding rate (% per 8h)",
            )
            oldest = pct_series[0][0].strftime("%Y-%m-%d %H:%M")
            newest = pct_series[-1][0].strftime("%Y-%m-%d %H:%M")
            latest = pct_series[-1][1]
            tilt = ("longs paying shorts (bullish-positioned)" if latest > 0.005
                    else "shorts paying longs (bearish-positioned)" if latest < -0.005
                    else "balanced")
            info = (
                f"Data range: {oldest} UTC  →  {newest} UTC   |   "
                f"{len(pct_series)} funding settlements   |   "
                f"latest = {latest:+.4f}%/8h ({tilt})   |   "
                f"source: OKX /api/v5/public/funding-rate-history  ·  "
                f"granularity: 8h"
            )
            attach_card(
                dash, f"OKX Funding — {inst}", fig,
                kind="okx", info_text=info,
            )

        # ---- open interest card
        if r["oi"]:
            oi_series = [(t, oi) for (t, oi, _vol) in r["oi"]]
            fig = cards.build_simple_line_figure(
                f"OKX open interest — {ccy}",
                oi_series, y_label="Open interest (USD)",
            )
            oldest = oi_series[0][0].strftime("%Y-%m-%d %H:%M")
            newest = oi_series[-1][0].strftime("%Y-%m-%d %H:%M")
            latest = oi_series[-1][1]
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(oi_series)} buckets   |   "
                f"latest OI = ${latest/1e9:,.2f} B   |   "
                f"source: OKX /rubik/stat/contracts/open-interest-volume  ·  "
                f"granularity: {per}  ·  rising OI = leverage build-up"
            )
            attach_card(
                dash, f"OKX Open Interest — {ccy} ({per})", fig,
                kind="okx", info_text=info,
            )

        # ---- long/short ratio card
        if r["ls"]:
            fig = cards.build_simple_line_figure(
                f"OKX long/short account ratio — {ccy}",
                r["ls"], y_label="Long / short accounts",
            )
            oldest = r["ls"][0][0].strftime("%Y-%m-%d %H:%M")
            newest = r["ls"][-1][0].strftime("%Y-%m-%d %H:%M")
            latest = r["ls"][-1][1]
            tilt = ("more accounts long (>1)" if latest > 1.0
                    else "more accounts short (<1)")
            info = (
                f"Data range: {oldest}  →  {newest}   |   "
                f"{len(r['ls'])} buckets   |   "
                f"latest ratio = {latest:.2f}  ({tilt})   |   "
                f"source: OKX /rubik/stat/contracts/long-short-account-ratio  ·  "
                f"granularity: {per}"
            )
            attach_card(
                dash, f"OKX Long/Short — {ccy} ({per})", fig,
                kind="okx", info_text=info,
            )

    spawn(dash, fetch, render)


# ============================================================ DERIBIT
def on_add_deribit_options(dash) -> None:
    """One click → DVOL (implied vol) line chart + put/call OI summary
    card for the currency in the Deribit entry box (default BTC)."""
    ccy = (dash.deribit_ccy_var.get() or "BTC").upper().strip()
    dvol_days = int(dash.deribit_days_var.get() or 30)

    dash.status.set(f"fetching Deribit DVOL + options for {ccy}…")

    def fetch():
        try:
            dvol = api_deribit.dvol_history(ccy, days=dvol_days,
                                             resolution_seconds=3600)
        except Exception:  # noqa: BLE001
            log.exception("Deribit DVOL fetch failed")
            dvol = []
        try:
            pc = api_deribit.put_call_oi_ratio(ccy)
        except Exception:  # noqa: BLE001
            log.exception("Deribit put/call fetch failed")
            pc = None
        mark_fetched("deribit_options")
        return ccy, dvol, pc

    def render(payload):
        ccy, dvol, pc = payload

        # ---- DVOL card (implied vol line chart)
        if dvol:
            fig = cards.build_simple_line_figure(
                f"Deribit {ccy} DVOL — implied volatility index",
                dvol, y_label="DVOL (annualised %)",
            )
            oldest = dvol[0][0].strftime("%Y-%m-%d %H:%M")
            newest = dvol[-1][0].strftime("%Y-%m-%d %H:%M")
            latest = dvol[-1][1]
            mood = ("complacent" if latest < 40
                    else "normal" if latest < 60
                    else "elevated" if latest < 80
                    else "panic")
            info = (
                f"Data range: {oldest} UTC  →  {newest} UTC   |   "
                f"{len(dvol)} hourly points   |   "
                f"latest DVOL = {latest:.1f} ({mood})   |   "
                f"source: Deribit /public/get_volatility_index_data  ·  "
                f"granularity: 1 hour  ·  forward-looking expected vol"
            )
            attach_card(
                dash, f"Deribit DVOL — {ccy} (implied vol)", fig,
                kind="deribit", info_text=info,
            )

        # ---- Put/Call OI ratio summary as a table figure
        if pc:
            ratio = pc["put_call_ratio"]
            bias = ("bearish positioning" if ratio > 1.1
                    else "neutral" if ratio > 0.7
                    else "bullish positioning")
            # Build a small ratio-by-expiry table figure.
            rows = []
            for exp, e in sorted(pc["expiries_grouped"].items()):
                rows.append([
                    exp,
                    f"{e['put_oi']:,.0f}",
                    f"{e['call_oi']:,.0f}",
                    f"{e['ratio']:.2f}",
                ])
            rows = rows[:15]  # top 15 expiries
            footer = (
                f"Total put OI: {pc['put_oi']:,.0f}  ·  "
                f"Total call OI: {pc['call_oi']:,.0f}  ·  "
                f"Aggregate P/C ratio: {ratio:.3f}  ·  "
                f"Underlying ≈ ${pc['underlying_price']:,.0f}  ·  "
                f"Snapshot: {pc['fetched_at']:%Y-%m-%d %H:%M:%S}"
            )
            fig = cards.build_table_figure(
                f"Deribit {ccy} Put/Call OI by expiry — {bias} (ratio {ratio:.2f})",
                headers=["Expiry", "Put OI", "Call OI", "P/C ratio"],
                rows=rows, info_text=footer, max_rows=15,
                col_widths=[0.25, 0.25, 0.25, 0.25],
            )
            info = (
                f"Live snapshot (no history)   |   "
                f"{sum(1 for _ in pc['expiries_grouped'])} active expiries   |   "
                f"aggregate put/call OI ratio = {ratio:.3f} ({bias})   |   "
                f"source: Deribit /public/get_book_summary_by_currency  ·  "
                f"granularity: live"
            )
            attach_card(
                dash, f"Deribit Put/Call OI — {ccy}", fig,
                kind="deribit", info_text=info,
            )

    spawn(dash, fetch, render)
