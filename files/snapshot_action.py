"""Snapshot click handler + info-pane toggle.

on_snapshot(dash) — captures the window, walks added_charts for figures,
embeds them in a freshly-stamped PDF, and rolls the previous session file.

toggle_info_pane(dash) — show/hide the "Data Sources & Cadence" pane.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from tkinter import messagebox

import cards
from data_catalog import CATALOG
from project_logger import get_logger
from snapshot_pdf import capture_window, write_snapshots

log = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def on_snapshot(dash) -> None:
    try:
        img = capture_window(dash.root)
        dash.snapshot_images.append(img)
        # Stamp with the current click time so the filename reflects the
        # latest snapshot, not the session-start time.
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        new_path = PROJECT_ROOT / f"snap{stamp}.pdf"

        # Embed every visible card in the PDF.
        card_figures = []
        for entry in dash.added_charts:
            fig = entry.get("fig") or entry.get("pdf_figure")
            if fig is not None:
                card_figures.append(fig)
        if dash._info_pane_visible:
            card_figures.append(cards.build_catalog_pdf_figure(CATALOG))

        write_snapshots(dash.snapshot_images, new_path,
                        card_figures=card_figures)

        # Delete the previous session PDF — accumulated pages were
        # re-written under the new name.
        prev = dash._snap_path
        if prev is not None and prev != new_path and prev.exists():
            try:
                prev.unlink()
            except OSError as exc:
                log.warning("could not delete previous snapshot %s: %s",
                            prev.name, exc)
        dash._snap_path = new_path

        n_clicks = len(dash.snapshot_images)
        total_pages = n_clicks + len(card_figures)
        log.info(
            "snapshot saved — %d window screenshot(s) + %d card page(s) "
            "= %d pages → %s",
            n_clicks, len(card_figures), total_pages, new_path.name,
        )
        dash.status.set(
            f"snapshot: {total_pages} pages "
            f"({n_clicks} window + {len(card_figures)} cards) → {new_path.name}"
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("snapshot failed")
        messagebox.showerror("Snapshot", f"Failed:\n{exc}")


def toggle_info_pane(dash) -> None:
    if dash._info_pane_visible:
        dash.info_pane_holder.pack_forget()
        dash._info_pane_visible = False
        log.info("info pane hidden")
    else:
        dash.info_pane.refresh()
        dash.info_pane_holder.pack(side="bottom", fill="x", before=None)
        dash._info_pane_visible = True
        log.info("info pane shown")
