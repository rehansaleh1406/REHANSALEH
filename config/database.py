"""Konfigurasi database terpisah dan manajer koneksi MySQL (XAMPP)."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Iterator

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector.abstracts import MySQLConnectionAbstract
from mysql.connector.cursor import MySQLCursorAbstract

from utils.exceptions import DatabaseConnectionError, DatabaseNotFoundError
from utils.logger import get_logger
from utils.paths import get_db_config_path

logger = get_logger("database")


@dataclass(slots=True)
class DatabaseConfig:
    host: str = "localhost"
    port: int = 3306
    database: str = "kasir_sederhana"
    user: str = "root"
    password: str = ""

    @classmethod
    def load(cls, config_path: Path | None = None) -> "DatabaseConfig":
        """Muat konfigurasi dengan urutan prioritas: ENV > db_config.json > default XAMPP."""
        cfg = cls()
        target = config_path or get_db_config_path()
        if target.exists():
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
                cfg.host = str(data.get("host", cfg.host)).strip() or cfg.host
                cfg.port = int(data.get("port", cfg.port))
                cfg.database = str(data.get("database", cfg.database)).strip() or cfg.database
                cfg.user = str(data.get("user", cfg.user)).strip() or cfg.user
                cfg.password = str(data.get("password", cfg.password))
            except (OSError, ValueError, TypeError) as exc:
                logger.warning("Gagal membaca konfigurasi %s: %s", target, exc)

        if env_host := os.environ.get("KASIR_DB_HOST"):
            cfg.host = env_host.strip()
        if env_port := os.environ.get("KASIR_DB_PORT"):
            try:
                cfg.port = int(env_port)
            except ValueError:
                logger.warning("Nilai KASIR_DB_PORT tidak valid, menggunakan port %d", cfg.port)
        if env_db := os.environ.get("KASIR_DB_NAME"):
            cfg.database = env_db.strip()
        if env_user := os.environ.get("KASIR_DB_USER"):
            cfg.user = env_user.strip()
        if "KASIR_DB_PASSWORD" in os.environ:
            cfg.password = os.environ["KASIR_DB_PASSWORD"]

        return cfg

    def save(self, config_path: Path | None = None) -> Path:
        target = config_path or get_db_config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password,
        }
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return target


def translate_mysql_error(exc: MySQLError, db_name: str) -> DatabaseConnectionError:
    """Ubah error teknis MySQL menjadi pesan ramah pengguna tanpa membocorkan kredensial."""
    errno = getattr(exc, "errno", None)
    if errno in (2002, 2003, 2005, 2006, 2013):
        return DatabaseConnectionError(
            "Tidak dapat terhubung ke server MySQL. "
            "Pastikan layanan MySQL di XAMPP Control Panel sudah berjalan."
        )
    if errno == 1049:
        return DatabaseNotFoundError(
            f"Database '{db_name}' belum tersedia. "
            "Silakan buat database dan impor file database/kasir_sederhana.sql melalui phpMyAdmin."
        )
    if errno == 1045:
        return DatabaseConnectionError(
            "Akses database ditolak (username atau password tidak sesuai). "
            "Periksa pengaturan koneksi database Anda."
        )
    return DatabaseConnectionError(
        "Terjadi gangguan koneksi ke database MySQL. Periksa status MySQL di XAMPP."
    )


class DatabaseManager:
    """Mengelola koneksi MySQL, rekoneksi otomatis, dan transaksi ACID InnoDB."""

    def __init__(self, config: DatabaseConfig | None = None, config_path: Path | None = None) -> None:
        self._config_path = config_path
        self._config = config or DatabaseConfig.load(config_path=config_path)
        self._conn: MySQLConnectionAbstract | None = None

    @property
    def config(self) -> DatabaseConfig:
        return self._config

    def reload_config(self, new_config: DatabaseConfig | None = None) -> None:
        self.close()
        self._config = new_config or DatabaseConfig.load(config_path=self._config_path)

    def update_config(
        self,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        persist: bool = True,
    ) -> DatabaseConfig:
        cfg = DatabaseConfig(
            host=host.strip() or "localhost",
            port=int(port),
            database=database.strip() or "kasir_sederhana",
            user=user.strip() or "root",
            password=password,
        )
        if persist:
            cfg.save(config_path=self._config_path)
        self.reload_config(cfg)
        return cfg

    def _open_connection(self) -> MySQLConnectionAbstract:
        try:
            conn = mysql.connector.connect(
                host=self._config.host,
                port=self._config.port,
                database=self._config.database,
                user=self._config.user,
                password=self._config.password,
                use_pure=True,
                autocommit=True,
                connection_timeout=5,
                charset="utf8mb4",
            )
            return conn
        except MySQLError as exc:
            logger.error(
                "Gagal terhubung ke MySQL (%s:%s/%s, user=%s, errno=%s)",
                self._config.host,
                self._config.port,
                self._config.database,
                self._config.user,
                getattr(exc, "errno", "unknown"),
            )
            raise translate_mysql_error(exc, self._config.database) from exc

    def _ensure_connection(self) -> MySQLConnectionAbstract:
        if self._conn is None:
            self._conn = self._open_connection()
            return self._conn

        try:
            if not self._conn.is_connected():
                self._conn.ping(reconnect=True, attempts=1, delay=0)
            else:
                self._conn.ping(reconnect=False)
            return self._conn
        except MySQLError as exc:
            logger.warning("Koneksi MySQL terputus (errno=%s), mencoba menyambung ulang.", getattr(exc, "errno", "unknown"))
            self.close()
            self._conn = self._open_connection()
            return self._conn

    @contextmanager
    def get_cursor(self, dictionary: bool = True) -> Iterator[MySQLCursorAbstract]:
        """Menyediakan cursor untuk query terparameterisasi dalam mode autocommit."""
        conn = self._ensure_connection()
        if not conn.autocommit:
            conn.autocommit = True
        cursor = conn.cursor(dictionary=dictionary)
        try:
            yield cursor
        except MySQLError as exc:
            if getattr(exc, "errno", None) in (2006, 2013):
                logger.warning("Koneksi terputus saat eksekusi query, mereset koneksi.")
                self.close()
            raise
        finally:
            try:
                cursor.close()
            except Exception:
                pass

    @contextmanager
    def transaction(self, dictionary: bool = True) -> Iterator[tuple[MySQLConnectionAbstract, MySQLCursorAbstract]]:
        """Menjalankan beberapa query dalam satu transaksi InnoDB (commit/rollback otomatis)."""
        conn = self._ensure_connection()
        cursor: MySQLCursorAbstract | None = None
        try:
            if conn.in_transaction:
                conn.rollback()
            conn.autocommit = False
            cursor = conn.cursor(dictionary=dictionary)
            yield conn, cursor
            conn.commit()
        except Exception:
            try:
                if conn.is_connected():
                    conn.rollback()
            except Exception as rb_exc:
                logger.error("Gagal melakukan rollback transaksi: %s", rb_exc)
            raise
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass
            try:
                if conn.is_connected():
                    conn.autocommit = True
            except Exception:
                self.close()

    def test_connection(self, candidate: DatabaseConfig | None = None) -> tuple[bool, str]:
        """Menguji koneksi MySQL tanpa mengubah koneksi aktif saat candidate diberikan."""
        cfg = candidate or self._config
        conn = None
        try:
            conn = mysql.connector.connect(
                host=cfg.host,
                port=cfg.port,
                database=cfg.database,
                user=cfg.user,
                password=cfg.password,
                use_pure=True,
                autocommit=True,
                connection_timeout=4,
                charset="utf8mb4",
            )
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            cur.close()
            return True, f"Terhubung ke MySQL ({cfg.host}:{cfg.port}/{cfg.database})."
        except MySQLError as exc:
            friendly = translate_mysql_error(exc, cfg.database)
            return False, str(friendly)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def close(self) -> None:
        if self._conn is not None:
            try:
                if self._conn.is_connected():
                    self._conn.close()
            except Exception:
                pass
            finally:
                self._conn = None
