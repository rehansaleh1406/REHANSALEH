"""Integration test terhadap database MySQL XAMPP (kasir_sederhana)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
import os
import uuid

import pytest

from config.database import DatabaseConfig, DatabaseManager
from services.dashboard_service import DashboardService
from services.product_service import ProductService
from services.settings_service import SettingsService
from services.transaction_service import CartManager, TransactionService
from utils.exceptions import (
    DatabaseConnectionError,
    DatabaseNotFoundError,
    DuplicateProductCodeError,
    InsufficientPaymentError,
    InsufficientStockError,
)


def _make_test_db() -> DatabaseManager:
    port = int(os.environ.get("KASIR_DB_PORT", "3307"))
    cfg = DatabaseConfig(
        host=os.environ.get("KASIR_DB_HOST", "localhost"),
        port=port,
        database=os.environ.get("KASIR_DB_NAME", "kasir_sederhana"),
        user=os.environ.get("KASIR_DB_USER", "root"),
        password=os.environ.get("KASIR_DB_PASSWORD", ""),
    )
    return DatabaseManager(config=cfg)


@pytest.fixture()
def db_env():
    db = _make_test_db()
    ok, msg = db.test_connection()
    if not ok:
        pytest.fail(f"Koneksi MySQL test gagal: {msg}")

    created_product_ids: list[int] = []
    created_tx_ids: list[int] = []
    orig_settings = SettingsService(db).get_settings()

    yield db, created_product_ids, created_tx_ids

    # Cleanup terurut (transaction_details -> transactions -> products -> restore settings)
    with db.get_cursor(dictionary=True) as cur:
        for tid in created_tx_ids:
            cur.execute("DELETE FROM transaction_details WHERE transaction_id = %s", (tid,))
            cur.execute("DELETE FROM transactions WHERE id = %s", (tid,))
        for pid in created_product_ids:
            cur.execute("DELETE FROM products WHERE id = %s", (pid,))
    SettingsService(db).update_settings(
        orig_settings.store_name,
        orig_settings.store_address,
        orig_settings.store_phone,
        orig_settings.receipt_footer,
    )
    db.close()


def test_connection_error_handling_and_no_password_leak():
    port = int(os.environ.get("KASIR_DB_PORT", "3307"))
    secret_pw = "RAHASIA_SUPER_123"

    bad_db = DatabaseManager(
        config=DatabaseConfig(host="localhost", port=port, database="db_tidak_ada_xyz", user="root", password="")
    )
    ok, msg = bad_db.test_connection()
    assert ok is False
    assert "belum tersedia" in msg.lower()

    with pytest.raises(DatabaseNotFoundError):
        with bad_db.get_cursor() as cur:
            cur.execute("SELECT 1")

    closed_port_db = DatabaseManager(
        config=DatabaseConfig(host="127.0.0.1", port=39999, database="kasir_sederhana", user="root", password=secret_pw)
    )
    ok_closed, msg_closed = closed_port_db.test_connection()
    assert ok_closed is False
    assert secret_pw not in msg_closed
    assert "mysql" in msg_closed.lower()

    with pytest.raises(DatabaseConnectionError) as exc_info:
        with closed_port_db.get_cursor() as cur:
            cur.execute("SELECT 1")
    assert secret_pw not in str(exc_info.value)


def test_product_crud_search_and_duplicate_code(db_env):
    db, created_pids, _ = db_env
    svc = ProductService(db)
    code = f"TST-{uuid.uuid4().hex[:8].upper()}"

    p = svc.create_product(code, "Kopi Uji Integration", "Minuman", "12500", "15")
    created_pids.append(p.id)
    assert p.product_code == code
    assert p.price == Decimal("12500.00")
    assert p.stock == 15

    with pytest.raises(DuplicateProductCodeError):
        svc.create_product(code, "Kopi Duplikat", "Minuman", "10000", "5")

    found = svc.list_products(search=code)
    assert any(item.id == p.id for item in found)

    by_cat = svc.list_products(search="Kopi Uji", category="Minuman")
    assert any(item.id == p.id for item in by_cat)

    updated = svc.update_product(p.id, code, "Kopi Uji Updated", "Minuman", "14000", "20")
    assert updated.name == "Kopi Uji Updated"
    assert updated.price == Decimal("14000.00")
    assert updated.stock == 20

    svc.delete_product(p.id)
    created_pids.remove(p.id)
    assert svc.get_product_by_code(code) is None


def test_checkout_atomic_stock_deduction_snapshot_and_history(db_env):
    db, created_pids, created_tids = db_env
    prod_svc = ProductService(db)
    tx_svc = TransactionService(db)
    dash_svc = DashboardService(db)

    code1 = f"POS1-{uuid.uuid4().hex[:6].upper()}"
    code2 = f"POS2-{uuid.uuid4().hex[:6].upper()}"
    p1 = prod_svc.create_product(code1, "Snack Uji A", "Makanan", "7500", "10")
    p2 = prod_svc.create_product(code2, "Minum Uji B", "Minuman", "5000", "4")
    created_pids.extend([p1.id, p2.id])

    cart = CartManager()
    cart.add_product(p1, 2)  # 15.000
    cart.add_product(p2, 3)  # 15.000
    assert cart.total_amount == Decimal("30000.00")

    before_dash = dash_svc.get_dashboard_summary()

    tx = tx_svc.process_checkout(cart.items, Decimal("50000.00"))
    created_tids.append(tx.id)
    assert tx.invoice_number.startswith("INV-")
    assert tx.total == Decimal("30000.00")
    assert tx.cash_received == Decimal("50000.00")
    assert tx.change_amount == Decimal("20000.00")
    assert len(tx.details) == 2

    # Pastikan stok berkurang di database
    assert prod_svc.get_product(p1.id).stock == 8
    assert prod_svc.get_product(p2.id).stock == 1

    # Ubah nama/harga p1 dan hapus p2 -> snapshot transaksi harus tetap tidak berubah!
    prod_svc.update_product(p1.id, code1, "Snack Uji A Berubah", "Makanan", "99000", "8")
    prod_svc.delete_product(p2.id)
    created_pids.remove(p2.id)

    detail_tx = tx_svc.get_transaction_detail(tx.id)
    snap_names = {d.product_name: d.price for d in detail_tx.details}
    assert snap_names["Snack Uji A"] == Decimal("7500.00")
    assert snap_names["Minum Uji B"] == Decimal("5000.00")

    # Cek riwayat transaksi & filter tanggal
    tx_list, count, rev = tx_svc.list_transactions(
        search_invoice=tx.invoice_number,
        date_from=date.today(),
        date_to=date.today(),
    )
    assert count == 1
    assert rev == Decimal("30000.00")
    assert tx_list[0].invoice_number == tx.invoice_number

    empty_list, empty_count, _ = tx_svc.list_transactions(
        search_invoice=tx.invoice_number,
        date_from=date.today() + timedelta(days=5),
        date_to=date.today() + timedelta(days=5),
    )
    assert empty_count == 0
    assert empty_list == []

    # Cek dashboard summary
    after_dash = dash_svc.get_dashboard_summary()
    assert after_dash.today_transaction_count == before_dash.today_transaction_count + 1
    assert after_dash.today_revenue == before_dash.today_revenue + Decimal("30000.00")
    assert after_dash.recent_transactions[0].invoice_number == tx.invoice_number


def test_checkout_rejects_underpayment_and_insufficient_stock(db_env):
    db, created_pids, _ = db_env
    prod_svc = ProductService(db)
    tx_svc = TransactionService(db)

    code = f"ERR-{uuid.uuid4().hex[:6].upper()}"
    p = prod_svc.create_product(code, "Barang Terbatas", "Umum", "10000", "2")
    created_pids.append(p.id)

    before_txs, _, _ = tx_svc.list_transactions()

    # Stok kurang
    with pytest.raises(InsufficientStockError):
        tx_svc.process_checkout([(p.id, 5)], Decimal("100000"))
    assert prod_svc.get_product(p.id).stock == 2

    # Pembayaran kurang
    with pytest.raises(InsufficientPaymentError):
        tx_svc.process_checkout([(p.id, 2)], Decimal("15000"))
    assert prod_svc.get_product(p.id).stock == 2

    after_txs, _, _ = tx_svc.list_transactions()
    assert len(after_txs) == len(before_txs)


def test_checkout_rolls_back_completely_on_mid_transaction_failure(db_env):
    db, created_pids, _ = db_env
    prod_svc = ProductService(db)
    tx_svc = TransactionService(db)

    code = f"RBK-{uuid.uuid4().hex[:6].upper()}"
    p1 = prod_svc.create_product(code, "Item Rollback", "Umum", "10000", "5")
    created_pids.append(p1.id)

    before_txs, _, _ = tx_svc.list_transactions()

    # Simulasi kegagalan di tengah transaksi: item 1 valid, item 2 tidak ada di DB
    with pytest.raises(Exception):
        tx_svc.process_checkout([(p1.id, 2), (99999999, 1)], Decimal("100000"))

    # Pastikan stok p1 tidak berkurang dan tidak ada transaksi setengah jadi
    assert prod_svc.get_product(p1.id).stock == 5
    after_txs, _, _ = tx_svc.list_transactions()
    assert len(after_txs) == len(before_txs)


def test_settings_persistence(db_env):
    db, _, _ = db_env
    svc = SettingsService(db)
    updated = svc.update_settings(
        "Toko Test Sukses",
        "Jl. Pengujian No. 88",
        "08123456789",
        "Struk Uji Berhasil!",
    )
    assert updated.store_name == "Toko Test Sukses"
    reloaded = svc.get_settings()
    assert reloaded.store_address == "Jl. Pengujian No. 88"
    assert reloaded.receipt_footer == "Struk Uji Berhasil!"
