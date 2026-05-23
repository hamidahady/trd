"""Shared logging setup for the ai_trade project.

This module lives in `files/` (the import folder) but writes its log file
into the parent directory — the same folder as `trd.py` — so logs sit
right next to the dashboard, as requested.

Importing get_logger() from any script in this project will:
  * Open (or reuse) a per-session log file named log<YYYYMMDD>_<HHMMSS>.txt
    in the project root (the parent of this `files/` folder).
  * Return a configured logger that writes both to the file and to stderr.

All scripts in the project should call get_logger(__name__) at module top
so every action that happens during a run lands in the same log file.
"""

from __future__ import annotations

import datetime
import logging
import os
import sys
from pathlib import Path

# This file lives in <project_root>/files/, so the project root is parent.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

_SESSION_STAMP = os.environ.get("AI_TRADE_SESSION_STAMP")
if not _SESSION_STAMP:
    _SESSION_STAMP = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    os.environ["AI_TRADE_SESSION_STAMP"] = _SESSION_STAMP

LOG_FILE = PROJECT_ROOT / f"log{_SESSION_STAMP}.txt"

_ROOT_NAME = "ai_trade"
_configured = False


def _configure_root() -> None:
    global _configured
    if _configured:
        return
    root = logging.getLogger(_ROOT_NAME)
    root.setLevel(logging.DEBUG)
    root.propagate = False

    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    sh = logging.StreamHandler(sys.stderr)
    sh.setLevel(logging.INFO)
    sh.setFormatter(fmt)
    root.addHandler(sh)

    root.info(
        "logging initialised — session=%s file=%s", _SESSION_STAMP, LOG_FILE.name
    )
    # Funnel uncaught exceptions into the log as well.
    sys.excepthook = lambda et, ev, tb: root.error(
        "uncaught exception", exc_info=(et, ev, tb)
    )
    _configured = True


def get_logger(name: str | None = None) -> logging.Logger:
    _configure_root()
    if not name or name == "__main__":
        return logging.getLogger(_ROOT_NAME)
    return logging.getLogger(f"{_ROOT_NAME}.{name}")


def session_stamp() -> str:
    """Stamp shared by all loggers/snapshots for the current run."""
    return _SESSION_STAMP


def log_file() -> Path:
    return LOG_FILE


def project_root() -> Path:
    return PROJECT_ROOT
