"""Smoke test UI Tkinter/ttk untuk memastikan seluruh halaman dan interaksi kasir berjalan bersih."""

from __future__ import annotations

from decimal import Decimal
import os

import pytest

from config.database import DatabaseConfig, DatabaseManager
from ui.cashier import CashierView
from ui.main_window import KasirApp


def _make_ui_db() -> DatabaseManager:
    port = int(os.environ.get("KASIR_DB_PORT", "3307"))
    cfg = DatabaseConfig(
        host=os.environ.get("KASIR_DB_HOST", "localhost"),
        port=port,
        database=os.environ.get("KASIR_DB_NAME", "kasir_sederhana"),
        user=os.environ.get("KASIR_DB_USER", "root"),
        password=os.environ.get("KASIR_DB_PASSWORD", ""),
    )
    return DatabaseManager(config=cfg)


def test_tkinter_all_views_and_cashier_cart_flow():
    db = _make_ui_db()
    ok, msg = db.test_connection()
    if not ok:
        pytest.fail(f"MySQL tidak siap untuk UI smoke test: {msg}")

    app = KasirApp(db=db)
    try:
        app.withdraw()
        assert app.title() == "Kasir Sederhana"

        for key in ("dashboard", "cashier", "products", "transactions", "settings"):
            app.show_view(key)
            app.update_idletasks()

        app.show_view("cashier")
        cashier: CashierView = app._views["cashier"]  # type: ignore[assignment]
        assert len(cashier._catalog_by_iid) >= 1

        # Pilih produk pertama yang stoknya > 0 dan masukkan ke keranjang
        available = next(p for p in cashier._catalog_by_iid.values() if p.stock > 0)
        cashier._add_product_to_cart(available, 1)
        assert cashier.cart.total_items == 1
        assert cashier.cart.total_amount == available.price

        # Simulasikan input pembayaran tunai pas & lebih
        cashier._set_exact_cash()
        app.update_idletasks()
        assert str(cashier._checkout_btn.cget("state")) == "normal"

        cashier._add_cash_preset(10000)
        app.update_idletasks()
        assert cashier.cart.calculate_change(Decimal(cashier._cash_var.get())) == Decimal("10000.00")

        # Bersihkan keranjang tanpa menyentuh transaksi database
        cashier.cart.clear()
        cashier._refresh_cart_ui()
        assert cashier.cart.is_empty()
    finally:
        app._on_close()
