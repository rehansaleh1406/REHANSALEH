"""Entry point utama aplikasi desktop Kasir Sederhana."""

from __future__ import annotations

import argparse
import ctypes
import sys

from config.database import DatabaseManager
from ui.main_window import KasirApp
from utils.logger import get_logger


def _enable_windows_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def run_smoke_test() -> int:
    """Verifikasi inisialisasi Tkinter, modul layanan, dan penutupan aplikasi secara bersih."""
    logger = get_logger("smoke_test")
    app = None
    try:
        db = DatabaseManager()
        app = KasirApp(db=db)
        app.withdraw()
        for view_key in ("dashboard", "cashier", "products", "transactions", "settings"):
            app.show_view(view_key)
            app.update_idletasks()
        app._on_close()
        logger.info("Smoke test selesai tanpa error.")
        return 0
    except Exception:
        logger.exception("Smoke test gagal")
        if app is not None:
            try:
                app.destroy()
            except Exception:
                pass
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kasir Sederhana Desktop POS")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Jalankan verifikasi inisialisasi UI dan keluar otomatis",
    )
    args = parser.parse_args(argv)

    _enable_windows_dpi_awareness()
    if args.smoke_test:
        return run_smoke_test()

    logger = get_logger("main")
    try:
        app = KasirApp()
        app.mainloop()
        return 0
    except Exception:
        logger.exception("Fatal error pada aplikasi utama")
        return 1


if __name__ == "__main__":
    sys.exit(main())
