"""Logger file terpusat dengan rotasi untuk diagnostik teknis."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from utils.paths import get_logs_dir

_LOGGER_INITIALIZED = False


def get_logger(name: str = "kasir_sederhana") -> logging.Logger:
    global _LOGGER_INITIALIZED
    root_logger = logging.getLogger("kasir_sederhana")
    if not _LOGGER_INITIALIZED:
        root_logger.setLevel(logging.INFO)
        log_file = get_logs_dir() / "app.log"
        handler = RotatingFileHandler(
            log_file,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
        root_logger.propagate = False
        _LOGGER_INITIALIZED = True
    if name == "kasir_sederhana":
        return root_logger
    return root_logger.getChild(name)
