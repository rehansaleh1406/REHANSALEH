"""Resolusi path untuk mode source dan executable PyInstaller."""

from __future__ import annotations

import os
from pathlib import Path
import sys

APP_DATA_DIR_NAME = "Kasir_Sederhana"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> Path:
    """Direktori read-only untuk asset bawaan aplikasi."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def _is_dir_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def get_app_data_dir() -> Path:
    """Direktori writable untuk logs, receipts, dan db_config.json."""
    if is_frozen():
        exe_dir = Path(sys.executable).resolve().parent
        if _is_dir_writable(exe_dir):
            return exe_dir
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        fallback = Path(local_app_data) / APP_DATA_DIR_NAME
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    return Path(__file__).resolve().parent.parent


def get_assets_dir() -> Path:
    return get_bundle_dir() / "assets"


def get_logs_dir() -> Path:
    path = get_app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_receipts_dir() -> Path:
    path = get_app_data_dir() / "receipts"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_config_path() -> Path:
    return get_app_data_dir() / "db_config.json"
