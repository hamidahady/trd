"""Card-shaped widgets for the dashboard's scroll area:

* build_fng_figure(history)            — gauge + 1-year sparkline
* build_dominance_figure(payload)      — donut of BTC vs ETH vs other
* build_simple_line_figure(...)        — generic single-series line chart
* build_news_panel(parent, items)      — Treeview of news headlines
* build_info_pane(parent, catalog)     — table of data sources

All figure builders return a matplotlib Figure so the caller can wrap
it in FigureCanvasTkAgg, identical to the price-chart pattern.
"""

from __future__ import annotations

import datetime
import webbrowser
from typing import Any, Sequence

from matplotlib.figure import Figure

# Avoid importing Tk at module load — only the panel-builders need it.


def build_fng_figure(
    history: list[dict[str, Any]],
    figsize: tuple[float, float] = (11.0, 3.3),
    dpi: int = 100,
) -> Figure:
    """Semicircle gauge + sparkline of the last 365 days."""
    if not history:
        fig = Figure(figsize=figsize, dpi=dpi)
        ax = fig.add_subplot(111)
        ax.text(0.5, 0.5, "no Fear & Greed data", ha="center", va="center")
        ax.set_axis_off()
        return fig

    current = history[-1]
    value = int(current["value"])
    classification = current["classification"]

    fig = Figure(figsize=figsize, dpi=dpi)
    # Two panels side by side: gauge | sparkline
    ax_gauge = fig.add_subplot(121, projection="polar")
    ax_line = fig.add_subplot(122)

    # ---- Gauge -----------------------------------------------------------
    # Semicircle from 180° (left) to 0° (right), 0..100.
    import numpy as np
    bands = [(0, 25, "#d73027"),   # Extreme Fear   (red)
             (25, 45, "#fc8d59"),  # Fear           (orange)
             (45, 55, "#fee08b"),  # Neutral        (yellow)
             (55, 75, "#d9ef8b"),  # Greed          (light green)
             (75, 100, "#1a9850")] # Extreme Greed  (green)
    for lo, hi, color in bands:
        theta = np.linspace(np.pi - np.pi * lo / 100,
                            np.pi - np.pi * hi / 100, 30)
        ax_gauge.bar(theta, 1, width=(theta[0] - theta[-1]) / 30 * 1.05,
                     bottom=2, color=color, edgecolor="none")
    # Needle
    needle_theta = np.pi - np.pi * value / 100
    ax_gauge.plot([needle_theta, needle_theta], [0, 2.9],
                  color="black", linewidth=2.5)
    ax_gauge.scatter([needle_theta], [0], color="black", s=30)
    ax_gauge.set_ylim(0, 3.2)
    ax_gauge.set_theta_offset(0)
    ax_gauge.set_theta_direction(1)
    ax_gauge.set_thetamin(0)
    ax_gauge.set_thetamax(180)
    ax_gauge.set_xticks([])
    ax_gauge.set_yticks([])
    ax_gauge.spines["polar"].set_visible(False)
    ax_gauge.set_title(f"Fear & Greed: {value} ({classification})", pad=14)

    # ---- Sparkline -------------------------------------------------------
    recent = history[-365:]
    xs = [r["date"] for r in recent]
    ys = [r["value"] for r in recent]
    ax_line.plot(xs, ys, color="#1f77b4", linewidth=1.4)
    ax_line.axhspan(0, 25, alpha=0.10, color="#d73027")
    ax_line.axhspan(75, 100, alpha=0.10, color="#1a9850")
    ax_line.set_ylim(0, 100)
    ax_line.set_title(f"Last {len(recent)} days  "
                      f"({xs[0].date()} → {xs[-1].date()})", fontsize=9)
    ax_line.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def build_dominance_figure(
    overview: dict[str, Any],
    figsize: tuple[float, float] = (11.0, 3.3),
    dpi: int = 100,
) -> Figure:
    """Donut of BTC / ETH / other dominance + headline numbers."""
    pct = overview.get("market_cap_percentage", {}) or {}
    btc = float(pct.get("btc") or 0)
    eth = float(pct.get("eth") or 0)
    other = max(0.0, 100.0 - btc - eth)

    fig = Figure(figsize=figsize, dpi=dpi)
    ax_donut = fig.add_subplot(121)
    ax_text = fig.add_subplot(122)

    labels = [f"BTC  {btc:.1f}%", f"ETH  {eth:.1f}%", f"Other  {other:.1f}%"]
    sizes = [btc, eth, other]
    colors = ["#f7931a", "#627eea", "#999999"]
    wedges, _texts = ax_donut.pie(
        sizes, labels=labels, startangle=90, colors=colors,
        wedgeprops=dict(width=0.42, edgecolor="white"),
    )
    ax_donut.set_title("Market dominance (CoinGecko)", fontsize=10)

    ax_text.set_axis_off()
    total_mcap = overview.get("total_market_cap_usd") or 0
    total_vol = overview.get("total_volume_usd") or 0
    coins = overview.get("active_cryptocurrencies") or 0
    markets = overview.get("markets") or 0
    updated = overview.get("updated_at")
    lines = [
        f"Total crypto market cap",
        f"  ${total_mcap/1e12:,.2f} T" if total_mcap >= 1e12
        else f"  ${total_mcap/1e9:,.1f} B",
        "",
        f"24h volume",
        f"  ${total_vol/1e9:,.1f} B",
        "",
        f"Active cryptocurrencies:  {coins:,}",
        f"Markets tracked:          {markets:,}",
        f"Last update:              {updated:%Y-%m-%d %H:%M}" if updated else "",
    ]
    ax_text.text(
        0.02, 0.95, "\n".join(lines),
        family="monospace", fontsize=10, va="top",
        transform=ax_text.transAxes,
    )
    fig.tight_layout()
    return fig


