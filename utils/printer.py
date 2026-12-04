"""Deteksi printer Windows dan pencetakan struk dengan fallback aman ke PDF."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess

from utils.logger import get_logger

logger = get_logger("printer")


def list_windows_printers() -> list[str]:
    """Mengambil daftar printer Windows via winspool.drv tanpa menghentikan aplikasi."""
    printers: list[str] = []
    try:
        winspool = ctypes.WinDLL("winspool.drv")
        PRINTER_ENUM_LOCAL = 0x00000002
        PRINTER_ENUM_CONNECTIONS = 0x00000004
        flags = PRINTER_ENUM_LOCAL | PRINTER_ENUM_CONNECTIONS

        needed = wintypes.DWORD(0)
        returned = wintypes.DWORD(0)
        winspool.EnumPrintersW(flags, None, 1, None, 0, ctypes.byref(needed), ctypes.byref(returned))
        if needed.value == 0:
            return []

        buf = (ctypes.c_ubyte * needed.value)()
        ok = winspool.EnumPrintersW(
            flags, None, 1, buf, needed.value, ctypes.byref(needed), ctypes.byref(returned)
        )
        if not ok:
            return []

        class PRINTER_INFO_1W(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("pDescription", wintypes.LPWSTR),
                ("pName", wintypes.LPWSTR),
                ("pComment", wintypes.LPWSTR),
            ]

        info_array = ctypes.cast(buf, ctypes.POINTER(PRINTER_INFO_1W))
        for idx in range(returned.value):
            name = info_array[idx].pName
            if name:
                printers.append(str(name))
    except Exception as exc:
        logger.warning("Gagal memeriksa daftar printer Windows: %s", exc)
    return printers


def get_default_printer() -> str | None:
    try:
        winspool = ctypes.WinDLL("winspool.drv")
        size = wintypes.DWORD(0)
        winspool.GetDefaultPrinterW(None, ctypes.byref(size))
        if size.value <= 0:
            return None
        buf = ctypes.create_unicode_buffer(size.value)
        if winspool.GetDefaultPrinterW(buf, ctypes.byref(size)):
            return buf.value or None
    except Exception as exc:
        logger.warning("Gagal mengambil printer default Windows: %s", exc)
    return None


def print_receipt_pdf(pdf_path: Path) -> tuple[bool, str]:
    """
    Mencetak file PDF struk menggunakan printer default Windows.
    Selalu mengembalikan (berhasil, pesan_ramah) tanpa melempar exception fatal.
    """
    if not pdf_path.exists():
        return False, "File PDF struk tidak ditemukan."

    printers = list_windows_printers()
    default_printer = get_default_printer()
    if not printers and not default_printer:
        logger.info("Tidak ada printer terpasang; fallback ke PDF (%s)", pdf_path)
        return (
            False,
            "Printer Windows tidak tersedia. "
            f"Struk tetap tersimpan sebagai file PDF di:\n{pdf_path}",
        )

    try:
        os.startfile(str(pdf_path), "print")  # type: ignore[attr-defined]
        target = default_printer or printers[0]
        return True, f"Perintah cetak dikirim ke printer '{target}'."
    except OSError as exc:
        logger.warning("os.startfile print gagal (%s)", exc)
        return (
            False,
            "Tidak ada aplikasi penampil PDF yang mendukung cetak otomatis. "
            f"Silakan klik 'Buka PDF' untuk mencetak secara manual dari:\n{pdf_path}",
        )


def print_receipt_text_fallback(text_content: str, temp_dir: Path) -> tuple[bool, str]:
    """Fallback pencetakan teks langsung melalui notepad /p jika diperlukan."""
    printers = list_windows_printers()
    default_printer = get_default_printer()
    if not printers and not default_printer:
        return False, "Printer Windows tidak tersedia."

    txt_path = temp_dir / "_last_print_receipt.txt"
    try:
        txt_path.write_text(text_content, encoding="utf-8")
        res = subprocess.run(
            ["notepad.exe", "/p", str(txt_path)],
            timeout=10,
            capture_output=True,
            check=False,
        )
        if res.returncode == 0:
            return True, "Struk teks dikirim ke printer default Windows."
        return False, "Printer tidak merespons perintah cetak teks."
    except Exception as exc:
        logger.warning("Fallback cetak teks gagal: %s", exc)
        return False, "Printer tidak tersedia atau gagal mencetak."
