"""Auto-install of third-party Python packages required by trd.py.

This module deliberately uses only the standard library so it is safe to
import before any of the heavy deps it manages have been installed.

Usage from trd.py:

    from package_bootstrap import REQUIRED_PACKAGES, ensure_packages
    ensure_packages(REQUIRED_PACKAGES)
    # Now safe to import requests / matplotlib / PIL / ...
"""

from __future__ import annotations

import importlib
import importlib.util
import subprocess
import sys


# (import-name, pip-name). tkinter is stdlib on Windows Python — not listed.
REQUIRED_PACKAGES: list[tuple[str, str]] = [
    ("requests", "requests"),
    ("matplotlib", "matplotlib"),
    ("PIL", "Pillow"),
    ("tkcalendar", "tkcalendar"),
    ("yfinance", "yfinance"),
]


def ensure_packages(packages: list[tuple[str, str]]) -> None:
    """Install any missing packages via `pip install`, then verify.

    Uses importlib.util.find_spec rather than import_module: it only checks
    whether the package is locatable without executing its __init__.py.
    Some packages (matplotlib) partially-initialise and leave a broken
    module in sys.modules when their own deps (Pillow) are missing — a
    plain import_module would then make any later re-verify pass crash.
    """
    missing: list[str] = [
        pip_name
        for import_name, pip_name in packages
        if importlib.util.find_spec(import_name) is None
    ]

    if not missing:
        return

    print(f"[trd] installing missing packages: {missing}", flush=True)
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install",
             "--disable-pip-version-check", *missing]
        )
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(
            f"[trd] failed to install {missing} via pip (exit {exc.returncode}). "
            "Please install them manually and re-run.\n"
        )
        raise

    importlib.invalidate_caches()
    # Drop any partially-imported modules so the next real import is clean.
    for import_name, _ in packages:
        sys.modules.pop(import_name, None)

    still_missing = [
        import_name
        for import_name, _ in packages
        if importlib.util.find_spec(import_name) is None
    ]
    if still_missing:
        raise RuntimeError(
            f"packages still missing after install attempt: {still_missing}"
        )
    print("[trd] all required packages are now installed.", flush=True)
