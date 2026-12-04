"""Halaman Riwayat Transaksi dan modal detail transaksi (tanpa fitur hapus)."""

from __future__ import annotations

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from models.transaction import Transaction
from services.settings_service import SettingsService
from services.transaction_service import TransactionService
from ui.components import EmptyState, ReceiptPreviewDialog, center_modal
from ui.theme import COLORS, FONTS, configure_treeview_tags
from utils.exceptions import POSError
from utils.formatters import format_datetime_full, format_rupiah
from utils.validators import validate_date_str


class TransactionDetailDialog(tk.Toplevel):
    """Modal rincian produk dalam satu transaksi dan tombol cetak/preview struk."""

    def __init__(
        self,
        parent: tk.Misc,
        transaction: Transaction,
        settings_service: SettingsService,
        notify: Callable[[str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._tx = transaction
        self._settings_service = settings_service
        self._notify = notify

        self.title(f"Detail Transaksi - {transaction.invoice_number}")
        self.configure(bg=COLORS["surface"])
        self.minsize(640, 480)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        header = tk.Frame(self, bg=COLORS["surface"], padx=20, pady=14)
        header.pack(fill="x")

        tk.Label(
            header,
            text=transaction.invoice_number,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            header,
            text=f"Waktu Transaksi: {format_datetime_full(transaction.created_at)}",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        ttk.Separator(self, orient="horizontal").pack(fill="x")

        body = tk.Frame(self, bg=COLORS["surface"], padx=20, pady=14)
        body.pack(fill="both", expand=True)

        cols = ("product_name", "price", "quantity", "subtotal")
        tree = ttk.Treeview(body, columns=cols, show="headings", height=9)
        tree.heading("product_name", text="Nama Produk")
        tree.heading("price", text="Harga Satuan")
        tree.heading("quantity", text="Qty")
        tree.heading("subtotal", text="Subtotal")

        tree.column("product_name", width=260, anchor="w")
        tree.column("price", width=120, anchor="e")
        tree.column("quantity", width=70, anchor="center")
        tree.column("subtotal", width=130, anchor="e")
        configure_treeview_tags(tree)

        scroll = ttk.Scrollbar(body, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        for idx, item in enumerate(transaction.details):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            tree.insert(
                "",
                "end",
                values=(
                    item.product_name,
                    format_rupiah(item.price),
                    item.quantity,
                    format_rupiah(item.subtotal),
                ),
                tags=(tag,),
            )

        summary = tk.Frame(self, bg=COLORS["surface_alt"], padx=20, pady=12)
        summary.pack(fill="x")
        summary.columnconfigure(1, weight=1)

        rows = [
            ("Total Pembayaran", format_rupiah(transaction.total), FONTS["lg_bold"], COLORS["text"]),
            ("Uang Tunai Diterima", format_rupiah(transaction.cash_received), FONTS["base"], COLORS["text"]),
            ("Uang Kembalian", format_rupiah(transaction.change_amount), FONTS["md_bold"], COLORS["success"]),
        ]
        for r_idx, (lbl, val, fnt, col) in enumerate(rows):
            tk.Label(summary, text=lbl, bg=COLORS["surface_alt"], fg=COLORS["text_muted"], font=FONTS["sm"]).grid(
                row=r_idx, column=0, sticky="w", pady=2
            )
            tk.Label(summary, text=val, bg=COLORS["surface_alt"], fg=col, font=fnt).grid(
                row=r_idx, column=1, sticky="e", pady=2
            )

        footer = tk.Frame(self, bg=COLORS["surface"], padx=20, pady=12)
        footer.pack(fill="x")
        ttk.Button(
            footer,
            text="Preview / Cetak Struk",
            style="Primary.TButton",
            command=self._open_receipt,
        ).pack(side="left")
        ttk.Button(
            footer,
            text="Tutup",
            style="Secondary.TButton",
            command=self.destroy,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        center_modal(self, parent.winfo_toplevel(), 680, 520)

    def _open_receipt(self) -> None:
        try:
            settings = self._settings_service.get_settings()
            ReceiptPreviewDialog(self, self._tx, settings, notify=self._notify)
        except POSError as exc:
            messagebox.showerror("Gagal Memuat Pengaturan", str(exc), parent=self)


class TransactionsView(tk.Frame):
    """Halaman Riwayat Transaksi dengan pencarian invoice, filter tanggal, dan detail."""

    def __init__(
        self,
        parent: tk.Misc,
        transaction_service: TransactionService,
        settings_service: SettingsService,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._tx_service = transaction_service
        self._settings_service = settings_service
        self._notify = notify
        self._rows_by_iid: dict[str, Transaction] = {}

        self._search_var = tk.StringVar()
        self._from_var = tk.StringVar()
        self._to_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Riwayat Transaksi",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            header,
            text="Pantau seluruh penjualan yang telah selesai. Transaksi tersimpan permanen untuk menjaga integritas laporan.",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        # Bar Filter
        filter_card = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        filter_card.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 14))

        tk.Label(filter_card, text="No. Invoice:", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).pack(side="left")
        search_entry = ttk.Entry(filter_card, textvariable=self._search_var, width=22)
        search_entry.pack(side="left", padx=(6, 14))
        search_entry.bind("<Return>", lambda _e: self.refresh())

        tk.Label(filter_card, text="Dari (YYYY-MM-DD):", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).pack(side="left")
        from_entry = ttk.Entry(filter_card, textvariable=self._from_var, width=13)
        from_entry.pack(side="left", padx=(6, 12))
        from_entry.bind("<Return>", lambda _e: self.refresh())

        tk.Label(filter_card, text="Sampai:", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).pack(side="left")
        to_entry = ttk.Entry(filter_card, textvariable=self._to_var, width=13)
        to_entry.pack(side="left", padx=(6, 12))
        to_entry.bind("<Return>", lambda _e: self.refresh())

        ttk.Button(filter_card, text="Terapkan", style="Primary.TButton", command=self.refresh).pack(side="left")
        ttk.Button(filter_card, text="Hari Ini", style="Secondary.TButton", command=self._filter_today).pack(side="left", padx=(8, 0))
        ttk.Button(filter_card, text="7 Hari", style="Secondary.TButton", command=self._filter_7_days).pack(side="left", padx=(6, 0))
        ttk.Button(filter_card, text="Reset", style="Secondary.TButton", command=self._reset_filters).pack(side="left", padx=(6, 0))

        # Tabel Card
        table_card = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        table_card.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 12))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)

        cols = ("invoice", "created_at", "total", "cash", "change")
        self._tree = ttk.Treeview(table_card, columns=cols, show="headings", selectmode="browse")
        self._tree.heading("invoice", text="Nomor Invoice")
        self._tree.heading("created_at", text="Tanggal & Waktu")
        self._tree.heading("total", text="Total Belanja")
        self._tree.heading("cash", text="Uang Tunai")
        self._tree.heading("change", text="Kembalian")

        self._tree.column("invoice", width=210, anchor="w")
        self._tree.column("created_at", width=190, anchor="center")
        self._tree.column("total", width=160, anchor="e")
        self._tree.column("cash", width=160, anchor="e")
        self._tree.column("change", width=160, anchor="e")
        configure_treeview_tags(self._tree)

        scroll = ttk.Scrollbar(table_card, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._tree.bind("<Double-1>", lambda _e: self._open_selected_detail())

        self._empty = EmptyState(
            table_card,
            "Belum ada transaksi",
            "Tidak ada data transaksi yang sesuai filter saat ini.",
        )

        # Ringkasan Bawah
        bottom_bar = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=12,
        )
        bottom_bar.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))

        self._summary_lbl = tk.Label(
            bottom_bar,
            text="Total Transaksi: 0  |  Total Pendapatan: Rp 0",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["md_bold"],
        )
        self._summary_lbl.pack(side="left")

        ttk.Button(
            bottom_bar,
            text="Lihat Detail & Struk",
            style="Primary.TButton",
            command=self._open_selected_detail,
        ).pack(side="right")

    def _filter_today(self) -> None:
        today_str = date.today().isoformat()
        self._from_var.set(today_str)
        self._to_var.set(today_str)
        self.refresh()

    def _filter_7_days(self) -> None:
        today = date.today()
        self._from_var.set((today - timedelta(days=6)).isoformat())
        self._to_var.set(today.isoformat())
        self.refresh()

    def _reset_filters(self) -> None:
        self._search_var.set("")
        self._from_var.set("")
        self._to_var.set("")
        self.refresh()

    def refresh(self) -> None:
        try:
            d_from = validate_date_str(self._from_var.get())
            d_to = validate_date_str(self._to_var.get())
            txs, count, revenue = self._tx_service.list_transactions(
                search_invoice=self._search_var.get(),
                date_from=d_from,
                date_to=d_to,
            )
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        for item in self._tree.get_children():
            self._tree.delete(item)
        self._rows_by_iid.clear()

        if not txs:
            self._empty.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self._empty.place_forget()

        for idx, tx in enumerate(txs):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            iid = str(tx.id)
            self._rows_by_iid[iid] = tx
            self._tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    tx.invoice_number,
                    format_datetime_full(tx.created_at),
                    format_rupiah(tx.total),
                    format_rupiah(tx.cash_received),
                    format_rupiah(tx.change_amount),
                ),
                tags=(tag,),
            )

        self._summary_lbl.configure(
            text=f"Total Transaksi: {count}  |  Total Pendapatan: {format_rupiah(revenue)}"
        )

    def _open_selected_detail(self) -> None:
        sel = self._tree.selection()
        if not sel:
            self._notify("Pilih salah satu transaksi terlebih dahulu.", "warning")
            return
        tx = self._rows_by_iid.get(sel[0])
        if not tx or tx.id is None:
            return
        try:
            full_tx = self._tx_service.get_transaction_detail(tx.id)
            TransactionDetailDialog(self, full_tx, self._settings_service, notify=self._notify)
        except POSError as exc:
            messagebox.showerror("Gagal Memuat Detail", str(exc), parent=self)
