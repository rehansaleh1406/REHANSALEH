"""Unit test untuk logika bisnis murni (tanpa dependensi server MySQL)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from models.product import Product
from models.settings import StoreSettings
from models.transaction import Transaction, TransactionDetail
from services.receipt_service import export_receipt_pdf, format_text_receipt
from services.transaction_service import CartManager
from utils.exceptions import (
    InsufficientStockError,
    ValidationError,
)
from utils.formatters import format_rupiah, to_decimal
from utils.printer import print_receipt_pdf
from utils.validators import (
    validate_cash_amount,
    validate_date_str,
    validate_product_input,
    validate_settings_input,
)


def _sample_product(pid: int = 1, price: str = "4500.00", stock: int = 10) -> Product:
    return Product(
        id=pid,
        product_code=f"PRD-{pid:03d}",
        name=f"Produk Uji {pid}",
        category="Minuman",
        price=Decimal(price),
        stock=stock,
    )


def test_formatters_and_decimal_conversion():
    assert to_decimal("15.000") == Decimal("15000.00")
    assert to_decimal("Rp 12.500,75") == Decimal("12500.75")
    assert format_rupiah(Decimal("15000.00")) == "Rp 15.000"
    assert format_rupiah(Decimal("12500.50")) == "Rp 12.500,50"
    assert format_rupiah(Decimal("-5000.00")) == "-Rp 5.000"


def test_product_validation_rules():
    code, name, cat, price, stock = validate_product_input(
        "  mnm-01 ", "  Air   Mineral ", "Minuman", "4.000", "25"
    )
    assert code == "MNM-01"
    assert name == "Air Mineral"
    assert cat == "Minuman"
    assert price == Decimal("4000.00")
    assert stock == 25

    with pytest.raises(ValidationError):
        validate_product_input("", "Nama", "Umum", "1000", "5")
    with pytest.raises(ValidationError):
        validate_product_input("KODE 1", "Nama", "Umum", "1000", "5")
    with pytest.raises(ValidationError):
        validate_product_input("K01", "", "Umum", "1000", "5")
    with pytest.raises(ValidationError):
        validate_product_input("K01", "Nama", "Umum", "-100", "5")
    with pytest.raises(ValidationError):
        validate_product_input("K01", "Nama", "Umum", "1000", "-1")


def test_date_and_settings_validation():
    assert validate_date_str("") is None
    assert validate_date_str("2026-12-02").isoformat() == "2026-12-02"
    with pytest.raises(ValidationError):
        validate_date_str("02-12-2026")

    with pytest.raises(ValidationError):
        validate_settings_input("", "Alamat", "021", "Footer")
    name, addr, phone, footer = validate_settings_input(" Toko Baru ", "Jl. 1", "08123", "Terima kasih")
    assert name == "Toko Baru"
    assert addr == "Jl. 1"


def test_cart_subtotal_total_and_change_decimal_precision():
    cart = CartManager()
    p1 = _sample_product(1, "4500.25", 10)
    p2 = _sample_product(2, "12000.50", 5)

    item1 = cart.add_product(p1, 2)
    assert item1.subtotal == Decimal("9000.50")

    item2 = cart.add_product(p2, 3)
    assert item2.subtotal == Decimal("36001.50")

    assert cart.total_items == 5
    assert cart.total_amount == Decimal("45002.00")
    assert cart.calculate_change(Decimal("50000.00")) == Decimal("4998.00")
    assert cart.calculate_change(Decimal("40000.00")) == Decimal("-5002.00")

    cart.update_quantity(1, 4)
    assert cart.total_amount == Decimal("54002.50")

    cart.remove_product(2)
    assert cart.total_amount == Decimal("18001.00")


def test_cart_rejects_exceeding_stock_and_invalid_cash():
    cart = CartManager()
    p1 = _sample_product(1, "5000.00", 3)
    with pytest.raises(InsufficientStockError):
        cart.add_product(p1, 4)

    cart.add_product(p1, 2)
    with pytest.raises(InsufficientStockError):
        cart.update_quantity(1, 5)

    with pytest.raises(ValidationError):
        validate_cash_amount("-100")


def test_receipt_text_and_pdf_generation(tmp_path: Path):
    tx = Transaction(
        id=1,
        invoice_number="INV-20261202-0001",
        total=Decimal("23000.00"),
        cash_received=Decimal("50000.00"),
        change_amount=Decimal("27000.00"),
        created_at=datetime(2026, 12, 2, 15, 30, 0),
        details=[
            TransactionDetail(
                id=1,
                transaction_id=1,
                product_id=1,
                product_name="Air Mineral Botol 600ml",
                price=Decimal("4000.00"),
                quantity=2,
                subtotal=Decimal("8000.00"),
            ),
            TransactionDetail(
                id=2,
                transaction_id=1,
                product_id=2,
                product_name="Roti Tawar Kupas 400g",
                price=Decimal("15000.00"),
                quantity=1,
                subtotal=Decimal("15000.00"),
            ),
        ],
    )
    settings = StoreSettings(
        store_name="Toko Uji Kasir",
        store_address="Jl. Contoh No. 1",
        store_phone="021-999999",
        receipt_footer="Terima kasih!",
    )

    for width, max_cols in (("58mm", 32), ("80mm", 42)):
        text = format_text_receipt(tx, settings, width)
        assert "INV-20261202-0001" in text
        assert "TOKO UJI KASIR" in text
        assert "KEMBALIAN" in text
        for line in text.splitlines():
            assert len(line) <= max_cols + 5  # allow long single-word wrap boundary safety

        pdf_path = export_receipt_pdf(tx, settings, width, output_dir=tmp_path)
        assert pdf_path.exists()
        raw = pdf_path.read_bytes()
        assert len(raw) > 500
        assert raw.startswith(b"%PDF")

    with pytest.raises(ValidationError):
        format_text_receipt(tx, settings, "100mm")


def test_printer_fallback_never_crashes(tmp_path: Path, monkeypatch):
    missing_pdf = tmp_path / "tidak_ada.pdf"
    ok, msg = print_receipt_pdf(missing_pdf)
    assert ok is False
    assert "tidak ditemukan" in msg.lower()

    real_pdf = tmp_path / "ada.pdf"
    real_pdf.write_bytes(b"%PDF-1.4\n")
    monkeypatch.setattr("utils.printer.list_windows_printers", lambda: [])
    monkeypatch.setattr("utils.printer.get_default_printer", lambda: None)
    ok, msg = print_receipt_pdf(real_pdf)
    assert ok is False
    assert "pdf" in msg.lower()
