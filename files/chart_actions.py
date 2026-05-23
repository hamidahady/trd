"""Kraken pair/chart core flow.

Everything from "load the dropdown" through "render an OHLC chart with the
data-range caption". Each function takes the dashboard as its first arg
and is bound onto CryptoDashboard as a method in trd.py.
"""

from __future__ import annotations

import datetime
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import market_actions
from chart_builder import build_price_figure
from data_catalog import mark_fetched
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from project_logger import get_logger

log = get_logger(__name__)


# ----------------------------------------------------------------- dropdown
def on_combo_typed(dash, event: tk.Event) -> None:
    if not dash.display_to_pair or event.keysym in ("Up", "Down", "Return", "Tab"):
        return
    typed = dash.search_var.get().lower().strip()
    if not typed:
        dash.combo["values"] = list(dash.display_to_pair.keys())[:300]
        return
    filtered = [k for k in dash.display_to_pair if typed in k.lower()]
    dash.combo["values"] = filtered[:300]


def load_pairs_async(dash) -> None:
    dash.status.set("loading Kraken asset pairs…")

    def worker() -> None:
        try:
            pairs = dash.kraken.asset_pairs()
        except Exception as exc:  # noqa: BLE001
            log.exception("failed to load asset pairs")
            dash.root.after(0, lambda: dash.status.set(f"failed: {exc}"))
            dash.root.after(0, lambda: messagebox.showerror(
                "Kraken", f"Failed to load pairs:\n{exc}"))
            return

        items: dict[str, str] = {}
        for code, info in pairs.items():
            wsname = info.get("wsname") or \
                     f"{info.get('base', '?')}/{info.get('quote', '?')}"
            items[wsname] = code

        def sort_key(name: str) -> tuple[int, str]:
            quote = pairs[items[name]].get("quote", "")
            rank = 0 if "USD" in quote else (1 if "EUR" in quote else 2)
            return (rank, name)

        ordered = {name: items[name] for name in sorted(items, key=sort_key)}
        dash.pairs_info = pairs
        dash.display_to_pair = ordered
        dash.root.after(0, lambda: on_pairs_loaded(dash))

    threading.Thread(target=worker, daemon=True).start()


def on_pairs_loaded(dash) -> None:
    keys = list(dash.display_to_pair.keys())
    dash.combo["values"] = keys[:300]
    log.info("dropdown populated with %d pairs", len(keys))
    dash.status.set(f"{len(keys)} cryptocurrencies available — pick one")


# ----------------------------------------------------------------- add / fetch
def on_add(dash) -> None:
    display = dash.search_var.get().strip()
    if not display:
        messagebox.showinfo("Select", "Choose a cryptocurrency first")
        return
    if display not in dash.display_to_pair:
        for k in dash.display_to_pair:
            if k.lower() == display.lower():
                display = k
                break
        else:
            messagebox.showwarning("Not found",
                                   f"'{display}' is not in the list")
            return
    window = dash._read_window()
    if window is None:
        return
    since, until = window
    pair = dash.display_to_pair[display]
    interval = dash.interval_map.get(dash.interval_combo.get(), 60)
    fetch_and_render(dash, display, pair, interval, since=since, until=until)


def fetch_and_render(
    dash,
    display: str,
    pair: str,
    interval: int,
    since: int | None = None,
    until: int | None = None,
) -> None:
    # Reject windows that exceed Kraken's per-interval history depth
    # BEFORE making any API call — otherwise Kraken silently truncates.
    problem = dash._validate_window(since, until, interval)
    if problem is not None:
        log.warning("window rejected for %s: %s",
                    display, problem.replace("\n", " "))
        dash.status.set("window too wide for selected interval")
        messagebox.showwarning("Window too wide", problem)
        return

    win = ""
    if since or until:
        win = f" window={since}..{until}"
    dash.status.set(f"fetching {display}…")
    log.info("fetch start: %s (%s) interval=%dm%s", display, pair, interval, win)

    def worker() -> None:
        try:
            series = dash.kraken.ohlc_window(
                pair, interval=interval, since=since, until=until,
            )
            mark_fetched("kraken_ohlc")
            if not series:
                raise RuntimeError(
                    "No candles in the requested window. "
                    "Try a wider window or different interval."
                )
            # If the user asked for an older 'From' than Kraken can serve
            # for this pair (because the pair was listed later), surface it
            # every time — repeated occurrences are real warnings.
            if since is not None:
                first_ts = int(series[0][0])
                slack = interval * 60 * 2
                if first_ts - since > slack:
                    req_dt = datetime.datetime.fromtimestamp(since)
                    act_dt = datetime.datetime.fromtimestamp(first_ts)
                    gap_days = (act_dt.date() - req_dt.date()).days
                    msg = (
                        f"Kraken's earliest {display} data is "
                        f"{act_dt.strftime('%Y-%m-%d')}.\n\n"
                        f"You asked for {req_dt.strftime('%Y-%m-%d')} "
                        f"({gap_days} days earlier) — that pair simply "
                        f"wasn't listed on Kraken back then, so no older "
                        f"history exists on this exchange."
                    )
                    log.warning(
                        "listing-date truncation: %s requested=%s actual_first=%s",
                        display, req_dt.isoformat(), act_dt.isoformat(),
                    )
                    dash.root.after(
                        0,
                        lambda m=msg: messagebox.showwarning(
                            "Older data not on Kraken", m),
                    )
            ticker = dash.kraken.ticker(pair)
            last_price = float(next(iter(ticker.values()))["c"][0])
        except Exception as exc:  # noqa: BLE001
            log.exception("fetch failed for %s", pair)
            dash.root.after(0, lambda: dash.status.set(f"failed: {exc}"))
            dash.root.after(0, lambda: messagebox.showerror(
                "Fetch error", f"Failed to fetch {display}:\n{exc}"))
            return
        dash.root.after(
            0,
            lambda: render_chart(dash, display, pair, interval, series, last_price),
        )

    threading.Thread(target=worker, daemon=True).start()