def build_gdelt_figure(
    query: str,
    timespan: str,
    tone_series: list[tuple[datetime.datetime, float]],
    volume_series: list[tuple[datetime.datetime, float]],
    figsize: tuple[float, float] = (11.0, 4.8),
    dpi: int = 100,
) -> Figure:
    """Two-panel chart: news tone on top, article volume on bottom.

    Tone is shaded green above 0 (positive sentiment) and red below 0
    (negative) so spikes are visible at a glance. Both panels share the
    x-axis so a sentiment crash + volume spike line up vertically.
    """
    fig = Figure(figsize=figsize, dpi=dpi)
    ax_tone = fig.add_subplot(211)
    ax_vol = fig.add_subplot(212, sharex=ax_tone)

    # ---- Top: news tone --------------------------------------------------
    if tone_series:
        ts = [t[0] for t in tone_series]
        vs = [t[1] for t in tone_series]
        ax_tone.plot(ts, vs, color="#1f77b4", linewidth=1.4)
        ax_tone.axhline(0, color="#999", linewidth=0.7, linestyle="--")
        ax_tone.fill_between(
            ts, vs, 0, where=[v > 0 for v in vs],
            alpha=0.18, color="#2ca02c", interpolate=True,
        )
        ax_tone.fill_between(
            ts, vs, 0, where=[v < 0 for v in vs],
            alpha=0.18, color="#d62728", interpolate=True,
        )
    else:
        ax_tone.text(0.5, 0.5, "no tone data", ha="center", va="center")
    ax_tone.set_title(
        f"GDELT news tone — query: \"{query}\"  ({timespan}, "
        "+ = bullish coverage, − = bearish)",
        fontsize=10,
    )
    ax_tone.set_ylabel("Avg tone")
    ax_tone.grid(True, alpha=0.3)

    # ---- Bottom: article volume -----------------------------------------
    if volume_series:
        ts = [t[0] for t in volume_series]
        vs = [t[1] for t in volume_series]
        # bar width set to the median bucket size, so daily/hourly buckets
        # both render at a sensible visual width.
        if len(ts) > 1:
            deltas = [(ts[i + 1] - ts[i]).total_seconds()
                      for i in range(len(ts) - 1)]
            median_delta = sorted(deltas)[len(deltas) // 2]
            width = median_delta / 86400.0  # matplotlib date units = days
        else:
            width = 0.02
        ax_vol.bar(ts, vs, width=width, color="#ff7f0e",
                   alpha=0.75, edgecolor="none")
    else:
        ax_vol.text(0.5, 0.5, "no volume data", ha="center", va="center")
    ax_vol.set_title(
        f"Article volume — % of all articles GDELT monitored matching the query",
        fontsize=10,
    )
    ax_vol.set_ylabel("Volume %")
    ax_vol.grid(True, alpha=0.3)

    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def build_simple_line_figure(
    title: str,
    series: Sequence[tuple[datetime.datetime, float]],
    y_label: str = "",
    figsize: tuple[float, float] = (11.0, 3.3),
    dpi: int = 100,
) -> Figure:
    """Generic single-series line chart with date range in the title."""
    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111)
    if not series:
        ax.text(0.5, 0.5, "no data", ha="center", va="center")
        ax.set_axis_off()
        return fig

    xs = [p[0] for p in series]
    ys = [p[1] for p in series]
    ax.plot(xs, ys, color="#1f77b4", linewidth=1.4)
    ax.set_ylabel(y_label)
    ax.grid(True, alpha=0.3)
    ax.set_title(
        f"{title}   |   "
        f"{xs[0].strftime('%Y-%m-%d')}  →  {xs[-1].strftime('%Y-%m-%d')}   |   "
        f"{len(series)} points",
        fontsize=10,
    )
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# PDF-friendly table figures — used by the snapshot writer for cards that
# are Treeviews (news, All-USD table, info pane) rather than Figures. They
# render the same data as a clean matplotlib table so the PDF doesn't need
# to screenshot Tk widgets.
# ---------------------------------------------------------------------------

