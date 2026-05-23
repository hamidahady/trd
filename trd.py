"""trd.py — main crypto dashboard (slim orchestrator).

Layout:
    trd.py                    (this file — bootstrap + class wiring only)
    api_info.csv              all API keys (KRAKEN_*, FRED_API_KEY, ...) — kept out of files/
    log<date>_<time>.txt      created at runtime, beside this file
    snap<date>_<time>.pdf     created when you click "Snapshot → PDF"
    files/
        project_logger.py     shared logger
        package_bootstrap.py  auto-install of missing third-party packages
        kraken_client.py      Kraken public API wrapper
        market_scan.py        USD-pair filtering and Ticker batching
        chart_builder.py      matplotlib Figure construction
        cards.py              card figure builders (gauge, donut, news, etc.)
        card_utils.py         spawn() + attach_card() helpers
        snapshot_pdf.py       window grab + multi-page PDF writer
        time_window.py        date/interval parsing & validation
        data_catalog.py       registry of every data source (info pane)
        dashboard_ui.py       Tk widget construction (build_ui, make_placeholder)
        window_ui.py          read_window, apply_window_preset, ...
        chart_actions.py      Kraken pair/chart core flow
        snapshot_action.py    on_snapshot, toggle_info_pane
        market_actions.py     Top 10 / All USD / price table
        data_handlers.py      Tier-0 data card handlers (FnG, dominance, ...)
        api_*.py              one client per data source

Run:  python trd.py
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Bootstrap third-party packages and put files/ on sys.path BEFORE importing
# anything from there.
# ---------------------------------------------------------------------------
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
FILES_DIR = PROJECT_ROOT / "files"
if not FILES_DIR.exists():
    raise FileNotFoundError(
        f"expected helper folder not found: {FILES_DIR}. "
        "Create it and place the helper modules inside."
    )
sys.path.insert(0, str(FILES_DIR))

from package_bootstrap import REQUIRED_PACKAGES, ensure_packages  # noqa: E402
ensure_packages(REQUIRED_PACKAGES)

try:
    import tkinter  # noqa: F401
except ImportError:  # pragma: no cover — depends on Python install
    sys.stderr.write(
        "[trd] tkinter is not available in this Python install. "
        "On Windows, reinstall Python from python.org with the 'tcl/tk and IDLE' option.\n"
    )
    raise

# ---------------------------------------------------------------------------
# Heavy + project imports.
# ---------------------------------------------------------------------------
import tkinter as tk  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("TkAgg")

import chart_actions  # noqa: E402
import dashboard_ui  # noqa: E402
import data_handlers  # noqa: E402
import market_actions  # noqa: E402
import snapshot_action  # noqa: E402
import window_ui  # noqa: E402
from kraken_client import KrakenClient, load_kraken_credentials  # noqa: E402
from project_logger import get_logger, log_file  # noqa: E402
from time_window import validate_window as _validate_window_fn  # noqa: E402

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Kraken candle intervals exposed in the UI.
# ---------------------------------------------------------------------------
INTERVAL_CHOICES: list[tuple[str, int]] = [
    ("1m", 1), ("5m", 5), ("15m", 15), ("30m", 30),
    ("1h", 60), ("4h", 240), ("1d", 1440), ("1w", 10080), ("15d", 21600),
]
INTERVAL_MIN_TO_LABEL: dict[int, str] = {m: label for label, m in INTERVAL_CHOICES}


# ---------------------------------------------------------------------------
# Dashboard class — methods are mostly bound from module-level functions in
# files/. Free functions like `chart_actions.on_add(dash, ...)` show up as
# `dash._on_add(...)` thanks to Python's descriptor protocol: assigning a
# function as a class attribute makes it a regular method, with `self` as
# the first arg.
# ---------------------------------------------------------------------------
class CryptoDashboard:
    # UI construction
    _build_ui         = dashboard_ui.build_ui
    _make_placeholder = dashboard_ui.make_placeholder

    # Time-window helpers
    _read_window           = window_ui.read_window
    _update_interval_hint  = window_ui.update_interval_hint
    _apply_window_preset   = window_ui.apply_window_preset
    _clear_window          = window_ui.clear_window

    # Kraken pair / chart flow
    _on_combo_typed   = chart_actions.on_combo_typed
    _load_pairs_async = chart_actions.load_pairs_async
    _on_pairs_loaded  = chart_actions.on_pairs_loaded
    _on_add           = chart_actions.on_add
    _fetch_and_render = chart_actions.fetch_and_render
    _render_chart     = chart_actions.render_chart
    _refresh_chart    = chart_actions.refresh_chart
    _remove_chart     = chart_actions.remove_chart
    _on_refresh_all   = chart_actions.on_refresh_all
    _on_clear         = chart_actions.on_clear

    # Market-scan actions
    _on_top10  = market_actions.on_top10
    _on_all_usd = market_actions.on_all_usd

    # Tier-0 data-card handlers
    _on_add_fng               = data_handlers.on_add_fng
    _on_add_dominance         = data_handlers.on_add_dominance
    _on_add_stablecoin_supply = data_handlers.on_add_stablecoin_supply
    _on_add_btc_onchain       = data_handlers.on_add_btc_onchain
    _on_add_news              = data_handlers.on_add_news
    _on_add_macro             = data_handlers.on_add_macro
    _on_add_gdelt             = data_handlers.on_add_gdelt
    _on_add_fred              = data_handlers.on_add_fred
    _on_add_binance_us_spot   = data_handlers.on_add_binance_us_spot
    _on_add_okx_derivatives   = data_handlers.on_add_okx_derivatives
    _on_add_deribit_options   = data_handlers.on_add_deribit_options

    # Snapshot + info pane
    _on_snapshot       = snapshot_action.on_snapshot
    _toggle_info_pane  = snapshot_action.toggle_info_pane

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Crypto Dashboard — Kraken")
        self.root.geometry("1240x820")

        self.creds = load_kraken_credentials()
        self.kraken = KrakenClient(self.creds)

        self.pairs_info: dict[str, dict] = {}
        self.display_to_pair: dict[str, str] = {}
        self.added_charts: list[dict] = []
        self.snapshot_images: list = []
        # Path of the snapshot PDF written in this session.
        self._snap_path: Path | None = None

        self._build_ui()
        self._load_pairs_async()
        log.info("dashboard session started — log=%s", log_file().name)

    # Thin wrapper kept in trd.py because it needs INTERVAL_CHOICES /
    # INTERVAL_MIN_TO_LABEL, which are dashboard-level constants.
    def _validate_window(
        self, since: int | None, until: int | None, interval: int,
    ) -> str | None:
        return _validate_window_fn(
            since, until, interval, INTERVAL_CHOICES, INTERVAL_MIN_TO_LABEL,
        )


def main() -> None:
    root = tk.Tk()
    CryptoDashboard(root)
    try:
        root.mainloop()
    finally:
        log.info("dashboard closed")


if __name__ == "__main__":
    main()
