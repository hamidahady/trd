"""All Tk widget construction for CryptoDashboard.

build_ui(dash) sets ~25 attributes on the dashboard (combo, scroll, status,
info_pane, ...). make_placeholder(dash) returns the empty-state Label. Both
functions are bound to CryptoDashboard as methods via class-attribute
assignment in trd.py — i.e. `_build_ui = build_ui`.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from tkinter import ttk

import api_yfinance
import cards
from data_catalog import CATALOG
from project_logger import get_logger, log_file

# The dashboard's INTERVAL_CHOICES constants live in trd.py. They are
# imported lazily inside build_ui to avoid a circular import at module load.

log = get_logger(__name__)


def build_ui(dash) -> None:
    # Pulled here lazily because trd.py imports this module at top level.
    from trd import INTERVAL_CHOICES
    from tkcalendar import DateEntry

    # ----------------------------------- Row 1: coin + interval + actions
    top = ttk.Frame(dash.root, padding=8)
    top.pack(side="top", fill="x")

    ttk.Label(top, text="Cryptocurrency:").pack(side="left")
    dash.search_var = tk.StringVar()
    dash.combo = ttk.Combobox(top, textvariable=dash.search_var,
                              width=38, state="normal")
    dash.combo.pack(side="left", padx=4)
    dash.combo.bind("<KeyRelease>", dash._on_combo_typed)
    dash.combo.bind(
        "<<ComboboxSelected>>",
        lambda _e: log.info("selected %r", dash.search_var.get()),
    )

    ttk.Label(top, text="Interval:").pack(side="left", padx=(12, 2))
    dash.interval_combo = ttk.Combobox(
        top, values=[label for label, _ in INTERVAL_CHOICES],
        width=5, state="readonly",
    )
    dash.interval_combo.set("1h")
    dash.interval_combo.pack(side="left")
    dash.interval_map = dict(INTERVAL_CHOICES)
    dash.interval_combo.bind(
        "<<ComboboxSelected>>", lambda _e: dash._update_interval_hint()
    )

    ttk.Button(top, text="Add to Dashboard",
               command=dash._on_add).pack(side="left", padx=8)
    ttk.Button(top, text="Add Top 10",
               command=dash._on_top10).pack(side="left", padx=4)
    ttk.Button(top, text="Show All USD",
               command=dash._on_all_usd).pack(side="left", padx=4)
    ttk.Button(top, text="Refresh All",
               command=dash._on_refresh_all).pack(side="left", padx=4)
    ttk.Button(top, text="Clear",
               command=dash._on_clear).pack(side="left", padx=4)
    ttk.Button(top, text="Snapshot → PDF",
               command=dash._on_snapshot).pack(side="right", padx=4)

    # ----------------------------------- Row 2: time-window pickers + hint
    top2 = ttk.Frame(dash.root, padding=(8, 0, 8, 6))
    top2.pack(side="top", fill="x")

    dash.window_enabled = tk.BooleanVar(value=False)
    ttk.Checkbutton(top2, text="Use time window",
                    variable=dash.window_enabled).pack(side="left")

    today = datetime.date.today()
    a_week_ago = today - datetime.timedelta(days=7)

    ttk.Label(top2, text="  From:").pack(side="left")
    dash.from_date = DateEntry(
        top2, width=11, date_pattern="yyyy-mm-dd",
        background="#1f77b4", foreground="white", borderwidth=2,
    )
    dash.from_date.set_date(a_week_ago)
    dash.from_date.pack(side="left", padx=2)
    dash.from_hour = tk.IntVar(value=0)
    dash.from_min = tk.IntVar(value=0)
    ttk.Spinbox(top2, from_=0, to=23, textvariable=dash.from_hour,
                width=3, format="%02.0f", wrap=True).pack(side="left")
    ttk.Label(top2, text=":").pack(side="left")
    ttk.Spinbox(top2, from_=0, to=59, textvariable=dash.from_min,
                width=3, format="%02.0f", wrap=True).pack(side="left")

    ttk.Label(top2, text="  To:").pack(side="left")
    dash.to_date = DateEntry(
        top2, width=11, date_pattern="yyyy-mm-dd",
        background="#1f77b4", foreground="white", borderwidth=2,
    )
    dash.to_date.set_date(today)
    dash.to_date.pack(side="left", padx=2)
    dash.to_hour = tk.IntVar(value=23)
    dash.to_min = tk.IntVar(value=59)
    ttk.Spinbox(top2, from_=0, to=23, textvariable=dash.to_hour,
                width=3, format="%02.0f", wrap=True).pack(side="left")
    ttk.Label(top2, text=":").pack(side="left")
    ttk.Spinbox(top2, from_=0, to=59, textvariable=dash.to_min,
                width=3, format="%02.0f", wrap=True).pack(side="left")

    ttk.Button(top2, text="Last 24h",
               command=lambda: dash._apply_window_preset(days=1)
               ).pack(side="left", padx=(10, 2))
    ttk.Button(top2, text="Last 7d",
               command=lambda: dash._apply_window_preset(days=7)
               ).pack(side="left", padx=2)
    ttk.Button(top2, text="Last 30d",
               command=lambda: dash._apply_window_preset(days=30)
               ).pack(side="left", padx=2)
    ttk.Button(top2, text="Disable window",
               command=dash._clear_window).pack(side="left", padx=2)

    dash.interval_hint = ttk.Label(top2, text="", foreground="#5a5a5a")
    dash.interval_hint.pack(side="left", padx=(12, 0))
    dash._update_interval_hint()

    # ----------------------------------- Row 3: market data / macro buttons
    top3 = ttk.Frame(dash.root, padding=(8, 0, 8, 6))
    top3.pack(side="top", fill="x")
    ttk.Label(top3, text="Market data:",
              foreground="#444").pack(side="left", padx=(0, 6))
    ttk.Button(top3, text="Fear & Greed",
               command=dash._on_add_fng).pack(side="left", padx=2)
    ttk.Button(top3, text="BTC Dominance",
               command=dash._on_add_dominance).pack(side="left", padx=2)
    ttk.Button(top3, text="Stablecoin Supply",
               command=dash._on_add_stablecoin_supply).pack(side="left", padx=2)
    ttk.Button(top3, text="BTC On-chain Pack",
               command=dash._on_add_btc_onchain).pack(side="left", padx=2)
    ttk.Button(top3, text="FRED Macro Pack",
               command=dash._on_add_fred).pack(side="left", padx=2)
    ttk.Button(top3, text="News Feed",
               command=dash._on_add_news).pack(side="left", padx=2)

    ttk.Label(top3, text="   |   Macro:",
              foreground="#444").pack(side="left", padx=(8, 4))
    dash.macro_var = tk.StringVar()
    macro_combo = ttk.Combobox(
        top3, textvariable=dash.macro_var, width=12, state="readonly",
        values=[label for label, _sym, _desc in api_yfinance.MACRO_SYMBOLS],
    )
    macro_combo.pack(side="left", padx=2)
    macro_combo.set("DXY")
    ttk.Button(top3, text="Add Macro",
               command=dash._on_add_macro).pack(side="left", padx=2)

    ttk.Button(top3, text="Data Sources ▼",
               command=dash._toggle_info_pane).pack(side="right", padx=2)

    # ----------------------------------- Row 4: GDELT free-form news query
    import api_gdelt
    top4 = ttk.Frame(dash.root, padding=(8, 0, 8, 6))
    top4.pack(side="top", fill="x")
    ttk.Label(top4, text="GDELT news:",
              foreground="#444").pack(side="left", padx=(0, 6))
    ttk.Label(top4, text="query").pack(side="left")
    dash.gdelt_query_var = tk.StringVar(value="bitcoin")
    ttk.Entry(top4, textvariable=dash.gdelt_query_var,
              width=40).pack(side="left", padx=4)
    ttk.Label(top4, text="timespan").pack(side="left", padx=(8, 2))
    dash.gdelt_timespan_var = tk.StringVar(value="7d")
    ttk.Combobox(top4, textvariable=dash.gdelt_timespan_var,
                 values=api_gdelt.VALID_TIMESPANS,
                 width=5, state="readonly").pack(side="left")
    ttk.Button(top4, text="Add GDELT",
               command=dash._on_add_gdelt).pack(side="left", padx=6)
    ttk.Label(
        top4,
        text="(any keyword, phrases, boolean ops; sources=80k+ outlets in 65+ languages)",
        foreground="#888",
    ).pack(side="left", padx=(8, 0))

    # ----------------------------------- Row 5: Binance.US spot
    import api_binance_us
    top5 = ttk.Frame(dash.root, padding=(8, 0, 8, 6))
    top5.pack(side="top", fill="x")
    ttk.Label(top5, text="Binance.US:",
              foreground="#444").pack(side="left", padx=(0, 6))
    ttk.Label(top5, text="symbol").pack(side="left")
    dash.binance_us_symbol_var = tk.StringVar(value="BTCUSDT")
    ttk.Entry(top5, textvariable=dash.binance_us_symbol_var,
              width=12).pack(side="left", padx=4)
    ttk.Label(top5, text="interval").pack(side="left", padx=(8, 2))
    dash.binance_us_interval_var = tk.StringVar(value="1d")
    ttk.Combobox(
        top5, textvariable=dash.binance_us_interval_var,
        values=[v for _label, v in api_binance_us.INTERVAL_CHOICES],
        width=4, state="readonly",
    ).pack(side="left")
    ttk.Button(top5, text="Add Binance.US Spot",
               command=dash._on_add_binance_us_spot).pack(side="left", padx=6)
    ttk.Label(top5, text="(uses BINANCE_API_KEY for higher rate limits)",
              foreground="#888").pack(side="left", padx=(8, 0))

    # ----------------------------------- Row 6: OKX derivatives + Deribit options
    top6 = ttk.Frame(dash.root, padding=(8, 0, 8, 6))
    top6.pack(side="top", fill="x")
    ttk.Label(top6, text="OKX:",
              foreground="#444").pack(side="left", padx=(0, 6))
    ttk.Label(top6, text="ccy").pack(side="left")
    dash.okx_ccy_var = tk.StringVar(value="BTC")
    ttk.Entry(top6, textvariable=dash.okx_ccy_var,
              width=6).pack(side="left", padx=4)
    ttk.Label(top6, text="period").pack(side="left", padx=(6, 2))
    dash.okx_period_var = tk.StringVar(value="1H")
    ttk.Combobox(
        top6, textvariable=dash.okx_period_var,
        values=["5m", "15m", "30m", "1H", "2H", "4H", "8H", "12H", "1D"],
        width=4, state="readonly",
    ).pack(side="left")
    ttk.Button(top6, text="Add OKX Derivatives Pack",
               command=dash._on_add_okx_derivatives).pack(side="left", padx=6)

    ttk.Label(top6, text="   |   Deribit:",
              foreground="#444").pack(side="left", padx=(10, 4))
    ttk.Label(top6, text="ccy").pack(side="left")
    dash.deribit_ccy_var = tk.StringVar(value="BTC")
    ttk.Combobox(
        top6, textvariable=dash.deribit_ccy_var,
        values=["BTC", "ETH"], width=5, state="readonly",
    ).pack(side="left", padx=4)
    ttk.Label(top6, text="DVOL days").pack(side="left", padx=(6, 2))
    dash.deribit_days_var = tk.StringVar(value="30")
    ttk.Combobox(
        top6, textvariable=dash.deribit_days_var,
        values=["7", "14", "30", "60", "90"], width=4, state="readonly",
    ).pack(side="left")
    ttk.Button(top6, text="Add Deribit Options Pack",
               command=dash._on_add_deribit_options).pack(side="left", padx=6)

    # ----------------------------------- Status bar + info pane (bottom)
    dash.status = tk.StringVar(value=f"logging → {log_file().name}")
    ttk.Label(dash.root, textvariable=dash.status,
              relief="sunken", anchor="w").pack(side="bottom", fill="x")

    dash.info_pane_holder = ttk.LabelFrame(
        dash.root,
        text="Data Sources & Cadence  (double-click news rows to open)",
        padding=6,
    )
    dash.info_pane = cards.build_info_pane(dash.info_pane_holder, CATALOG)
    dash.info_pane.pack(fill="both", expand=True)
    dash._info_pane_visible = False

    # ----------------------------------- Scrollable chart area (centre)
    outer = ttk.Frame(dash.root)
    outer.pack(side="top", fill="both", expand=True)
    dash.scroll = tk.Canvas(outer, highlightthickness=0, background="#f4f4f4")
    vsb = ttk.Scrollbar(outer, orient="vertical", command=dash.scroll.yview)
    dash.scroll.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    dash.scroll.pack(side="left", fill="both", expand=True)

    dash.chart_holder = ttk.Frame(dash.scroll)
    dash.chart_holder_id = dash.scroll.create_window(
        (0, 0), window=dash.chart_holder, anchor="nw",
    )
    dash.chart_holder.bind(
        "<Configure>",
        lambda _e: dash.scroll.configure(scrollregion=dash.scroll.bbox("all")),
    )
    dash.scroll.bind(
        "<Configure>",
        lambda e: dash.scroll.itemconfigure(dash.chart_holder_id, width=e.width),
    )
    dash.scroll.bind_all(
        "<MouseWheel>",
        lambda e: dash.scroll.yview_scroll(int(-1 * (e.delta / 120)), "units"),
    )

    dash.placeholder = make_placeholder(dash)


def make_placeholder(dash) -> ttk.Label:
    lbl = ttk.Label(
        dash.chart_holder,
        text="Pick a coin from the dropdown and click 'Add to Dashboard'.",
        padding=40, anchor="center", justify="center", foreground="#666",
    )
    lbl.pack(fill="x")
    return lbl
