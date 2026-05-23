"""Shared helpers used by every "add a card" handler.

`spawn(dash, fetch_fn, on_success)` runs the network call on a worker
thread, then hops back to the Tk main loop to render. Errors are caught,
logged via project_logger, and surfaced through messagebox — never
silently swallowed.

`attach_card(dash, title, fig, kind)` wraps any matplotlib Figure inside
the standard LabelFrame + Remove-button pattern that all existing chart
cards use, so new card types match the look of the price charts.
"""

from __future__ import annotations

import threading
from tkinter import messagebox, ttk
from typing import Any, Callable

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from project_logger import get_logger

log = get_logger(__name__)


def spawn(dash, fetch_fn: Callable[[], Any], on_success: Callable[[Any], None]) -> None:
    """Run fetch_fn() in a background thread; call on_success on the Tk
    thread when it returns. Exceptions are logged + shown to the user."""
    def worker() -> None:
        try:
            payload = fetch_fn()
        except Exception as exc:  # noqa: BLE001
            log.exception("data-card fetch failed")
            dash.root.after(
                0,
                lambda e=exc: messagebox.showerror(
                    "Data fetch failed", f"{type(exc).__name__}: {exc}"
                ),
            )
            return
        dash.root.after(0, lambda p=payload: on_success(p))

    threading.Thread(target=worker, daemon=True).start()


def attach_card(
    dash,
    title: str,
    fig,
    kind: str = "card",
    info_text: str | None = None,
) -> dict:
    """Wrap `fig` in a LabelFrame + Remove button and pack it into the
    dashboard's scroll area.

    If `info_text` is provided, it's shown as a small grey caption at the
    bottom of the card — typically the data range / point count / source.
    Stored on the entry so the snapshot writer can include it too.
    """
    if dash.placeholder is not None:
        dash.placeholder.destroy()
        dash.placeholder = None

    frame = ttk.LabelFrame(dash.chart_holder, text=title, padding=6)
    frame.pack(side="top", fill="x", padx=8, pady=6)

    # Pack the caption FIRST so it claims the bottom row before canvas/side
    # claim the rest of the space.
    if info_text:
        caption = ttk.Label(
            frame, text=info_text, foreground="#555",
            anchor="w", padding=(4, 2, 4, 0),
        )
        caption.pack(side="bottom", fill="x")

    canvas = FigureCanvasTkAgg(fig, master=frame)
    canvas.draw()
    canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

    side = ttk.Frame(frame)
    side.pack(side="right", fill="y", padx=(6, 0))

    entry = {
        "kind": kind,
        "frame": frame,
        "fig": fig,
        "canvas": canvas,
        "display": title,
        "info_text": info_text or "",
    }
    ttk.Button(
        side, text="Remove",
        command=lambda c=entry: dash._remove_chart(c),
    ).pack(pady=2, fill="x")

    dash.added_charts.append(entry)
    log.info("attached card: %s", title)
    dash.status.set(f"added card: {title}")
    if dash._info_pane_visible:
        dash.info_pane.refresh()
    return entry
