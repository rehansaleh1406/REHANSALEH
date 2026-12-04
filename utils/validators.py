"""Validasi input untuk produk, kasir, filter riwayat, dan pengaturan toko."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from utils.exceptions import ValidationError
from utils.formatters import to_decimal


def validate_product_input(
    product_code: str,
    name: str,
    category: str,
    price_raw: str | Decimal | int | float,
    stock_raw: str | int,
) -> tuple[str, str, str, Decimal, int]:
    """Validasi dan normalisasi field produk sebelum disimpan."""
    code = (product_code or "").strip().upper()
    if not code:
        raise ValidationError("Kode produk wajib diisi.")
    if len(code) > 50:
        raise ValidationError("Kode produk maksimal 50 karakter.")
    if any(ch.isspace() for ch in code):
        raise ValidationError("Kode produk tidak boleh mengandung spasi.")

    clean_name = " ".join((name or "").strip().split())
    if not clean_name:
        raise ValidationError("Nama produk wajib diisi.")
    if len(clean_name) > 150:
        raise ValidationError("Nama produk maksimal 150 karakter.")

    clean_category = " ".join((category or "").strip().split()) or "Umum"
    if len(clean_category) > 100:
        raise ValidationError("Kategori maksimal 100 karakter.")

    try:
        price = to_decimal(price_raw)
    except (InvalidOperation, ValueError):
        raise ValidationError("Harga harus berupa angka yang valid.")
    if price < Decimal("0.00"):
        raise ValidationError("Harga tidak boleh negatif.")

    if isinstance(stock_raw, bool):
        raise ValidationError("Stok harus berupa bilangan bulat.")
    try:
        stock_str = str(stock_raw).strip()
        if not stock_str:
            raise ValueError("stok kosong")
        stock = int(stock_str)
    except ValueError:
        raise ValidationError("Stok harus berupa bilangan bulat yang valid.")
    if stock < 0:
        raise ValidationError("Stok tidak boleh negatif.")

    return code, clean_name, clean_category, price, stock


def validate_positive_int(value: str | int, field_label: str = "Jumlah") -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{field_label} harus berupa bilangan bulat positif.")
    try:
        qty = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"{field_label} harus berupa bilangan bulat yang valid.")
    if qty <= 0:
        raise ValidationError(f"{field_label} harus lebih dari 0.")
    return qty


def validate_cash_amount(value: str | Decimal | int | float) -> Decimal:
    try:
        cash = to_decimal(value)
    except (InvalidOperation, ValueError):
        raise ValidationError("Nominal uang tunai harus berupa angka yang valid.")
    if cash < Decimal("0.00"):
        raise ValidationError("Nominal uang tunai tidak boleh negatif.")
    return cash


def validate_date_str(value: str | None) -> date | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Format tanggal tidak valid. Gunakan format YYYY-MM-DD.")


def validate_settings_input(
    store_name: str,
    store_address: str,
    store_phone: str,
    receipt_footer: str,
) -> tuple[str, str, str, str]:
    name = " ".join((store_name or "").strip().split())
    if not name:
        raise ValidationError("Nama toko wajib diisi.")
    if len(name) > 150:
        raise ValidationError("Nama toko maksimal 150 karakter.")

    address = " ".join((store_address or "").strip().split())
    if len(address) > 500:
        raise ValidationError("Alamat toko maksimal 500 karakter.")

    phone = " ".join((store_phone or "").strip().split())
    if len(phone) > 30:
        raise ValidationError("Nomor telepon maksimal 30 karakter.")

    footer = " ".join((receipt_footer or "").strip().split())
    if len(footer) > 500:
        raise ValidationError("Footer struk maksimal 500 karakter.")

    return name, address, phone, footer