def build_table_figure(
    title: str,
    headers: list[str],
    rows: list[list[str]],
    info_text: str = "",
    max_rows: int = 40,
    col_widths: list[float] | None = None,
    figsize: tuple[float, float] | None = None,
    dpi: int = 100,
) -> Figure:
    """Generic matplotlib table for PDF inclusion.

    `rows` may be longer than `max_rows`; extras are truncated with a note
    in the caption. `col_widths` is a list summing to 1.0 (matplotlib's
    table colWidths).
    """
    n_shown = min(len(rows), max_rows)
    height = max(3.0, 0.22 * n_shown + 1.2)
    fig = Figure(figsize=figsize or (11.0, height), dpi=dpi)
    ax = fig.add_subplot(111)
    ax.set_axis_off()

    cell_text = [list(r) for r in rows[:max_rows]]
    if cell_text:
        table = ax.table(
            cellText=cell_text,
            colLabels=headers,
            loc="upper center",
            cellLoc="left",
            colLoc="left",
            colWidths=col_widths,
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.25)
        # Highlight header row.
        for col_idx in range(len(headers)):
            cell = table[(0, col_idx)]
            cell.set_facecolor("#e6e6e6")
            cell.set_text_props(weight="bold")
    else:
        ax.text(0.5, 0.5, "(no rows)", ha="center", va="center")

    ax.set_title(title, pad=18, fontsize=11)
    footer_lines = []
    if len(rows) > max_rows:
        footer_lines.append(f"Showing first {max_rows} of {len(rows)} rows.")
    if info_text:
        footer_lines.append(info_text)
    if footer_lines:
        fig.text(
            0.5, 0.015, "   |   ".join(footer_lines),
            ha="center", fontsize=8, color="#555",
        )
    fig.tight_layout()
    return fig


def build_news_pdf_figure(items: list[dict[str, Any]]) -> Figure:
    """News feed rendered as a clean table for the snapshot PDF."""
    if items:
        ordered = sorted(items, key=lambda x: x["published_at"], reverse=True)
        newest = ordered[0]["published_at"]
        oldest = ordered[-1]["published_at"]
        info = (
            f"Newest: {newest:%Y-%m-%d %H:%M}   |   "
            f"Oldest: {oldest:%Y-%m-%d %H:%M}   |   "
            f"{len(items)} stories merged from CoinDesk RSS + r/CryptoCurrency"
        )
    else:
        ordered = []
        info = "No stories fetched."
    headers = ["When", "Source", "Headline", "Tags"]
    rows = [
        [
            it["published_at"].strftime("%Y-%m-%d %H:%M"),
            (it.get("source") or "?")[:24],
            (it.get("title") or "")[:90],
            ", ".join(it.get("categories") or [])[:30],
        ]
        for it in ordered
    ]
    return build_table_figure(
        "News Feed", headers, rows, info_text=info, max_rows=40,
        col_widths=[0.13, 0.13, 0.60, 0.14],
    )


def build_price_table_pdf_figure(rows: list[dict[str, Any]]) -> Figure:
    """All-USD ticker snapshot rendered as a clean table for the PDF."""
    headers = ["Pair", "Last", "24h %", "24h High", "24h Low", "24h $-Volume"]
    formatted = [
        [
            r["display"],
            f"{r['last']:,.6g}",
            f"{r['change_pct']:+.2f}%",
            f"{r['high24']:,.6g}",
            f"{r['low24']:,.6g}",
            f"{r['quote_vol']:,.0f}",
        ]
        for r in rows
    ]
    info = (
        "Live ticker snapshot from Kraken — values are current at fetch time, "
        "no historical depth in this card."
    )
    return build_table_figure(
        f"All USD pairs (sorted by 24h $-volume) — {len(rows)} pairs",
        headers, formatted, info_text=info, max_rows=50,
        col_widths=[0.13, 0.13, 0.10, 0.16, 0.16, 0.20],
    )


def build_catalog_pdf_figure(catalog) -> Figure:
    """Data-source catalog rendered as a clean table for the PDF."""
    headers = ["Source", "Granularity", "Historical depth", "Last fetched"]
    rows = []
    for src in catalog.values():
        last = src.last_fetched.strftime("%Y-%m-%d %H:%M:%S") \
            if src.last_fetched else "—"
        rows.append([src.name, src.granularity, src.history, last])
    info = (
        "Snapshot of every data source the dashboard is using right now. "
        "\"Last fetched\" reflects the most recent successful API call in this session."
    )
    return build_table_figure(
        "Data Sources & Cadence",
        headers, rows, info_text=info, max_rows=20,
        col_widths=[0.24, 0.18, 0.33, 0.25],
    )


# ---------------------------------------------------------------------------
# Tk-side widgets — kept here so the renderer interface is consistent.
# Importing tkinter at function call time only, so the module loads even
# if Tk is missing (e.g. headless smoke tests).
# ---------------------------------------------------------------------------

def build_news_panel(parent, items: list[dict[str, Any]]):
    """Returns a Frame containing a Treeview of news headlines."""
    import tkinter as tk
    from tkinter import ttk

    frame = ttk.Frame(parent)
    cols = ("time", "source", "title", "categories")
    headings = ("When", "Source", "Headline", "Categories")
    widths = (130, 110, 700, 170)
    tree = ttk.Treeview(frame, columns=cols, show="headings", height=10)
    for c, h, w in zip(cols, headings, widths):
        tree.heading(c, text=h)
        tree.column(c, anchor="w", width=w)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")

    item_urls: dict[str, str] = {}
    for it in items:
        when = it["published_at"].strftime("%Y-%m-%d %H:%M")
        cats = ", ".join(it.get("categories", []))[:50] or "—"
        iid = tree.insert(
            "", "end",
            values=(when, it.get("source", "?"), it.get("title", ""), cats),
        )
        item_urls[iid] = it.get("url", "")

    def _on_double_click(event):
        sel = tree.identify_row(event.y)
        url = item_urls.get(sel)
        if url:
            webbrowser.open(url)
    tree.bind("<Double-Button-1>", _on_double_click)
    return frame


def build_info_pane(parent, catalog):
    """Returns a Frame showing the data-source catalog as a Treeview."""
    from tkinter import ttk

    frame = ttk.Frame(parent)
    cols = ("name", "granularity", "history", "endpoint", "last")
    headings = ("Source", "Granularity", "Historical depth",
                "Endpoint", "Last fetched")
    widths = (190, 170, 240, 380, 140)
    tree = ttk.Treeview(frame, columns=cols, show="headings", height=8)
    for c, h, w in zip(cols, headings, widths):
        tree.heading(c, text=h)
        tree.column(c, anchor="w", width=w)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")
    _populate_info_tree(tree, catalog)
    # Expose the tree so callers can refresh it later when last_fetched changes.
    frame.tree = tree  # type: ignore[attr-defined]
    frame.refresh = lambda: _populate_info_tree(tree, catalog)  # type: ignore[attr-defined]
    return frame


def _populate_info_tree(tree, catalog) -> None:
    tree.delete(*tree.get_children())
    for src in catalog.values():
        last = src.last_fetched.strftime("%Y-%m-%d %H:%M:%S") \
            if src.last_fetched else "—"
        tree.insert(
            "", "end",
            values=(src.name, src.granularity, src.history, src.endpoint, last),
        )
