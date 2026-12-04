"""Layanan ringkasan dashboard langsung dari database MySQL."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from mysql.connector import Error as MySQLError

from config.database import DatabaseManager, translate_mysql_error
from models.product import Product
from models.transaction import Transaction
from utils.logger import get_logger

logger = get_logger("dashboard_service")
LOW_STOCK_THRESHOLD = 5


@dataclass(slots=True)
class DashboardSummary:
    today_transaction_count: int
    today_revenue: Decimal
    total_products: int
    total_stock: int
    low_stock_count: int
    low_stock_products: list[Product]
    recent_transactions: list[Transaction]


class DashboardService:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get_dashboard_summary(self, low_stock_threshold: int = LOW_STOCK_THRESHOLD) -> DashboardSummary:
        today = date.today()
        start_dt = datetime.combine(today, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S")
        end_dt = datetime.combine(today + timedelta(days=1), datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S")

        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(
                    "SELECT COUNT(*) AS tx_count, COALESCE(SUM(total), 0) AS total_rev "
                    "FROM transactions WHERE created_at >= %s AND created_at < %s",
                    (start_dt, end_dt),
                )
                today_row = cur.fetchone() or {}

                cur.execute(
                    "SELECT COUNT(*) AS prod_count, COALESCE(SUM(stock), 0) AS total_stock "
                    "FROM products"
                )
                prod_row = cur.fetchone() or {}

                cur.execute(
                    "SELECT COUNT(*) AS low_count FROM products WHERE stock <= %s",
                    (low_stock_threshold,),
                )
                low_count_row = cur.fetchone() or {}

                cur.execute(
                    "SELECT id, product_code, name, category, price, stock, created_at, updated_at "
                    "FROM products WHERE stock <= %s ORDER BY stock ASC, name ASC LIMIT 20",
                    (low_stock_threshold,),
                )
                low_rows = cur.fetchall()

                cur.execute(
                    "SELECT id, invoice_number, total, cash_received, change_amount, created_at "
                    "FROM transactions ORDER BY created_at DESC, id DESC LIMIT 5"
                )
                recent_rows = cur.fetchall()

            low_products = [
                Product(
                    id=int(r["id"]),
                    product_code=str(r["product_code"]),
                    name=str(r["name"]),
                    category=str(r["category"]),
                    price=Decimal(str(r["price"])).quantize(Decimal("0.01")),
                    stock=int(r["stock"]),
                    created_at=r.get("created_at"),
                    updated_at=r.get("updated_at"),
                )
                for r in low_rows
            ]

            recent_txs = [
                Transaction(
                    id=int(r["id"]),
                    invoice_number=str(r["invoice_number"]),
                    total=Decimal(str(r["total"])).quantize(Decimal("0.01")),
                    cash_received=Decimal(str(r["cash_received"])).quantize(Decimal("0.01")),
                    change_amount=Decimal(str(r["change_amount"])).quantize(Decimal("0.01")),
                    created_at=r.get("created_at"),
                )
                for r in recent_rows
            ]

            return DashboardSummary(
                today_transaction_count=int(today_row.get("tx_count") or 0),
                today_revenue=Decimal(str(today_row.get("total_rev") or "0")).quantize(Decimal("0.01")),
                total_products=int(prod_row.get("prod_count") or 0),
                total_stock=int(prod_row.get("total_stock") or 0),
                low_stock_count=int(low_count_row.get("low_count") or 0),
                low_stock_products=low_products,
                recent_transactions=recent_txs,
            )
        except MySQLError as exc:
            logger.error("get_dashboard_summary gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc
