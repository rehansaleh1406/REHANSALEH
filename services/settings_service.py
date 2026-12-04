"""Layanan pengaturan toko yang disimpan di tabel settings MySQL."""

from __future__ import annotations

from mysql.connector import Error as MySQLError

from config.database import DatabaseManager, translate_mysql_error
from models.settings import StoreSettings
from utils.logger import get_logger
from utils.validators import validate_settings_input

logger = get_logger("settings_service")


class SettingsService:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get_settings(self) -> StoreSettings:
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(
                    "SELECT id, store_name, store_address, store_phone, receipt_footer "
                    "FROM settings WHERE id = 1"
                )
                row = cur.fetchone()
                if not row:
                    defaults = StoreSettings()
                    cur.execute(
                        "INSERT IGNORE INTO settings "
                        "(id, store_name, store_address, store_phone, receipt_footer) "
                        "VALUES (1, %s, %s, %s, %s)",
                        (
                            defaults.store_name,
                            defaults.store_address,
                            defaults.store_phone,
                            defaults.receipt_footer,
                        ),
                    )
                    return defaults
                return StoreSettings(
                    id=int(row["id"]),
                    store_name=str(row["store_name"]),
                    store_address=str(row["store_address"]),
                    store_phone=str(row["store_phone"]),
                    receipt_footer=str(row["receipt_footer"]),
                )
        except MySQLError as exc:
            logger.error("get_settings gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc

    def update_settings(
        self,
        store_name: str,
        store_address: str,
        store_phone: str,
        receipt_footer: str,
    ) -> StoreSettings:
        name, address, phone, footer = validate_settings_input(
            store_name, store_address, store_phone, receipt_footer
        )
        try:
            with self._db.get_cursor(dictionary=True) as cur:
                cur.execute(
                    "INSERT INTO settings (id, store_name, store_address, store_phone, receipt_footer) "
                    "VALUES (1, %s, %s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE "
                    "store_name = VALUES(store_name), "
                    "store_address = VALUES(store_address), "
                    "store_phone = VALUES(store_phone), "
                    "receipt_footer = VALUES(receipt_footer)",
                    (name, address, phone, footer),
                )
            return self.get_settings()
        except MySQLError as exc:
            logger.error("update_settings gagal: %s", exc)
            raise translate_mysql_error(exc, self._db.config.database) from exc
