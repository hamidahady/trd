"""Time-window UI helpers.

read_window, update_interval_hint, apply_window_preset, clear_window — each
takes the dashboard as its first argument and is bound onto CryptoDashboard
as a method in trd.py.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from tkinter import messagebox

from project_logger import get_logger
from time_window import combine_date_hm, format_max_history, to_unix

log = get_logger(__name__)


def read_window(dash) -> tuple[int | None, int | None] | None:
    """Returns (since_unix, until_unix) when 'Use time window' is on,
    otherwise (None, None). Returns None on a validation error after
    showing the user a message box."""
    if not dash.window_enabled.get():
        return (None, None)
    try:
        start = combine_date_hm(
            dash.from_date.get_date(),
            int(dash.from_hour.get()),
            int(dash.from_min.get()),
        )
        end = combine_date_hm(
            dash.to_date.get_date(),
            int(dash.to_hour.get()),
            int(dash.to_min.get()),
        )
    except (ValueError, tk.TclError) as exc:
        messagebox.showerror("Time window", str(exc))
        return None
    if start >= end:
        messagebox.showerror("Time window", "'From' must be earlier than 'To'.")
        return None
    return to_unix(start), to_unix(end)


def update_interval_hint(dash) -> None:
    """Refresh the row-2 hint with the current interval's max history."""
    label = dash.interval_combo.get()
    mins = dash.interval_map.get(label, 60)
    depth = format_max_history(mins)
    dash.interval_hint.config(
        text=f"ⓘ max history at {label}: {depth}  "
             f"(Kraken caps each pair at 720 candles)"
    )


def apply_window_preset(dash, days: int) -> None:
    """Fill in From/To from <days> ago → now, and enable the window."""
    now = datetime.datetime.now().replace(second=0, microsecond=0)
    start = now - datetime.timedelta(days=days)
    dash.from_date.set_date(start.date())
    dash.from_hour.set(start.hour)
    dash.from_min.set(start.minute)
    dash.to_date.set_date(now.date())
    dash.to_hour.set(now.hour)
    dash.to_min.set(now.minute)
    dash.window_enabled.set(True)
    log.info("time-window preset applied: last %d day(s)", days)
    dash.status.set(f"time window set: last {days} day(s)")


def clear_window(dash) -> None:
    dash.window_enabled.set(False)
    log.info("time window disabled")
    dash.status.set("time window disabled")
