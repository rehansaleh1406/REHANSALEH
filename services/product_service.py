"""Layanan manajemen produk (CRUD, pencarian, filter kategori)."""

from __future__ import annotations

from decimal import Decimal
from mysql.connector import Error as MySQLError

from config.database import DatabaseManager, translate_mysql_error
from models.product import Product
from utils.exceptions import (
    DuplicateProductCodeError,
    ProductNotFoundError,
    ValidationError,
)
from utils.logger import get_logger
from utils.validators import validate_product_input

logger = get_logger("product_service")


def _row_to_product(row: dict) -> Product:
    return Product(
        id=int(row["id"]),
        product_code=str(row["product_code"]),
        name=str(row["name"]),
        category=str(row["category"]),
        price=Decimal(str(row["price"])).quantize(Decimal("0.01")),
        stock=int(row["stock"]),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


class ProductService:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def list_products(
        self,
        search: str = "",
        category: str = "",
        only_in_stock: bool = False,
    ) -> list[Product]:
        clauses: list[str] = []
        params: list[object] = []

        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            clauses.append("(product_code LIKE %s OR name LIKE %s)")
            params.extend([like, like])

        cat = (category or "").strip()
        if cat and cat.lower() != "semua":
            clauses.append("category = %s")
            params.append(cat)

        if only_in_stock:
            clauses.append("stock > 0")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            "SELECT id, product_code, name, category, price, stock, created_at, updated_at "
            f"FROM products {where_sql} ORDER BY name ASC, id ASC"
        )
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
            return [_row_to_product(row) for row in rows]
        except MySQLError as exc:
            logger.error("list_products gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def list_categories(self) -> list[str]:
        sql = "SELECT DISTINCT category FROM products ORDER BY category ASC"
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(sql)
                rows = cur.fetchall()
            return [str(row["category"]) for row in rows if row.get("category")]
        except MySQLError as exc:
            logger.error("list_categories gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def get_product(self, product_id: int) -> Product:
        sql = (
            "SELECT id, product_code, name, category, price, stock, created_at, updated_at "
            "FROM products WHERE id = %s"
        )
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(sql, (int(product_id),))
                row = cur.fetchone()
        except MySQLError as exc:
            logger.error("get_product(%s) gagal: %s", product_id, exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

        if not row:
            raise ProductNotFoundError("Produk tidak ditemukan.")
        return _row_to_product(row)

    def get_product_by_code(self, product_code: str) -> Product | None:
        code = (product_code or "").strip().upper()
        if not code:
            return None
        sql = (
            "SELECT id, product_code, name, category, price, stock, created_at, updated_at "
            "FROM products WHERE product_code = %s"
        )
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(sql, (code,))
                row = cur.fetchone()
            return _row_to_product(row) if row else None
        except MySQLError as exc:
            logger.error("get_product_by_code(%s) gagal: %s", code, exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def create_product(
        self,
        product_code: str,
        name: str,
        category: str,
        price_raw: str | Decimal | int | float,
        stock_raw: str | int,
    ) -> Product:
        code, clean_name, clean_category, price, stock = validate_product_input(
            product_code, name, category, price_raw, stock_raw
        )

        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute("SELECT id FROM products WHERE product_code = %s", (code,))
                if cur.fetchone():
                    raise DuplicateProductCodeError(
                        f"Kode produk '{code}' sudah digunakan. Gunakan kode yang berbeda."
                    )

                cur.execute(
                    "INSERT INTO products (product_code, name, category, price, stock) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (code, clean_name, clean_category, str(price), stock),
                )
                new_id = cur.lastrowid
            return self.get_product(int(new_id))
        except DuplicateProductCodeError:
            raise
        except MySQLError as exc:
            if getattr(exc, "errno", None) == 1062:
                raise DuplicateProductCodeError(
                    f"Kode produk '{code}' sudah digunakan. Gunakan kode yang berbeda."
                ) from exc
            logger.error("create_product gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def update_product(
        self,
        product_id: int,
        product_code: str,
        name: str,
        category: str,
        price_raw: str | Decimal | int | float,
        stock_raw: str | int,
    ) -> Product:
        pid = int(product_id)
        code, clean_name, clean_category, price, stock = validate_product_input(
            product_code, name, category, price_raw, stock_raw
        )

        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute("SELECT id FROM products WHERE id = %s", (pid,))
                if not cur.fetchone():
                    raise ProductNotFoundError("Produk yang akan diperbarui tidak ditemukan.")

                cur.execute(
                    "SELECT id FROM products WHERE product_code = %s AND id <> %s",
                    (code, pid),
                )
                if cur.fetchone():
                    raise DuplicateProductCodeError(
                        f"Kode produk '{code}' sudah digunakan produk lain."
                    )

                cur.execute(
                    "UPDATE products "
                    "SET product_code = %s, name = %s, category = %s, price = %s, stock = %s "
                    "WHERE id = %s",
                    (code, clean_name, clean_category, str(price), stock, pid),
                )
            return self.get_product(pid)
        except (DuplicateProductCodeError, ProductNotFoundError):
            raise
        except MySQLError as exc:
            if getattr(exc, "errno", None) == 1062:
                raise DuplicateProductCodeError(
                    f"Kode produk '{code}' sudah digunakan produk lain."
                ) from exc
            logger.error("update_product(%s) gagal: %s", pid, exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def delete_product(self, product_id: int) -> None:
        pid = int(product_id)
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute("DELETE FROM products WHERE id = %s", (pid,))
                if cur.rowcount == 0:
                    raise ProductNotFoundError("Produk tidak ditemukan atau sudah dihapus.")
        except ProductNotFoundError:
            raise
        except MySQLError as exc:
            logger.error("delete_product(%s) gagal: %s", pid, exc)
            if getattr(exc, "errno", None) == 1451:
                raise ValidationError(
                    "Produk tidak dapat dihapus karena masih terikat referensi data."
                ) from exc
            raise translate_mysql_error(exc, self._db.config.database) from exc
