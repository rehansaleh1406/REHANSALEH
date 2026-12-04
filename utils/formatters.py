"""Utilitas pemformatan mata uang Rupiah dan tanggal berbasis Decimal."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    """Konversi nilai numerik atau teks mata uang menjadi Decimal(0.01)."""
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        dec = Decimal(str(value))
    elif isinstance(value, str):
        cleaned = value.strip()
        cleaned = re.sub(r"(?i)^rp\.?\s*", "", cleaned).strip()
        if not cleaned:
            raise InvalidOperation("string mata uang kosong")
        if "," in cleaned and "." in cleaned:
            cleaned = cleaned.replace(".", "").replace(",", ".")
        elif "," in cleaned:
            parts = cleaned.split(",")
            if len(parts) == 2 and len(parts[1]) <= 2:
                cleaned = cleaned.replace(",", ".")
            else:
                cleaned = cleaned.replace(",", "")
        elif "." in cleaned:
            parts = cleaned.split(".")
            if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
                cleaned = cleaned.replace(".", "")
        dec = Decimal(cleaned)
    else:
        raise InvalidOperation(f"tipe tidak didukung: {type(value)}")
    return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_rupiah(amount: Decimal | int | float | str, with_prefix: bool = True) -> str:
    """Format nilai Decimal ke format Rupiah Indonesia (mis. Rp 15.000)."""
    dec = to_decimal(amount)
    negative = dec < 0
    dec = abs(dec)
    whole, frac = f"{dec:.2f}".split(".")
    grouped = f"{int(whole):,}".replace(",", ".")
    number_str = grouped if frac == "00" else f"{grouped},{frac}"
    prefix = "Rp " if with_prefix else ""
    return f"-{prefix}{number_str}" if negative else f"{prefix}{number_str}"


def format_datetime(dt: datetime | str | None) -> str:
    if dt is None:
        return "-"
    if isinstance(dt, str):
        return dt
    return dt.strftime("%d/%m/%Y %H:%M")


def format_datetime_full(dt: datetime | str | None) -> str:
    if dt is None:
        return "-"
    if isinstance(dt, str):
        return dt
    return dt.strftime("%d/%m/%Y %H:%M:%S")
