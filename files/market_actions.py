"""Top-10 / All-USD market-scan handlers and the All-USD price table renderer.

Extracted from trd.py so the dashboard stays small. Each public function
takes the CryptoDashboard instance as its first argument; nothing here
holds dashboard state.
"""

from __future__ import annotations

import threading
from tkinter import messagebox, ttk

import datetime

import cards
from data_catalog import mark_fetched
from market_scan import batch_ticker_summary, usd_pair_codes
from project_logger import get_logger

log = get_logger(__name__)


def on_top10(dash) -> None:
    """Rank USD pairs by 24h $-volume, then add 10 OHLC charts to the dashboard."""
    if not dash.display_to_pair:
        messagebox.showinfo("Loading",
                            "Pairs are still loading — try again in a moment.")
        return
    window = dash._read_window()
    if window is None:
        return
    since, until = window
    dash.status.set("ranking top 10 USD pairs by 24h $-volume…")
    log.info("Top-10 scan started")

    def worker() -> None:
        codes = usd_pair_codes(dash.pairs_info, dash.display_to_pair)
        log.info("Top-10 scanning %d USD pairs", len(codes))
        rows = batch_ticker_summary(dash.kraken, codes, dash.pairs_info)
        top = rows[:10]
        if not top:
            dash.root.after(
                0,
                lambda: messagebox.showerror("Top 10", "No ticker data available."),
            )
            return
        log.info("Top-10 result: %s",
                 ", ".join(f"{r['display']}={r['quote_vol']:.0f}" for r in top))
        interval = dash.interval_map.get(dash.interval_combo.get(), 60)

        def render_all() -> None:
            dash.status.set(f"loading top-10 charts (interval={interval}m)…")
            # Stagger to be polite to Kraken's rate limit.
            for idx, r in enumerate(top):
                dash.root.after(
                    idx * 250,
                    lambda d=r["display"], c=r["code"], iv=interval:
                        dash._fetch_and_render(d, c, iv, since=since, until=until),
                )

        dash.root.after(0, render_all)

    threading.Thread(target=worker, daemon=True).start()


def on_all_usd(dash) -> None:
    """Build a single table card with current Ticker stats for every USD pair."""
    if not dash.display_to_pair:
        messagebox.showinfo("Loading",
                            "Pairs are still loading — try again in a moment.")
        return
    dash.status.set("fetching prices for all USD pairs…")
    log.info("All-USD scan started")

    def worker() -> None:
        codes = usd_pair_codes(dash.pairs_info, dash.display_to_pair)
        rows = batch_ticker_summary(dash.kraken, codes, dash.pairs_info)
        if not rows:
            dash.root.after(
                0,
                lambda: messagebox.showerror("All USD", "No ticker data returned."),
            )
            return
        mark_fetched("kraken_ohlc")
        log.info("All-USD got %d priced pairs", len(rows))
        dash.root.after(0, lambda: render_price_table(dash, rows))

    threading.Thread(target=worker, daemon=True).start()


def render_price_table(dash, rows: list[dict]) -> None:
    """Replace any existing All-USD table with a fresh one of `rows`."""
    for entry in list(dash.added_charts):
        if entry.get("kind") == "table":
            dash._remove_chart(entry)
    if dash.placeholder is not None:
        dash.placeholder.destroy()
        dash.placeholder = None

    frame = ttk.LabelFrame(
        dash.chart_holder,
        text=f"All USD pairs — {len(rows)} pairs, sorted by 24h $-volume",
        padding=6,
    )
    frame.pack(side="top", fill="x", padx=8, pady=6)

    info_text = (
        f"Live snapshot — current 24h ticker values for {len(rows)} pairs   |   "
        f"fetched: {datetime.datetime.now():%Y-%m-%d %H:%M:%S}   |   "
        f"source: Kraken /public/Ticker  ·  granularity: live (no history)"
    )
    caption = ttk.Label(
        frame, text=info_text, foreground="#555",
        anchor="w", padding=(4, 2, 4, 0),
    )
    caption.pack(side="bottom", fill="x")

    cols = ("display", "last", "change_pct", "high24", "low24", "quote_vol")
    headings = ("Pair", "Last", "24h %", "24h High", "24h Low", "24h $-Volume")
    widths = (110, 110, 80, 110, 110, 140)

    holder = ttk.Frame(frame)
    holder.pack(side="left", fill="both", expand=True)
    tree = ttk.Treeview(holder, columns=cols, show="headings", height=18)
    for c, h, w in zip(cols, headings, widths):
        tree.heading(c, text=h)
        tree.column(c, anchor="w" if c == "display" else "e", width=w)
    vsb = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")

    for r in rows:
        tree.insert("", "end", values=(
            r["display"], f"{r['last']:,.6g}", f"{r['change_pct']:+.2f}%",
            f"{r['high24']:,.6g}", f"{r['low24']:,.6g}", f"{r['quote_vol']:,.0f}",
        ))

    side = ttk.Frame(frame)
    side.pack(side="right", fill="y", padx=(6, 0))
    entry = {
        "kind": "table", "frame": frame, "tree": tree, "display": "All USD",
        "info_text": info_text,
        "pdf_figure": cards.build_price_table_pdf_figure(rows),
    }
    ttk.Button(side, text="Refresh",
               command=lambda c=entry: dash._refresh_chart(c)).pack(pady=2, fill="x")
    ttk.Button(side, text="Remove",
               command=lambda c=entry: dash._remove_chart(c)).pack(pady=2, fill="x")

    dash.added_charts.append(entry)
    log.info("rendered All-USD table with %d rows", len(rows))
    dash.status.set(f"All-USD table: {len(rows)} pairs displayed")
