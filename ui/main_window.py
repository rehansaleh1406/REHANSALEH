"""Jendela utama aplikasi desktop Kasir Sederhana dengan sidebar navigasi."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from config.database import DatabaseManager
from services.dashboard_service import DashboardService
from services.product_service import ProductService
from services.settings_service import SettingsService
from services.transaction_service import TransactionService
from ui.cashier import CashierView
from ui.components import DatabaseConfigDialog, ToastNotification
from ui.dashboard import DashboardView
from ui.products import ProductsView
from ui.settings import SettingsView
from ui.theme import COLORS, FONTS, apply_app_theme
from ui.transactions import TransactionsView
from utils.logger import get_logger
from utils.paths import get_assets_dir

logger = get_logger("main_window")


class KasirApp(tk.Tk):
    """Jendela root Tkinter untuk Kasir Sederhana."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        super().__init__()
        self.db = db or DatabaseManager()
        self.product_service = ProductService(self.db)
        self.transaction_service = TransactionService(self.db)
        self.dashboard_service = DashboardService(self.db)
        self.settings_service = SettingsService(self.db)

        self.title("Kasir Sederhana")
        self.geometry("1320x780")
        self.minsize(1024, 640)
        self.configure(bg=COLORS["bg"])

        icon_path = get_assets_dir() / "app_icon.ico"
        if icon_path.exists():
            try:
                self.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass

        apply_app_theme(self)
        self.report_callback_exception = self._handle_tk_exception  # type: ignore[method-assign]

        self._active_key = "dashboard"
        self._nav_buttons: dict[str, tk.Button] = {}
        self._views: dict[str, tk.Frame] = {}

        self._build_shell()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.check_db_and_refresh()
        self.show_view("dashboard")

    def _build_shell(self) -> None:
        self.columnconfigure(0, weight=0, minsize=225)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # Sidebar Kiri
        sidebar = tk.Frame(self, bg=COLORS["sidebar"], width=225)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand_box = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=18, pady=20)
        brand_box.pack(fill="x")
        tk.Label(
            brand_box,
            text="Kasir Sederhana",
            bg=COLORS["sidebar"],
            fg=COLORS["sidebar_text"],
            font=("Segoe UI", 15, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand_box,
            text="Sistem Kasir Desktop",
            bg=COLORS["sidebar"],
            fg=COLORS["sidebar_muted"],
            font=FONTS["xs"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Frame(sidebar, bg="#1E293B", height=1).pack(fill="x", padx=14, pady=(0, 12))

        nav_items = [
            ("dashboard", "Dashboard", "F1"),
            ("cashier", "Kasir", "F2"),
            ("products", "Produk", "F3"),
            ("transactions", "Riwayat Transaksi", "F4"),
            ("settings", "Pengaturan", ""),
        ]
        for key, label, shortcut in nav_items:
            text = f"  {label}" if not shortcut else f"  {label}   [{shortcut}]"
            btn = tk.Button(
                sidebar,
                text=text,
                bg=COLORS["sidebar"],
                fg=COLORS["sidebar_muted"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground=COLORS["sidebar_text"],
                relief="flat",
                bd=0,
                anchor="w",
                padx=14,
                pady=11,
                font=FONTS["sm"],
                cursor="hand2",
                command=lambda k=key: self.show_view(k),
            )
            btn.pack(fill="x", padx=10, pady=3)
            btn.bind("<Enter>", lambda _e, b=btn, k=key: self._on_nav_hover(b, k, True))
            btn.bind("<Leave>", lambda _e, b=btn, k=key: self._on_nav_hover(b, k, False))
            self._nav_buttons[key] = btn

        # Footer Status Database di Sidebar
        db_footer = tk.Frame(sidebar, bg="#0B1220", padx=14, pady=12)
        db_footer.pack(side="bottom", fill="x")

        self._db_status_lbl = tk.Label(
            db_footer,
            text="MySQL: Memeriksa...",
            bg="#0B1220",
            fg=COLORS["sidebar_muted"],
            font=FONTS["xs"],
            anchor="w",
            wraplength=195,
            justify="left",
        )
        self._db_status_lbl.pack(fill="x", pady=(0, 8))

        tk.Button(
            db_footer,
            text="Konfigurasi DB",
            bg=COLORS["sidebar_hover"],
            fg=COLORS["sidebar_text"],
            activebackground=COLORS["accent"],
            activeforeground=COLORS["on_accent"],
            relief="flat",
            bd=0,
            pady=6,
            font=FONTS["xs"],
            cursor="hand2",
            command=self._open_db_config,
        ).pack(fill="x")

        # Konten Utama Kanan
        right_shell = tk.Frame(self, bg=COLORS["bg"])
        right_shell.grid(row=0, column=1, sticky="nsew")
        right_shell.columnconfigure(0, weight=1)
        right_shell.rowconfigure(1, weight=1)

        # Banner Peringatan jika MySQL Offline (tersembunyi saat terhubung)
        self._offline_banner = tk.Frame(right_shell, bg=COLORS["warning_bg"], padx=18, pady=10)
        self._offline_msg_lbl = tk.Label(
            self._offline_banner,
            text="",
            bg=COLORS["warning_bg"],
            fg=COLORS["warning"],
            font=FONTS["sm"],
            anchor="w",
        )
        self._offline_msg_lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(
            self._offline_banner,
            text="Atur Koneksi DB",
            style="Small.TButton",
            command=self._open_db_config,
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            self._offline_banner,
            text="Coba Sambungkan Ulang",
            style="Primary.TButton",
            command=self._retry_db,
        ).pack(side="right")

        self._content = tk.Frame(right_shell, bg=COLORS["bg"])
        self._content.grid(row=1, column=0, sticky="nsew")
        self._content.columnconfigure(0, weight=1)
        self._content.rowconfigure(0, weight=1)

        self._toast = ToastNotification(self)

        # Inisialisasi 5 Halaman
        self._views["dashboard"] = DashboardView(
            self._content,
            self.dashboard_service,
            self.transaction_service,
            self.settings_service,
            on_navigate=self.show_view,
            notify=self.notify,
        )
        self._views["cashier"] = CashierView(
            self._content,
            self.product_service,
            self.transaction_service,
            self.settings_service,
            notify=self.notify,
            on_checkout_success=self._on_sale_completed,
        )
        self._views["products"] = ProductsView(
            self._content,
            self.product_service,
            notify=self.notify,
        )
        self._views["transactions"] = TransactionsView(
            self._content,
            self.transaction_service,
            self.settings_service,
            notify=self.notify,
        )
        self._views["settings"] = SettingsView(
            self._content,
            self.settings_service,
            self.db,
            notify=self.notify,
            on_db_reconfigured=self._retry_db,
        )

        for view in self._views.values():
            view.grid(row=0, column=0, sticky="nsew")

    def _bind_shortcuts(self) -> None:
        self.bind("<F1>", lambda _e: self.show_view("dashboard"))
        self.bind("<F2>", lambda _e: self.show_view("cashier"))
        self.bind("<F3>", lambda _e: self.show_view("products"))
        self.bind("<F4>", lambda _e: self.show_view("transactions"))
        self.bind("<F5>", lambda _e: self.refresh_active_view())
        self.bind("<F9>", lambda _e: self._shortcut_checkout())

    def _shortcut_checkout(self) -> None:
        if self._active_key == "cashier":
            cashier: CashierView = self._views["cashier"]  # type: ignore[assignment]
            cashier.checkout()

    def _on_nav_hover(self, btn: tk.Button, key: str, entering: bool) -> None:
        if key == self._active_key:
            return
        if entering:
            btn.configure(bg=COLORS["sidebar_hover"], fg=COLORS["sidebar_text"])
        else:
            btn.configure(bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"])

    def show_view(self, key: str) -> None:
        if key not in self._views:
            return
        self._active_key = key
        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(bg=COLORS["accent"], fg=COLORS["on_accent"], font=FONTS["md_bold"])
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"], font=FONTS["sm"])
        self._views[key].tkraise()
        self.refresh_active_view()

    def refresh_active_view(self) -> None:
        view = self._views.get(self._active_key)
        if view and hasattr(view, "refresh"):
            view.refresh()

    def _on_sale_completed(self) -> None:
        dash = self._views.get("dashboard")
        if dash and hasattr(dash, "refresh"):
            dash.refresh()

    def notify(self, message: str, level: str = "info") -> None:
        self._toast.show(message, level=level)

    def check_db_and_refresh(self) -> bool:
        ok, msg = self.db.test_connection()
        if ok:
            cfg = self.db.config
            self._db_status_lbl.configure(
                text=f"MySQL Terhubung\n{cfg.host}:{cfg.port}/{cfg.database}",
                fg="#4ADE80",
            )
            self._offline_banner.grid_forget()
            return True
        self._db_status_lbl.configure(
            text="MySQL Terputus\nPeriksa XAMPP / Konfigurasi",
            fg="#FCA5A5",
        )
        self._offline_msg_lbl.configure(text=msg)
        self._offline_banner.grid(row=0, column=0, sticky="ew")
        return False

    def _retry_db(self) -> None:
        if self.check_db_and_refresh():
            self.notify("Berhasil terhubung ke database MySQL.", "success")
            self.refresh_active_view()
        else:
            self.notify("Belum dapat terhubung ke MySQL XAMPP.", "error")

    def _open_db_config(self) -> None:
        DatabaseConfigDialog(self, self.db, on_saved=self._retry_db)

    def _handle_tk_exception(self, exc_type, exc_value, exc_tb) -> None:
        logger.error("Unhandled Tkinter exception", exc_info=(exc_type, exc_value, exc_tb))
        messagebox.showerror(
            "Kesalahan Aplikasi",
            "Terjadi gangguan internal pada aplikasi. Detail teknis telah dicatat ke file log.",
            parent=self,
        )

    def _on_close(self) -> None:
        self.db.close()
        self.destroy()
