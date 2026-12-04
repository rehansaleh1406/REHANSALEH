"""Layanan format struk thermal (58mm / 80mm) dan ekspor PDF via ReportLab."""

from __future__ import annotations

from pathlib import Path
import textwrap

from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from models.settings import StoreSettings
from models.transaction import Transaction
from utils.exceptions import ReceiptError, ValidationError
from utils.formatters import format_datetime_full, format_rupiah
from utils.logger import get_logger
from utils.paths import get_receipts_dir

logger = get_logger("receipt_service")

PAPER_COLUMNS = {
    "58mm": 32,
    "80mm": 42,
}


def normalize_paper_width(paper_width: str) -> str:
    key = (paper_width or "80mm").strip().lower()
    if key not in PAPER_COLUMNS:
        raise ValidationError("Ukuran kertas struk hanya mendukung 58mm atau 80mm.")
    return key


def _lr_line(left: str, right: str, width: int) -> str:
    left = left.strip()
    right = right.strip()
    space = width - len(left) - len(right)
    if space >= 1:
        return f"{left}{' ' * space}{right}"
    max_left = max(4, width - len(right) - 1)
    return f"{left[:max_left]} {right}"


def format_text_receipt(
    transaction: Transaction,
    settings: StoreSettings,
    paper_width: str = "80mm",
) -> str:
    """Merender teks struk monospace untuk kertas thermal 58mm (32 kolom) atau 80mm (42 kolom)."""
    mode = normalize_paper_width(paper_width)
    cols = PAPER_COLUMNS[mode]
    sep = "-" * cols
    dbl_sep = "=" * cols

    lines: list[str] = []

    for part in textwrap.wrap(settings.store_name.upper(), width=cols) or ["KASIR SEDERHANA"]:
        lines.append(part.center(cols))
    if settings.store_address.strip():
        for part in textwrap.wrap(settings.store_address.strip(), width=cols):
            lines.append(part.center(cols))
    if settings.store_phone.strip():
        lines.append(f"Telp: {settings.store_phone.strip()}".center(cols))

    lines.append(dbl_sep)
    lines.append(_lr_line("Invoice:", transaction.invoice_number, cols))
    lines.append(_lr_line("Tanggal:", format_datetime_full(transaction.created_at), cols))
    lines.append(sep)

    for item in transaction.details:
        for name_line in textwrap.wrap(item.product_name, width=cols) or [item.product_name]:
            lines.append(name_line)
        qty_price = f"{item.quantity} x {format_rupiah(item.price)}"
        sub_str = format_rupiah(item.subtotal)
        lines.append(_lr_line(qty_price, sub_str, cols))

    lines.append(sep)
    lines.append(_lr_line("TOTAL", format_rupiah(transaction.total), cols))
    lines.append(_lr_line("TUNAI", format_rupiah(transaction.cash_received), cols))
    lines.append(_lr_line("KEMBALIAN", format_rupiah(transaction.change_amount), cols))
    lines.append(dbl_sep)

    footer = (settings.receipt_footer or "Terima kasih telah berbelanja!").strip()
    for part in textwrap.wrap(footer, width=cols):
        lines.append(part.center(cols))

    return "\n".join(lines) + "\n"


def export_receipt_pdf(
    transaction: Transaction,
    settings: StoreSettings,
    paper_width: str = "80mm",
    output_dir: Path | None = None,
) -> Path:
    """Mengekspor struk ke file PDF ukuran thermal 58mm atau 80mm."""
    mode = normalize_paper_width(paper_width)
    text_receipt = format_text_receipt(transaction, settings, mode)
    text_lines = text_receipt.splitlines()

    target_dir = output_dir or get_receipts_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_invoice = "".join(ch for ch in transaction.invoice_number if ch.isalnum() or ch in ("-", "_"))
    pdf_path = target_dir / f"{safe_invoice}_{mode}.pdf"

    width_pt = 58 * mm if mode == "58mm" else 80 * mm
    font_size = 7.2 if mode == "58mm" else 8.4
    line_height = 9.5 if mode == "58mm" else 11.0
    margin_top = 8 * mm
    margin_bottom = 8 * mm
    margin_x = 3 * mm if mode == "58mm" else 4 * mm

    height_pt = max(75 * mm, margin_top + margin_bottom + (len(text_lines) * line_height))

    try:
        c = canvas.Canvas(str(pdf_path), pagesize=(width_pt, height_pt))
        c.setTitle(f"Struk {transaction.invoice_number}")
        c.setAuthor(settings.store_name)
        c.setFont("Courier", font_size)

        y = height_pt - margin_top
        for line in text_lines:
            c.drawString(margin_x, y, line)
            y -= line_height

        c.showPage()
        c.save()
        return pdf_path
    except Exception as exc:
        logger.error("Gagal membuat PDF struk %s: %s", pdf_path, exc)
        raise ReceiptError("Gagal membuat file PDF struk. Pastikan folder receipts dapat ditulis.") from exc
