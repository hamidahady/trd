"""Snapshot helpers — grab the dashboard window and write multi-page PDF.

We use matplotlib's PdfPages rather than PIL.Image.save(*.pdf) because
Pillow's PDF writer requires libjpeg for RGB images and raises
KeyError: 'JPEG' on Pillow builds without libjpeg. matplotlib ships its
own PDF backend and writes PNG-backed pages.

Windows DPI note: Pillow 9.4+ made ImageGrab.grab(bbox=...) capture in
physical pixels, but Tk's winfo_*() returns logical pixels for DPI-unaware
processes. On a high-DPI display this means a "1240×820" Tk window
actually covers e.g. 1550×1025 physical pixels — passing logical bounds
to grab() crops the right and bottom off. capture_window scales the
bbox by the empirically-measured screen scale to avoid this.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from PIL import Image, ImageGrab

from project_logger import get_logger

if TYPE_CHECKING:  # avoid importing Tk at module load
    import tkinter as tk

log = get_logger(__name__)

_screen_scale: float | None = None


def _detect_screen_scale(root: "tk.Tk") -> float:
    """Return physical-pixels-per-logical-pixel for the primary screen.

    On non-Windows platforms (where Pillow's ImageGrab tends to agree
    with Tk's coordinates already) returns 1.0. On Windows, snaps a
    full-screen grab once, compares its width to Tk's reported screen
    width, caches and returns the ratio.
    """
    global _screen_scale
    if _screen_scale is not None:
        return _screen_scale
    if sys.platform != "win32":
        _screen_scale = 1.0
        return _screen_scale
    try:
        full = ImageGrab.grab()
        logical_w = root.winfo_screenwidth()
        _screen_scale = (full.width / logical_w) if logical_w else 1.0
    except Exception:  # noqa: BLE001
        log.exception("DPI scale probe failed; assuming 1.0")
        _screen_scale = 1.0
    log.info(
        "screen scale detected: %.3f  (physical=%s logical=%s)",
        _screen_scale,
        "unknown" if _screen_scale == 1.0 and sys.platform != "win32" else "see above",
        root.winfo_screenwidth(),
    )
    return _screen_scale


def capture_window(root: "tk.Tk") -> Image.Image:
    """Grab the area of the screen covered by the Tk root window.

    Scales the bbox by the OS DPI factor so the whole window is captured
    on high-DPI displays where Pillow's grab() works in physical pixels
    while Tk reports logical pixels.
    """
    root.update_idletasks()
    x = root.winfo_rootx()
    y = root.winfo_rooty()
    w = root.winfo_width()
    h = root.winfo_height()
    scale = _detect_screen_scale(root)
    bbox = (
        int(round(x * scale)),
        int(round(y * scale)),
        int(round((x + w) * scale)),
        int(round((y + h) * scale)),
    )
    log.debug("capture_window: logical=(%d,%d %dx%d) scale=%.3f bbox=%s",
              x, y, w, h, scale, bbox)
    return ImageGrab.grab(bbox=bbox).convert("RGB")


def write_snapshots(
    images: list[Image.Image],
    pdf_path: Path,
    card_figures: list[Figure] | None = None,
    dpi: int = 100,
) -> None:
    """Write the snapshot PDF.

    The pages, in order, are:
      1. one page per element of `images` (the window screenshots
         accumulated across snapshot clicks in this session),
      2. one page per matplotlib Figure in `card_figures` — typically
         every visible card on the dashboard at the moment of the click.

    Card figures embed the actual chart/table data at native vector
    resolution, so the PDF is much more useful than re-screenshotting Tk.
    """
    with PdfPages(pdf_path) as pdf:
        for img in images:
            w_px, h_px = img.size
            fig = Figure(figsize=(w_px / dpi, h_px / dpi), dpi=dpi)
            ax = fig.add_axes((0, 0, 1, 1))
            ax.imshow(np.asarray(img))
            ax.set_axis_off()
            pdf.savefig(fig)
        for card_fig in card_figures or []:
            pdf.savefig(card_fig)