# ----------------------------------------------------------------- render
def render_chart(dash, display, pair, interval, series, last_price) -> None:
    # Lazily import to keep this module independent of trd.py at load time.
    from trd import INTERVAL_MIN_TO_LABEL

    if dash.placeholder is not None:
        dash.placeholder.destroy()
        dash.placeholder = None

    interval_label = INTERVAL_MIN_TO_LABEL.get(interval, f"{interval}m")

    if series:
        first_dt = datetime.datetime.fromtimestamp(int(series[0][0]))
        last_dt = datetime.datetime.fromtimestamp(int(series[-1][0]))
        range_str = (
            f"{first_dt.strftime('%Y-%m-%d %H:%M')} "
            f"→ {last_dt.strftime('%Y-%m-%d %H:%M')}"
        )
    else:
        range_str = "no data"

    frame = ttk.LabelFrame(
        dash.chart_holder,
        text=(
            f"{display}   |   {interval_label}   |   "
            f"last {last_price:,.6g}   |   {len(series)} bars   |   {range_str}"
        ),
        padding=6,
    )
    frame.pack(side="top", fill="x", padx=8, pady=6)

    info_text = (
        f"Data range: {range_str}   |   "
        f"{len(series)} {interval_label} candles   |   "
        f"source: Kraken OHLC ({pair})  ·  granularity: {interval_label}  ·  "
        f"last price: {last_price:,.6g}"
    )
    caption = ttk.Label(
        frame, text=info_text, foreground="#555",
        anchor="w", padding=(4, 2, 4, 0),
    )
    caption.pack(side="bottom", fill="x")

    fig = build_price_figure(display, interval_label, series)
    canvas = FigureCanvasTkAgg(fig, master=frame)
    canvas.draw()
    canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

    side = ttk.Frame(frame)
    side.pack(side="right", fill="y", padx=(6, 0))
    entry = {
        "kind": "chart", "frame": frame, "fig": fig, "canvas": canvas,
        "pair": pair, "display": display, "interval": interval,
        "last_price": last_price, "info_text": info_text,
    }
    ttk.Button(side, text="Refresh",
               command=lambda c=entry: dash._refresh_chart(c)
               ).pack(pady=2, fill="x")
    ttk.Button(side, text="Remove",
               command=lambda c=entry: dash._remove_chart(c)
               ).pack(pady=2, fill="x")

    dash.added_charts.append(entry)
    log.info(
        "rendered chart: %s last=%s bars=%d range=%s",
        display, last_price, len(series), range_str,
    )
    dash.status.set(
        f"added {display} ({interval_label}, {len(series)} bars, "
        f"{range_str}) — last {last_price:g}"
    )


# ----------------------------------------------------------------- refresh / remove
def refresh_chart(dash, entry: dict) -> None:
    if entry.get("kind") == "table":
        log.info("refresh: all-USD table")
        remove_chart(dash, entry)
        market_actions.on_all_usd(dash)
        return
    log.info("refresh: %s", entry["display"])
    remove_chart(dash, entry)
    window = dash._read_window()
    since, until = (None, None) if window is None else window
    fetch_and_render(
        dash, entry["display"], entry["pair"], entry["interval"],
        since=since, until=until,
    )


def remove_chart(dash, entry: dict) -> None:
    log.info("remove: %s", entry.get("display") or entry.get("kind", "?"))
    entry["frame"].destroy()
    try:
        dash.added_charts.remove(entry)
    except ValueError:
        pass
    if not dash.added_charts and dash.placeholder is None:
        dash.placeholder = dash._make_placeholder()


def on_refresh_all(dash) -> None:
    log.info("refresh all (%d items)", len(dash.added_charts))
    for entry in list(dash.added_charts):
        refresh_chart(dash, entry)


def on_clear(dash) -> None:
    log.info("clear all (%d items)", len(dash.added_charts))
    for entry in list(dash.added_charts):
        remove_chart(dash, entry)
