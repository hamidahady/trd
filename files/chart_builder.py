"""Build a matplotlib Figure from Kraken OHLC data.

Returns a Figure that the Tk side wraps in a FigureCanvasTkAgg. Keeping
this Tk-free means the same builder can also write straight to a file
(e.g. for a future headless report generator).
"""

from __future__ import annotations

import datetime
from typing import Sequence

from matplotlib.figure import Figure


def build_price_figure(
    display: str,
    interval_label: str,
    ohlc_series: Sequence[Sequence],
    figsize: tuple[float, float] = (11.0, 3.3),
    dpi: int = 100,
) -> Figure:
    """Build a price chart from Kraken's raw OHLC list.

    Each row is [time, open, high, low, close, vwap, volume, count].
    `interval_label` is the human label ("1m"/"1h"/"1d"/...), used in
    the title so the user does not see internal minute counts like
    "10080m" for weekly candles.
    """
    times = [datetime.datetime.fromtimestamp(row[0]) for row in ohlc_series]
    closes = [float(row[4]) for row in ohlc_series]
    highs = [float(row[2]) for row in ohlc_series]
    lows = [float(row[3]) for row in ohlc_series]

    if times:
        first = times[0].strftime("%Y-%m-%d %H:%M")
        last = times[-1].strftime("%Y-%m-%d %H:%M")
        range_str = f"{first}  →  {last}"
    else:
        range_str = "no data in window"

    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111)
    ax.plot(times, closes, label="Close", linewidth=1.6, color="#1f77b4")
    ax.fill_between(times, lows, highs, alpha=0.15, color="#1f77b4",
                    label="High–Low range")
    ax.set_title(
        f"{display}   |   {interval_label} candles   |   "
        f"{range_str}   |   {len(ohlc_series)} bars",
        fontsize=10,
    )
    ax.set_ylabel("Price")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left", fontsize=8)
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig
