"""Halaman Dashboard utama yang membaca metrik langsung dari MySQL."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from services.dashboard_service import DashboardService
from services.settings_service import SettingsService
from services.transaction_service import TransactionService
from ui.components import EmptyState, StatCard
from ui.theme import COLORS, FONTS, configure_treeview_tags
from ui.transactions import TransactionDetailDialog
from utils.exceptions import POSError
from utils.formatters import format_datetime, format_rupiah


class DashboardView(tk.Frame):
    """Dashboard ringkasan penjualan harian, produk, stok menipis, dan transaksi terbaru."""

    def __init__(
        self,
        parent: tk.Misc,
        dashboard_service: DashboardService,
        transaction_service: TransactionService,
        settings_service: SettingsService,
        on_navigate: Callable[[str], None],
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._dash_service = dashboard_service
        self._tx_service = transaction_service
        self._settings_service = settings_service
        self._on_navigate = on_navigate
        self._notify = notify
        self._recent_ids: dict[str, int] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # Header + Tombol Cepat
        header = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        title_box = tk.Frame(header, bg=COLORS["bg"])
        title_box.grid(row=0, column=0, sticky="w")
        tk.Label(
            title_box,
            text="Dashboard Ringkasan",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            title_box,
            text="Ringkasan transaksi hari ini, total stok persediaan, dan peringatan stok menipis.",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        quick_bar = tk.Frame(header, bg=COLORS["bg"])
        quick_bar.grid(row=0, column=1, sticky="e")
        ttk.Button(
            quick_bar,
            text="Buka Kasir (F2)",
            style="Primary.TButton",
            command=lambda: self._on_navigate("cashier"),
        ).pack(side="left")
        ttk.Button(
            quick_bar,
            text="Kelola Produk (F3)",
            style="Secondary.TButton",
            command=lambda: self._on_navigate("products"),
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            quick_bar,
            text="Refresh",
            style="Secondary.TButton",
            command=self.refresh,
        ).pack(side="left", padx=(8, 0))

        # 4 Kartu KPI
        kpi_row = tk.Frame(self, bg=COLORS["bg"], padx=24)
        kpi_row.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        for col in range(4):
            kpi_row.columnconfigure(col, weight=1, uniform="kpi")

        self._card_tx = StatCard(kpi_row, "Transaksi Hari Ini", "0", "Total struk terjual hari ini", COLORS["accent"])
        self._card_tx.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self._card_rev = StatCard(kpi_row, "Pendapatan Hari Ini", "Rp 0", "Akumulasi omzet tunai hari ini", COLORS["success"])
        self._card_rev.grid(row=0, column=1, sticky="nsew", padx=5)

        self._card_prod = StatCard(kpi_row, "Jumlah Produk", "0", "Total item aktif di katalog", COLORS["sidebar"])
        self._card_prod.grid(row=0, column=2, sticky="nsew", padx=5)

        self._card_stock = StatCard(kpi_row, "Total Stok Produk", "0", "0 produk stok menipis (<= 5)", COLORS["warning"])
        self._card_stock.grid(row=0, column=3, sticky="nsew", padx=(10, 0))

        # Bagian Bawah: 2 Kolom (Transaksi Terbaru & Stok Menipis)
        bottom = tk.Frame(self, bg=COLORS["bg"], padx=24)
        bottom.grid(row=2, column=0, sticky="nsew", pady=(0, 22))
        bottom.columnconfigure(0, weight=3)
        bottom.columnconfigure(1, weight=2)
        bottom.rowconfigure(0, weight=1)

        # Panel Kiri: Transaksi Terbaru
        tx_card = tk.Frame(
            bottom,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        tx_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tx_card.columnconfigure(0, weight=1)
        tx_card.rowconfigure(1, weight=1)

        tx_head = tk.Frame(tx_card, bg=COLORS["surface"], padx=16, pady=12)
        tx_head.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            tx_head,
            text="Riwayat Transaksi Terbaru",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
        ).pack(side="left")
        ttk.Button(
            tx_head,
            text="Lihat Semua →",
            style="Small.TButton",
            command=lambda: self._on_navigate("transactions"),
        ).pack(side="right")

        tx_cols = ("invoice", "time", "total", "cash")
        self._recent_tree = ttk.Treeview(tx_card, columns=tx_cols, show="headings", selectmode="browse")
        self._recent_tree.heading("invoice", text="No. Invoice")
        self._recent_tree.heading("time", text="Waktu")
        self._recent_tree.heading("total", text="Total")
        self._recent_tree.heading("cash", text="Tunai")
        self._recent_tree.column("invoice", width=165, anchor="w")
        self._recent_tree.column("time", width=130, anchor="center")
        self._recent_tree.column("total", width=120, anchor="e")
        self._recent_tree.column("cash", width=120, anchor="e")
        configure_treeview_tags(self._recent_tree)

        tx_scroll = ttk.Scrollbar(tx_card, orient="vertical", command=self._recent_tree.yview)
        self._recent_tree.configure(yscrollcommand=tx_scroll.set)
        self._recent_tree.grid(row=1, column=0, sticky="nsew")
        tx_scroll.grid(row=1, column=1, sticky="ns")
        self._recent_tree.bind("<Double-1>", lambda _e: self._open_recent_detail())

        self._tx_empty = EmptyState(
            tx_card,
            "Belum ada transaksi",
            "Transaksi yang diproses dari halaman Kasir akan muncul di sini.",
        )

        # Panel Kanan: Stok Menipis
        low_card = tk.Frame(
            bottom,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        low_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        low_card.columnconfigure(0, weight=1)
        low_card.rowconfigure(1, weight=1)

        low_head = tk.Frame(low_card, bg=COLORS["surface"], padx=16, pady=12)
        low_head.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            low_head,
            text="Produk Stok Menipis (<= 5)",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
        ).pack(side="left")
        ttk.Button(
            low_head,
            text="Restok →",
            style="Small.TButton",
            command=lambda: self._on_navigate("products"),
        ).pack(side="right")

        low_cols = ("code", "name", "stock")
        self._low_tree = ttk.Treeview(low_card, columns=low_cols, show="headings", selectmode="browse")
        self._low_tree.heading("code", text="Kode")
        self._low_tree.heading("name", text="Nama Produk")
        self._low_tree.heading("stock", text="Sisa")
        self._low_tree.column("code", width=95, anchor="w")
        self._low_tree.column("name", width=190, anchor="w")
        self._low_tree.column("stock", width=65, anchor="center")
        configure_treeview_tags(self._low_tree)

        low_scroll = ttk.Scrollbar(low_card, orient="vertical", command=self._low_tree.yview)
        self._low_tree.configure(yscrollcommand=low_scroll.set)
        self._low_tree.grid(row=1, column=0, sticky="nsew")
        low_scroll.grid(row=1, column=1, sticky="ns")

        self._low_empty = EmptyState(
            low_card,
            "Semua stok aman",
            "Tidak ada produk dengan stok di bawah atau sama dengan 5 unit.",
        )

    def refresh(self) -> None:
        try:
            summary = self._dash_service.get_dashboard_summary()
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        self._card_tx.set_data(
            str(summary.today_transaction_count),
            "Total struk terjual hari ini",
        )
        self._card_rev.set_data(
            format_rupiah(summary.today_revenue),
            "Akumulasi omzet tunai hari ini",
        )
        self._card_prod.set_data(
            str(summary.total_products),
            "Total item aktif di katalog",
        )
        low_accent = COLORS["danger"] if summary.low_stock_count > 0 else COLORS["success"]
        self._card_stock.set_data(
            f"{summary.total_stock:,}".replace(",", "."),
            f"{summary.low_stock_count} produk stok menipis (<= 5)",
            accent_color=low_accent,
        )

        # Render Transaksi Terbaru
        for item in self._recent_tree.get_children():
            self._recent_tree.delete(item)
        self._recent_ids.clear()

        if not summary.recent_transactions:
            self._tx_empty.place(relx=0.5, rely=0.56, anchor="center")
        else:
            self._tx_empty.place_forget()

        for idx, tx in enumerate(summary.recent_transactions):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            iid = f"tx_{tx.id}"
            if tx.id is not None:
                self._recent_ids[iid] = tx.id
            self._recent_tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    tx.invoice_number,
                    format_datetime(tx.created_at),
                    format_rupiah(tx.total),
                    format_rupiah(tx.cash_received),
                ),
                tags=(tag,),
            )

        # Render Stok Menipis
        for item in self._low_tree.get_children():
            self._low_tree.delete(item)

        if not summary.low_stock_products:
            self._low_empty.place(relx=0.5, rely=0.56, anchor="center")
        else:
            self._low_empty.place_forget()

        for prod in summary.low_stock_products:
            tag = "outofstock" if prod.stock == 0 else "lowstock"
            self._low_tree.insert(
                "",
                "end",
                values=(prod.product_code, prod.name, prod.stock),
                tags=(tag,),
            )

    def _open_recent_detail(self) -> None:
        sel = self._recent_tree.selection()
        if not sel:
            return
        tx_id = self._recent_ids.get(sel[0])
        if not tx_id:
            return
        try:
            full_tx = self._tx_service.get_transaction_detail(tx_id)
            TransactionDetailDialog(self, full_tx, self._settings_service, notify=self._notify)
        except POSError as exc:
            messagebox.showerror("Gagal Memuat Detail", str(exc), parent=self)
