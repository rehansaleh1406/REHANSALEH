"""Daftar exception khusus aplikasi Kasir Sederhana."""


class POSError(Exception):
    """Base exception untuk pesan kesalahan yang aman ditampilkan ke pengguna."""


class DatabaseConnectionError(POSError):
    """Gagal terhubung ke MySQL atau autentikasi ditolak."""


class DatabaseNotFoundError(DatabaseConnectionError):
    """Database kasir_sederhana belum tersedia di MySQL."""


class ValidationError(POSError):
    """Input pengguna tidak valid."""


class DuplicateProductCodeError(POSError):
    """Kode produk sudah terdaftar."""


class ProductNotFoundError(POSError):
    """Produk tidak ditemukan."""


class InsufficientStockError(POSError):
    """Stok produk tidak mencukupi."""


class InsufficientPaymentError(POSError):
    """Nominal uang tunai pelanggan kurang dari total belanja."""


class ReceiptError(POSError):
    """Gagal membuat file PDF struk."""


class PrinterError(POSError):
    """Gagal mencetak ke printer Windows."""
