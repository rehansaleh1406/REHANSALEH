"""Layanan keranjang belanja, checkout transaksi ACID, dan riwayat penjualan."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from mysql.connector import Error as MySQLError

from config.database import DatabaseManager, translate_mysql_error
from models.product import Product
from models.transaction import CartItem, Transaction, TransactionDetail
from utils.exceptions import (
    InsufficientPaymentError,
    InsufficientStockError,
    POSError,
    ProductNotFoundError,
    ValidationError,
)
from utils.formatters import format_rupiah
from utils.logger import get_logger
from utils.validators import validate_cash_amount, validate_positive_int

logger = get_logger("transaction_service")


class CartManager:
    """Mengelola item keranjang kasir dengan perhitungan Decimal yang akurat."""

    def __init__(self) -> None:
        self._items: dict[int, CartItem] = {}

    @property
    def items(self) -> list[CartItem]:
        return list(self._items.values())

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def add_product(self, product: Product, quantity: int = 1) -> CartItem:
        qty = validate_positive_int(quantity, "Jumlah")
        if product.stock <= 0:
            raise InsufficientStockError(
                f"Stok '{product.name}' habis (0 tersedia)."
            )

        existing = self._items.get(product.id)
        new_qty = qty if existing is None else existing.quantity + qty
        if new_qty > product.stock:
            raise InsufficientStockError(
                f"Stok '{product.name}' tidak mencukupi (tersedia {product.stock}, diminta {new_qty})."
            )

        item = CartItem(
            product_id=product.id,
            product_code=product.product_code,
            product_name=product.name,
            price=product.price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            quantity=new_qty,
            available_stock=product.stock,
        )
        self._items[product.id] = item
        return item

    def update_quantity(self, product_id: int, quantity: int) -> CartItem:
        if product_id not in self._items:
            raise ProductNotFoundError("Produk tidak ada di keranjang.")
        qty = validate_positive_int(quantity, "Jumlah")
        item = self._items[product_id]
        if qty > item.available_stock:
            raise InsufficientStockError(
                f"Stok '{item.product_name}' tidak mencukupi (tersedia {item.available_stock})."
            )
        item.quantity = qty
        return item

    def sync_available_stocks(self, products_by_id: dict[int, Product]) -> None:
        """Menyelaraskan stok dan harga terbaru untuk item yang sudah ada di keranjang."""
        for pid, item in list(self._items.items()):
            prod = products_by_id.get(pid)
            if prod is not None:
                item.available_stock = prod.stock
                item.price = prod.price
                item.product_name = prod.name

    def remove_product(self, product_id: int) -> None:
        self._items.pop(product_id, None)

    def clear(self) -> None:
        self._items.clear()

    @property
    def total_items(self) -> int:
        return sum(item.quantity for item in self._items.values())

    @property
    def total_amount(self) -> Decimal:
        total = sum((item.subtotal for item in self._items.values()), Decimal("0.00"))
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_change(self, cash_received: Decimal) -> Decimal:
        cash = validate_cash_amount(cash_received)
        return (cash - self.total_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class TransactionService:
    """Memproses checkout dengan database transaction & SELECT ... FOR UPDATE."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def process_checkout(
        self,
        cart_items: Iterable[tuple[int, int] | CartItem],
        cash_received_raw: str | Decimal | int | float,
    ) -> Transaction:
        """
        Memproses transaksi tunai secara atomik:
        1. Validasi keranjang & nominal tunai
        2. Kunci baris produk berurutan dengan SELECT ... FOR UPDATE
        3. Pastikan stok cukup & hitung ulang subtotal/total dari harga database
        4. Tolak jika pembayaran kurang
        5. Buat nomor invoice unik INV-YYYYMMDD-XXXX
        6. Simpan transaksi, detail snapshot, dan kurangi stok produk
        7. Commit (atau Rollback penuh jika ada kegagalan)
        """
        merged: dict[int, int] = {}
        for entry in cart_items:
            if isinstance(entry, CartItem):
                pid = int(entry.product_id)
                qty = validate_positive_int(entry.quantity, f"Jumlah {entry.product_name}")
            else:
                pid = int(entry[0])
                qty = validate_positive_int(entry[1], "Jumlah barang")
            merged[pid] = merged.get(pid, 0) + qty

        if not merged:
            raise ValidationError("Keranjang belanja masih kosong.")

        cash_received = validate_cash_amount(cash_received_raw)
        sorted_ids = sorted(merged.keys())

        try:
            with self._db.transaction(dictionary=True) as (_conn, cur):
                locked_products: list[tuple[dict, int, Decimal]] = []
                total = Decimal("0.00")

                for pid in sorted_ids:
                    cur.execute(
                        "SELECT id, product_code, name, price, stock "
                        "FROM products WHERE id = %s FOR UPDATE",
                        (pid,),
                    )
                    prod = cur.fetchone()
                    if not prod:
                        raise ProductNotFoundError(
                            f"Produk dengan ID {pid} tidak ditemukan di database."
                        )

                    req_qty = merged[pid]
                    avail_stock = int(prod["stock"])
                    if avail_stock < req_qty:
                        raise InsufficientStockError(
                            f"Stok '{prod['name']}' tidak mencukupi "
                            f"(tersedia {avail_stock}, diminta {req_qty})."
                        )

                    unit_price = Decimal(str(prod["price"])).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    subtotal = (unit_price * req_qty).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    total = (total + subtotal).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    locked_products.append((prod, req_qty, subtotal))

                if cash_received < total:
                    shortfall = (total - cash_received).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    raise InsufficientPaymentError(
                        f"Pembayaran kurang {format_rupiah(shortfall)}. "
                        f"Total belanja {format_rupiah(total)}."
                    )

                change_amount = (cash_received - total).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                now = datetime.now()
                invoice_number = self._generate_next_invoice(cur, now)

                cur.execute(
                    "INSERT INTO transactions (invoice_number, total, cash_received, change_amount, created_at) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        invoice_number,
                        str(total),
                        str(cash_received),
                        str(change_amount),
                        now.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                transaction_id = int(cur.lastrowid)

                details: list[TransactionDetail] = []
                for prod, req_qty, subtotal in locked_products:
                    unit_price = Decimal(str(prod["price"])).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    cur.execute(
                        "INSERT INTO transaction_details "
                        "(transaction_id, product_id, product_name, price, quantity, subtotal) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (
                            transaction_id,
                            int(prod["id"]),
                            str(prod["name"]),
                            str(unit_price),
                            req_qty,
                            str(subtotal),
                        ),
                    )
                    detail_id = int(cur.lastrowid)
                    details.append(
                        TransactionDetail(
                            id=detail_id,
                            transaction_id=transaction_id,
                            product_id=int(prod["id"]),
                            product_name=str(prod["name"]),
                            price=unit_price,
                            quantity=req_qty,
                            subtotal=subtotal,
                        )
                    )

                    cur.execute(
                        "UPDATE products SET stock = stock - %s "
                        "WHERE id = %s AND stock >= %s",
                        (req_qty, int(prod["id"]), req_qty),
                    )
                    if cur.rowcount != 1:
                        raise InsufficientStockError(
                            f"Gagal memperbarui stok untuk '{prod['name']}'."
                        )

                return Transaction(
                    id=transaction_id,
                    invoice_number=invoice_number,
                    total=total,
                    cash_received=cash_received,
                    change_amount=change_amount,
                    created_at=now,
                    details=details,
                )
        except POSError:
            raise
        except MySQLError as exc:
            logger.error("process_checkout error MySQL (errno=%s): %s", getattr(exc, "errno", "unknown"), exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    @staticmethod
    def _generate_next_invoice(cur, now: datetime) -> str:
        prefix = f"INV-{now.strftime('%Y%m%d')}-"
        cur.execute(
            "SELECT invoice_number FROM transactions "
            "WHERE invoice_number LIKE %s ORDER BY id DESC LIMIT 1 FOR UPDATE",
            (f"{prefix}%",),
        )
        row = cur.fetchone()
        next_seq = 1
        if row and row.get("invoice_number"):
            last_inv = str(row["invoice_number"])
            suffix = last_inv.removeprefix(prefix)
            if suffix.isdigit():
                next_seq = int(suffix) + 1
        return f"{prefix}{next_seq:04d}"

    def list_transactions(
        self,
        search_invoice: str = "",
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[Transaction], int, Decimal]:
        if date_from and date_to and date_from > date_to:
            raise ValidationError("Tanggal mulai tidak boleh melebihi tanggal akhir.")

        clauses: list[str] = []
        params: list[object] = []

        term = (search_invoice or "").strip()
        if term:
            clauses.append("invoice_number LIKE %s")
            params.append(f"%{term}%")

        if date_from:
            clauses.append("created_at >= %s")
            params.append(datetime.combine(date_from, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S"))

        if date_to:
            next_day = date_to + timedelta(days=1)
            clauses.append("created_at < %s")
            params.append(datetime.combine(next_day, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S"))

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            "SELECT id, invoice_number, total, cash_received, change_amount, created_at "
            f"FROM transactions {where_sql} ORDER BY created_at DESC, id DESC"
        )
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
            transactions = [
                Transaction(
                    id=int(r["id"]),
                    invoice_number=str(r["invoice_number"]),
                    total=Decimal(str(r["total"])).quantize(Decimal("0.01")),
                    cash_received=Decimal(str(r["cash_received"])).quantize(Decimal("0.01")),
                    change_amount=Decimal(str(r["change_amount"])).quantize(Decimal("0.01")),
                    created_at=r.get("created_at"),
                )
                for r in rows
            ]
            total_revenue = sum((tx.total for tx in transactions), Decimal("0.00")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            return transactions, len(transactions), total_revenue
        except MySQLError as exc:
            logger.error("list_transactions gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def get_transaction_detail(self, transaction_id: int) -> Transaction:
        tid = int(transaction_id)
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(
                    "SELECT id, invoice_number, total, cash_received, change_amount, created_at "
                    "FROM transactions WHERE id = %s",
                    (tid,),
                )
                tx_row = cur.fetchone()
                if not tx_row:
                    raise ValidationError("Transaksi tidak ditemukan.")

                cur.execute(
                    "SELECT id, transaction_id, product_id, product_name, price, quantity, subtotal "
                    "FROM transaction_details WHERE transaction_id = %s ORDER BY id ASC",
                    (tid,),
                )
                detail_rows = cur.fetchall()

            details = [
                TransactionDetail(
                    id=int(d["id"]),
                    transaction_id=int(d["transaction_id"]),
                    product_id=int(d["product_id"]) if d["product_id"] is not None else None,
                    product_name=str(d["product_name"]),
                    price=Decimal(str(d["price"])).quantize(Decimal("0.01")),
                    quantity=int(d["quantity"]),
                    subtotal=Decimal(str(d["subtotal"])).quantize(Decimal("0.01")),
                )
                for d in detail_rows
            ]
            return Transaction(
                id=int(tx_row["id"]),
                invoice_number=str(tx_row["invoice_number"]),
                total=Decimal(str(tx_row["total"])).quantize(Decimal("0.01")),
                cash_received=Decimal(str(tx_row["cash_received"])).quantize(Decimal("0.01")),
                change_amount=Decimal(str(tx_row["change_amount"])).quantize(Decimal("0.01")),
                created_at=tx_row.get("created_at"),
                details=details,
            )
        except ValidationError:
            raise
        except MySQLError as exc:
            logger.error("get_transaction_detail(%s) gagal: %s", tid, exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc
