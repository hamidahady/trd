"""Parse user-typed From/To strings into datetime objects.

Used by trd.py to convert the two toolbar Entry boxes into a time
window. Naive datetimes are returned and interpreted as local time —
which is what users almost always mean when they type "2026-01-15 09:30"
into a desktop app.
"""

from __future__ import annotations

import datetime
from typing import Optional


_ACCEPTED_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
)


def parse_datetime(text: str) -> Optional[datetime.datetime]:
    """Parse text into a datetime; return None on blank input.

    Accepted forms:
        ""                       -> None
        "2026-01-15"             -> 2026-01-15 00:00:00
        "2026-01-15 09:30"       -> 2026-01-15 09:30:00
        "2026-01-15 09:30:00"    -> 2026-01-15 09:30:00
        "2026-01-15T09:30"       -> 2026-01-15 09:30:00   (T is normalised to space)

    Raises ValueError on a non-blank value that matches none of the formats.
    """
    text = (text or "").strip()
    if not text:
        return None
    normalised = text.replace("T", " ")
    for fmt in _ACCEPTED_FORMATS:
        try:
            return datetime.datetime.strptime(normalised, fmt)
        except ValueError:
            continue
    raise ValueError(
        f"can't parse {text!r}. Use YYYY-MM-DD or YYYY-MM-DD HH:MM."
    )


def parse_window(
    from_text: str,
    to_text: str,
) -> tuple[Optional[datetime.datetime], Optional[datetime.datetime]]:
    """Parse both entries and ensure From < To when both are present.

    Raises ValueError on bad input or if start >= end.
    """
    start = parse_datetime(from_text)
    end = parse_datetime(to_text)
    if start is not None and end is not None and start >= end:
        raise ValueError("'From' must be earlier than 'To'.")
    return start, end


def to_unix(dt: Optional[datetime.datetime]) -> Optional[int]:
    """Convert a naive datetime (local time) to Unix seconds; pass through None."""
    if dt is None:
        return None
    return int(dt.timestamp())


def combine_date_hm(
    d: datetime.date,
    hour: int,
    minute: int,
) -> datetime.datetime:
    """Combine a date (e.g. from tkcalendar.DateEntry.get_date()) with
    integer hour and minute Spinbox values into a naive local datetime.
    Raises ValueError if hour/minute are out of range."""
    if not (0 <= hour <= 23):
        raise ValueError(f"hour must be 0..23, got {hour}")
    if not (0 <= minute <= 59):
        raise ValueError(f"minute must be 0..59, got {minute}")
    return datetime.datetime(d.year, d.month, d.day, hour, minute)


# ---------------------------------------------------------------------------
# Kraken-OHLC interval math — extracted from trd.py so the dashboard file
# stays small. These helpers don't depend on any UI state.
# ---------------------------------------------------------------------------

import time as _time


def format_max_history(interval_minutes: int) -> str:
    """Human-friendly depth string for Kraken's 720-candle cap at this interval."""
    seconds = 720 * interval_minutes * 60
    days = seconds / 86400
    if days < 1:
        return f"~{seconds / 3600:.0f} hours"
    if days < 30:
        return f"~{days:.0f} days"
    if days < 365:
        return f"~{days / 7:.0f} weeks"
    return f"~{days / 365:.1f} years"


def suggest_interval_for_span(
    span_seconds: float,
    interval_choices: list[tuple[str, int]],
) -> Optional[str]:
    """Smallest interval label whose 720-candle cap covers `span_seconds`."""
    for label, mins in interval_choices:
        if 720 * mins * 60 >= span_seconds:
            return label
    return None


def validate_window(
    since: Optional[int],
    until: Optional[int],
    interval: int,
    interval_choices: list[tuple[str, int]],
    interval_min_to_label: dict[int, str],
) -> Optional[str]:
    """Return an error message if the requested window can't be fetched at
    the chosen interval (Kraken caps OHLC depth at 720 candles). Returns
    None when the window is OK or when no `since` is set.
    """
    if since is None:
        return None
    now = int(_time.time())
    max_seconds = 720 * interval * 60
    if (now - since) > max_seconds:
        asked_d = (now - since) / 86400
        interval_label = interval_min_to_label.get(interval, f"{interval}m")
        suggestion = suggest_interval_for_span(now - since, interval_choices)
        msg = (
            f"Your 'From' date is {asked_d:.0f} days ago, but at "
            f"'{interval_label}' interval Kraken only exposes "
            f"{format_max_history(interval)} of OHLC history."
        )
        if suggestion:
            msg += f"\n\nTry interval = '{suggestion}' to cover this range."
        else:
            msg += (
                "\n\nEven daily/weekly intervals can't reach this far back "
                "via Kraken's OHLC endpoint."
            )
        return msg
    return None
