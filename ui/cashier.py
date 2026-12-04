"""Halaman Kasir (POS) sebagai fitur utama: katalog kiri, keranjang kanan, pembayaran bawah."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

from models.product import Product
from services.product_service import ProductService
from services.settings_service import SettingsService
from services.transaction_service import CartManager, TransactionService
from ui.components import ConfirmDialog, EmptyState, ReceiptPreviewDialog
from ui.theme import COLORS, FONTS, configure_treeview_tags
from utils.exceptions import POSError
from utils.formatters import format_rupiah, to_decimal


class CashierView(tk.Frame):
    """Terminal kasir dua panel dengan perhitungan Decimal otomatis."""

    def __init__(
        self,
        parent: tk.Misc,
        product_service: ProductService,
        transaction_service: TransactionService,
        settings_service: SettingsService,
        notify: Callable[[str, str], None],
        on_checkout_success: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._product_service = product_service
        self._tx_service = transaction_service
        self._settings_service = settings_service
        self._notify = notify
        self._on_checkout_success = on_checkout_success

        self.cart = CartManager()
        self._catalog_by_iid: dict[str, Product] = {}
        self._search_var = tk.StringVar()
        self._cat_var = tk.StringVar(value="Semua")
        self._cash_var = tk.StringVar()
        self._cash_var.trace_add("write", lambda *_: self._update_payment_summary())

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Header
        header = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=14)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Kasir Penjualan (POS)",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            header,
            text="Pilih produk dari daftar di kiri atau tekan Enter pada kode produk untuk menambah cepat ke keranjang.",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        ttk.Button(
            header,
            text="Refresh Katalog (F5)",
            style="Secondary.TButton",
            command=self.refresh,
        ).grid(row=0, column=1, rowspan=2, sticky="e")

        # Konten Utama 2 Kolom (Kiri Katalog ~56%, Kanan Keranjang + Pembayaran ~44%)
        workspace = tk.Frame(self, bg=COLORS["bg"], padx=24)
        workspace.grid(row=1, column=0, sticky="nsew", pady=(0, 20))
        workspace.columnconfigure(0, weight=58, uniform="pos_cols")
        workspace.columnconfigure(1, weight=42, uniform="pos_cols")
        workspace.rowconfigure(0, weight=1)

        self._build_left_catalog(workspace)
        self._build_right_cart_and_checkout(workspace)

    def _build_left_catalog(self, parent: tk.Misc) -> None:
        left = tk.Frame(
            parent,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)

        # Bar Pencarian
        search_bar = tk.Frame(left, bg=COLORS["surface"], padx=14, pady=12)
        search_bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        search_bar.columnconfigure(1, weight=1)

        tk.Label(search_bar, text="Cari / Kode:", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        self._search_entry = ttk.Entry(search_bar, textvariable=self._search_var)
        self._search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        self._search_entry.bind("<KeyRelease>", lambda _e: self._load_products())
        self._search_entry.bind("<Return>", lambda _e: self._on_search_enter())

        self._cat_combo = ttk.Combobox(
            search_bar,
            textvariable=self._cat_var,
            values=["Semua"],
            state="readonly",
            width=16,
        )
        self._cat_combo.grid(row=0, column=2, sticky="e")
        self._cat_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_products())

        ttk.Separator(left, orient="horizontal").grid(row=1, column=0, columnspan=2, sticky="ew")

        # Tabel Produk Katalog
        cols = ("code", "name", "category", "price", "stock")
        self._catalog_tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self._catalog_tree.heading("code", text="Kode")
        self._catalog_tree.heading("name", text="Nama Produk")
        self._catalog_tree.heading("category", text="Kategori")
        self._catalog_tree.heading("price", text="Harga")
        self._catalog_tree.heading("stock", text="Stok")

        self._catalog_tree.column("code", width=92, anchor="w")
        self._catalog_tree.column("name", width=220, anchor="w")
        self._catalog_tree.column("category", width=105, anchor="w")
        self._catalog_tree.column("price", width=105, anchor="e")
        self._catalog_tree.column("stock", width=65, anchor="center")
        configure_treeview_tags(self._catalog_tree)

        scroll = ttk.Scrollbar(left, orient="vertical", command=self._catalog_tree.yview)
        self._catalog_tree.configure(yscrollcommand=scroll.set)
        self._catalog_tree.grid(row=2, column=0, sticky="nsew")
        scroll.grid(row=2, column=1, sticky="ns")
        self._catalog_tree.bind("<Double-1>", lambda _e: self._add_selected_product())

        self._catalog_empty = EmptyState(
            left,
            "Produk tidak ditemukan",
            "Ubah kata kunci pencarian atau tambahkan produk melalui menu Produk.",
        )

        # Footer Katalog
        cat_footer = tk.Frame(left, bg=COLORS["surface_alt"], padx=14, pady=10)
        cat_footer.grid(row=3, column=0, columnspan=2, sticky="ew")
        tk.Label(
            cat_footer,
            text="Klik dua kali produk untuk langsung menambahkan ke keranjang.",
            bg=COLORS["surface_alt"],
            fg=COLORS["text_muted"],
            font=FONTS["xs"],
        ).pack(side="left")
        ttk.Button(
            cat_footer,
            text="+ Tambah ke Keranjang",
            style="Primary.TButton",
            command=self._add_selected_product,
        ).pack(side="right")

    def _build_right_cart_and_checkout(self, parent: tk.Misc) -> None:
        right = tk.Frame(parent, bg=COLORS["bg"])
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        # Kartu Keranjang Belanja (Atas-Kanan)
        cart_card = tk.Frame(
            right,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        cart_card.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        cart_card.columnconfigure(0, weight=1)
        cart_card.rowconfigure(2, weight=1)

        cart_head = tk.Frame(cart_card, bg=COLORS["surface"], padx=14, pady=11)
        cart_head.grid(row=0, column=0, columnspan=2, sticky="ew")
        self._cart_title_lbl = tk.Label(
            cart_head,
            text="Keranjang Belanja (0 item)",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
        )
        self._cart_title_lbl.pack(side="left")
        ttk.Button(
            cart_head,
            text="Kosongkan",
            style="Small.TButton",
            command=self._clear_cart,
        ).pack(side="right")

        ttk.Separator(cart_card, orient="horizontal").grid(row=1, column=0, columnspan=2, sticky="ew")

        cart_cols = ("name", "price", "qty", "subtotal")
        self._cart_tree = ttk.Treeview(cart_card, columns=cart_cols, show="headings", selectmode="browse")
        self._cart_tree.heading("name", text="Produk")
        self._cart_tree.heading("price", text="Harga")
        self._cart_tree.heading("qty", text="Qty")
        self._cart_tree.heading("subtotal", text="Subtotal")

        self._cart_tree.column("name", width=165, anchor="w")
        self._cart_tree.column("price", width=95, anchor="e")
        self._cart_tree.column("qty", width=55, anchor="center")
        self._cart_tree.column("subtotal", width=110, anchor="e")
        configure_treeview_tags(self._cart_tree)

        cart_scroll = ttk.Scrollbar(cart_card, orient="vertical", command=self._cart_tree.yview)
        self._cart_tree.configure(yscrollcommand=cart_scroll.set)
        self._cart_tree.grid(row=2, column=0, sticky="nsew")
        cart_scroll.grid(row=2, column=1, sticky="ns")
        self._cart_tree.bind("<Double-1>", lambda _e: self._edit_cart_qty())

        self._cart_empty = EmptyState(
            cart_card,
            "Keranjang masih kosong",
            "Pilih produk dari daftar di sebelah kiri untuk memulai transaksi.",
        )

        # Kontrol Kuantitas Keranjang
        qty_bar = tk.Frame(cart_card, bg=COLORS["surface_alt"], padx=12, pady=8)
        qty_bar.grid(row=3, column=0, columnspan=2, sticky="ew")
        ttk.Button(qty_bar, text="− 1", style="Small.TButton", command=lambda: self._step_cart_qty(-1)).pack(side="left")
        ttk.Button(qty_bar, text="+ 1", style="Small.TButton", command=lambda: self._step_cart_qty(1)).pack(side="left", padx=(6, 0))
        ttk.Button(qty_bar, text="Ubah Qty", style="Small.TButton", command=self._edit_cart_qty).pack(side="left", padx=(6, 0))
        ttk.Button(qty_bar, text="Hapus Item", style="Danger.TButton", command=self._remove_cart_item).pack(side="right")

        # Panel Pembayaran Tunai (Bawah-Kanan)
        pay_card = tk.Frame(
            right,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        pay_card.grid(row=1, column=0, sticky="ew")
        pay_card.columnconfigure(1, weight=1)

        tk.Label(
            pay_card,
            text="TOTAL PEMBAYARAN",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        self._total_lbl = tk.Label(
            pay_card,
            text="Rp 0",
            bg=COLORS["surface"],
            fg=COLORS["accent"],
            font=FONTS["display"],
            anchor="e",
        )
        self._total_lbl.grid(row=0, column=1, sticky="e")

        ttk.Separator(pay_card, orient="horizontal").grid(row=1, column=0, columnspan=2, sticky="ew", pady=10)

        tk.Label(
            pay_card,
            text="Uang Tunai Diterima (Rp)",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["md_bold"],
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(0, 6))
        self._cash_entry = ttk.Entry(pay_card, textvariable=self._cash_var, justify="right", font=FONTS["lg_bold"])
        self._cash_entry.grid(row=2, column=1, sticky="ew", padx=(12, 0), pady=(0, 6))
        self._cash_entry.bind("<Return>", lambda _e: self.checkout())

        # Tombol Nominal Cepat Tunai
        preset_row = tk.Frame(pay_card, bg=COLORS["surface"])
        preset_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 10))
        ttk.Button(preset_row, text="Uang Pas", style="Small.TButton", command=self._set_exact_cash).pack(side="left")
        for add_amt, lbl in ((10000, "+10rb"), (20000, "+20rb"), (50000, "+50rb"), (100000, "+100rb")):
            ttk.Button(
                preset_row,
                text=lbl,
                style="Small.TButton",
                command=lambda v=add_amt: self._add_cash_preset(v),
            ).pack(side="left", padx=(6, 0))

        tk.Label(
            pay_card,
            text="KEMBALIAN",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).grid(row=4, column=0, sticky="w")
        self._change_lbl = tk.Label(
            pay_card,
            text="Rp 0",
            bg=COLORS["surface"],
            fg=COLORS["success"],
            font=FONTS["lg_bold"],
            anchor="e",
        )
        self._change_lbl.grid(row=4, column=1, sticky="e")

        self._checkout_btn = ttk.Button(
            pay_card,
            text="Proses Pembayaran & Cetak Struk (F9)",
            style="Success.TButton",
            command=self.checkout,
            state="disabled",
        )
        self._checkout_btn.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(12, 0))

        self._refresh_cart_ui()

    def refresh(self) -> None:
        try:
            categories = self._product_service.list_categories()
            all_products = self._product_service.list_products()
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        self.cart.sync_available_stocks({p.id: p for p in all_products})
        self._refresh_cart_ui()

        current_cat = self._cat_var.get()
        values = ["Semua", *categories]
        self._cat_combo.configure(values=values)
        if current_cat not in values:
            self._cat_var.set("Semua")

        self._load_products()

    def _load_products(self) -> None:
        try:
            products = self._product_service.list_products(
                search=self._search_var.get(),
                category=self._cat_var.get(),
            )
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        for item in self._catalog_tree.get_children():
            self._catalog_tree.delete(item)
        self._catalog_by_iid.clear()

        if not products:
            self._catalog_empty.place(relx=0.5, rely=0.52, anchor="center")
        else:
            self._catalog_empty.place_forget()

        for idx, prod in enumerate(products):
            if prod.stock == 0:
                tag = "outofstock"
            elif prod.stock <= 5:
                tag = "lowstock"
            else:
                tag = "evenrow" if idx % 2 == 0 else "oddrow"

            iid = str(prod.id)
            self._catalog_by_iid[iid] = prod
            self._catalog_tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    prod.product_code,
                    prod.name,
                    prod.category,
                    format_rupiah(prod.price),
                    prod.stock,
                ),
                tags=(tag,),
            )

    def _on_search_enter(self) -> None:
        term = self._search_var.get().strip()
        if not term:
            return
        try:
            exact = self._product_service.get_product_by_code(term)
        except POSError as exc:
            self._notify(str(exc), "error")
            return
        if exact:
            self._add_product_to_cart(exact, 1)
            self._search_var.set("")
            self._load_products()
        else:
            self._load_products()

    def _add_selected_product(self) -> None:
        sel = self._catalog_tree.selection()
        if not sel:
            self._notify("Pilih produk dari daftar di sebelah kiri terlebih dahulu.", "warning")
            return
        prod = self._catalog_by_iid.get(sel[0])
        if prod:
            self._add_product_to_cart(prod, 1)

    def _add_product_to_cart(self, product: Product, qty: int) -> None:
        try:
            self.cart.add_product(product, qty)
            self._refresh_cart_ui()
            self._notify(f"'{product.name}' ditambahkan ke keranjang.", "info")
        except POSError as exc:
            messagebox.showwarning("Stok Tidak Mencukupi", str(exc), parent=self)

    def _selected_cart_pid(self) -> int | None:
        sel = self._cart_tree.selection()
        if not sel:
            self._notify("Pilih item di keranjang terlebih dahulu.", "warning")
            return None
        try:
            return int(sel[0])
        except ValueError:
            return None

    def _step_cart_qty(self, delta: int) -> None:
        pid = self._selected_cart_pid()
        if pid is None:
            return
        current_item = next((i for i in self.cart.items if i.product_id == pid), None)
        if not current_item:
            return
        new_qty = current_item.quantity + delta
        if new_qty <= 0:
            self.cart.remove_product(pid)
            self._refresh_cart_ui()
            return
        try:
            self.cart.update_quantity(pid, new_qty)
            self._refresh_cart_ui()
            self._cart_tree.selection_set(str(pid))
        except POSError as exc:
            messagebox.showwarning("Stok Tidak Mencukupi", str(exc), parent=self)

    def _edit_cart_qty(self) -> None:
        pid = self._selected_cart_pid()
        if pid is None:
            return
        current_item = next((i for i in self.cart.items if i.product_id == pid), None)
        if not current_item:
            return
        new_qty = simpledialog.askinteger(
            "Ubah Jumlah Barang",
            f"Masukkan jumlah untuk '{current_item.product_name}' (maks. {current_item.available_stock}):",
            initialvalue=current_item.quantity,
            minvalue=1,
            parent=self,
        )
        if new_qty is None:
            return
        try:
            self.cart.update_quantity(pid, new_qty)
            self._refresh_cart_ui()
            self._cart_tree.selection_set(str(pid))
        except POSError as exc:
            messagebox.showwarning("Stok Tidak Mencukupi", str(exc), parent=self)

    def _remove_cart_item(self) -> None:
        pid = self._selected_cart_pid()
        if pid is None:
            return
        self.cart.remove_product(pid)
        self._refresh_cart_ui()

    def _clear_cart(self) -> None:
        if self.cart.is_empty():
            return
        dlg = ConfirmDialog(
            self,
            "Kosongkan Keranjang",
            "Yakin ingin menghapus seluruh item di keranjang belanja?",
            confirm_text="Ya, Kosongkan",
            danger=True,
        )
        if dlg.result:
            self.cart.clear()
            self._cash_var.set("")
            self._refresh_cart_ui()

    def _set_exact_cash(self) -> None:
        total = self.cart.total_amount
        if total <= 0:
            return
        val_str = str(int(total)) if total == int(total) else str(total)
        self._cash_var.set(val_str)

    def _add_cash_preset(self, amount: int) -> None:
        raw = self._cash_var.get().strip()
        try:
            current = to_decimal(raw) if raw else Decimal("0.00")
        except (InvalidOperation, ValueError):
            current = Decimal("0.00")
        new_val = current + Decimal(amount)
        self._cash_var.set(str(int(new_val)) if new_val == int(new_val) else str(new_val))

    def _refresh_cart_ui(self) -> None:
        selected = self._cart_tree.selection()
        for item in self._cart_tree.get_children():
            self._cart_tree.delete(item)

        items = self.cart.items
        if not items:
            self._cart_empty.place(relx=0.5, rely=0.48, anchor="center")
        else:
            self._cart_empty.place_forget()

        for idx, item in enumerate(items):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            self._cart_tree.insert(
                "",
                "end",
                iid=str(item.product_id),
                values=(
                    item.product_name,
                    format_rupiah(item.price),
                    item.quantity,
                    format_rupiah(item.subtotal),
                ),
                tags=(tag,),
            )

        if selected and self._cart_tree.exists(selected[0]):
            self._cart_tree.selection_set(selected[0])

        self._cart_title_lbl.configure(text=f"Keranjang Belanja ({self.cart.total_items} item)")
        self._total_lbl.configure(text=format_rupiah(self.cart.total_amount))
        self._update_payment_summary()

    def _update_payment_summary(self) -> None:
        total = self.cart.total_amount
        raw = self._cash_var.get().strip()

        if self.cart.is_empty():
            self._change_lbl.configure(text="Rp 0", fg=COLORS["text_muted"])
            self._checkout_btn.configure(state="disabled")
            return

        if not raw:
            self._change_lbl.configure(text="Masukkan nominal uang tunai", fg=COLORS["text_muted"])
            self._checkout_btn.configure(state="disabled")
            return

        try:
            cash = to_decimal(raw)
        except (InvalidOperation, ValueError):
            self._change_lbl.configure(text="Nominal tidak valid", fg=COLORS["danger"])
            self._checkout_btn.configure(state="disabled")
            return

        if cash < Decimal("0.00"):
            self._change_lbl.configure(text="Nominal tidak boleh negatif", fg=COLORS["danger"])
            self._checkout_btn.configure(state="disabled")
            return

        diff = cash - total
        if diff < Decimal("0.00"):
            self._change_lbl.configure(
                text=f"Kurang {format_rupiah(abs(diff))}",
                fg=COLORS["danger"],
            )
            self._checkout_btn.configure(state="disabled")
        else:
            self._change_lbl.configure(text=format_rupiah(diff), fg=COLORS["success"])
            self._checkout_btn.configure(state="normal")

    def checkout(self) -> None:
        if self.cart.is_empty():
            messagebox.showwarning("Keranjang Kosong", "Tambahkan minimal satu produk ke keranjang.", parent=self)
            return

        raw_cash = self._cash_var.get().strip()
        if not raw_cash:
            messagebox.showwarning("Pembayaran Kosong", "Masukkan nominal uang tunai pelanggan.", parent=self)
            self._cash_entry.focus_set()
            return

        try:
            tx = self._tx_service.process_checkout(self.cart.items, raw_cash)
            settings = self._settings_service.get_settings()
        except POSError as exc:
            messagebox.showerror("Transaksi Ditolak", str(exc), parent=self)
            self.refresh()
            return

        self.cart.clear()
        self._cash_var.set("")
        self._refresh_cart_ui()
        self.refresh()
        self._notify(f"Transaksi {tx.invoice_number} berhasil! Kembalian {format_rupiah(tx.change_amount)}.", "success")

        if self._on_checkout_success:
            self._on_checkout_success()

        ReceiptPreviewDialog(self, tx, settings, notify=self._notify)
