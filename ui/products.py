"""Halaman Manajemen Produk (CRUD, pencarian, filter kategori, dan validasi)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from models.product import Product
from services.product_service import ProductService
from ui.components import ConfirmDialog, EmptyState, center_modal
from ui.theme import COLORS, FONTS, configure_treeview_tags
from utils.exceptions import POSError
from utils.formatters import format_datetime, format_rupiah


class ProductFormDialog(tk.Toplevel):
    """Modal Tambah / Edit Produk dengan validasi input langsung."""

    def __init__(
        self,
        parent: tk.Misc,
        product_service: ProductService,
        categories: list[str],
        product: Product | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = product_service
        self._product = product
        self.saved_product: Product | None = None

        is_edit = product is not None
        self.title("Edit Produk" if is_edit else "Tambah Produk Baru")
        self.configure(bg=COLORS["surface"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        wrap = tk.Frame(self, bg=COLORS["surface"], padx=22, pady=18)
        wrap.pack(fill="both", expand=True)

        tk.Label(
            wrap,
            text="Ubah Data Produk" if is_edit else "Tambah Produk Baru",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        self._code_var = tk.StringVar(value=product.product_code if product else "")
        self._name_var = tk.StringVar(value=product.name if product else "")
        self._cat_var = tk.StringVar(value=product.category if product else "Umum")
        self._price_var = tk.StringVar(
            value=str(int(product.price) if product and product.price == int(product.price) else (product.price if product else ""))
        )
        self._stock_var = tk.StringVar(value=str(product.stock) if product else "0")

        form = tk.Frame(wrap, bg=COLORS["surface"])
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="Kode Produk *", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=0, column=0, sticky="w", pady=7, padx=(0, 12)
        )
        code_entry = ttk.Entry(form, textvariable=self._code_var)
        code_entry.grid(row=0, column=1, sticky="ew", pady=7)

        tk.Label(form, text="Nama Produk *", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=1, column=0, sticky="w", pady=7, padx=(0, 12)
        )
        ttk.Entry(form, textvariable=self._name_var).grid(row=1, column=1, sticky="ew", pady=7)

        tk.Label(form, text="Kategori", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=2, column=0, sticky="w", pady=7, padx=(0, 12)
        )
        cat_values = sorted(set(["Umum", "Makanan", "Minuman", "Sembako", "Alat Tulis", "Kebutuhan Harian", *categories]))
        ttk.Combobox(form, textvariable=self._cat_var, values=cat_values).grid(
            row=2, column=1, sticky="ew", pady=7
        )

        tk.Label(form, text="Harga Jual (Rp) *", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=3, column=0, sticky="w", pady=7, padx=(0, 12)
        )
        ttk.Entry(form, textvariable=self._price_var).grid(row=3, column=1, sticky="ew", pady=7)

        tk.Label(form, text="Stok Awal *" if not is_edit else "Stok *", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).grid(
            row=4, column=0, sticky="w", pady=7, padx=(0, 12)
        )
        ttk.Entry(form, textvariable=self._stock_var).grid(row=4, column=1, sticky="ew", pady=7)

        self._err_lbl = tk.Label(
            wrap,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["danger"],
            font=FONTS["xs"],
            wraplength=400,
            justify="left",
            anchor="w",
        )
        self._err_lbl.pack(fill="x", pady=(8, 10))

        btns = tk.Frame(wrap, bg=COLORS["surface"])
        btns.pack(fill="x")
        ttk.Button(btns, text="Simpan", style="Primary.TButton", command=self._on_save).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Batal", style="Secondary.TButton", command=self.destroy).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self._on_save())
        code_entry.focus_set()
        center_modal(self, parent.winfo_toplevel(), 460, 380)
        self.wait_window()

    def _on_save(self) -> None:
        try:
            if self._product is None:
                self.saved_product = self._service.create_product(
                    self._code_var.get(),
                    self._name_var.get(),
                    self._cat_var.get(),
                    self._price_var.get(),
                    self._stock_var.get(),
                )
            else:
                self.saved_product = self._service.update_product(
                    self._product.id,
                    self._code_var.get(),
                    self._name_var.get(),
                    self._cat_var.get(),
                    self._price_var.get(),
                    self._stock_var.get(),
                )
            self.destroy()
        except POSError as exc:
            self._err_lbl.configure(text=str(exc))


class ProductsView(tk.Frame):
    """Halaman Pengelolaan Produk lengkap (CRUD, pencarian, filter kategori)."""

    def __init__(
        self,
        parent: tk.Misc,
        product_service: ProductService,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._service = product_service
        self._notify = notify
        self._products_by_iid: dict[str, Product] = {}

        self._search_var = tk.StringVar()
        self._cat_var = tk.StringVar(value="Semua")
        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Manajemen Produk",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            header,
            text="Kelola katalog produk, kode unik, kategori, harga jual, dan jumlah stok.",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        ttk.Button(
            header,
            text="+ Tambah Produk",
            style="Primary.TButton",
            command=self._on_add,
        ).grid(row=0, column=1, rowspan=2, sticky="e")

        # Toolbar Pencarian & Filter
        toolbar = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        toolbar.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 14))

        tk.Label(toolbar, text="Cari (Nama / Kode):", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).pack(side="left")
        search_entry = ttk.Entry(toolbar, textvariable=self._search_var, width=28)
        search_entry.pack(side="left", padx=(8, 16))
        search_entry.bind("<KeyRelease>", lambda _e: self._load_table())

        tk.Label(toolbar, text="Kategori:", bg=COLORS["surface"], fg=COLORS["text"], font=FONTS["sm"]).pack(side="left")
        self._cat_combo = ttk.Combobox(
            toolbar,
            textvariable=self._cat_var,
            values=["Semua"],
            state="readonly",
            width=18,
        )
        self._cat_combo.pack(side="left", padx=(8, 12))
        self._cat_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        ttk.Button(toolbar, text="Refresh", style="Secondary.TButton", command=self.refresh).pack(side="left")

        ttk.Button(toolbar, text="Hapus", style="Danger.TButton", command=self._on_delete).pack(side="right")
        ttk.Button(toolbar, text="Edit Produk", style="Secondary.TButton", command=self._on_edit).pack(side="right", padx=(0, 8))

        # Tabel Produk
        table_card = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        table_card.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 20))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)

        cols = ("id", "code", "name", "category", "price", "stock", "created_at", "updated_at")
        self._tree = ttk.Treeview(table_card, columns=cols, show="headings", selectmode="browse")
        self._tree.heading("id", text="ID")
        self._tree.heading("code", text="Kode Produk")
        self._tree.heading("name", text="Nama Produk")
        self._tree.heading("category", text="Kategori")
        self._tree.heading("price", text="Harga")
        self._tree.heading("stock", text="Stok")
        self._tree.heading("created_at", text="Dibuat")
        self._tree.heading("updated_at", text="Diperbarui")

        self._tree.column("id", width=50, anchor="center")
        self._tree.column("code", width=110, anchor="w")
        self._tree.column("name", width=230, anchor="w")
        self._tree.column("category", width=120, anchor="w")
        self._tree.column("price", width=115, anchor="e")
        self._tree.column("stock", width=70, anchor="center")
        self._tree.column("created_at", width=130, anchor="center")
        self._tree.column("updated_at", width=130, anchor="center")
        configure_treeview_tags(self._tree)

        scroll = ttk.Scrollbar(table_card, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._tree.bind("<Double-1>", lambda _e: self._on_edit())

        self._empty = EmptyState(
            table_card,
            "Produk tidak ditemukan",
            "Tambahkan produk baru atau ubah kata kunci pencarian Anda.",
        )

    def refresh(self) -> None:
        try:
            categories = self._service.list_categories()
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        current_cat = self._cat_var.get()
        combo_values = ["Semua", *categories]
        self._cat_combo.configure(values=combo_values)
        if current_cat not in combo_values:
            self._cat_var.set("Semua")

        self._load_table()

    def _load_table(self) -> None:
        try:
            products = self._service.list_products(
                search=self._search_var.get(),
                category=self._cat_var.get(),
            )
        except POSError as exc:
            self._notify(str(exc), "error")
            return

        for item in self._tree.get_children():
            self._tree.delete(item)
        self._products_by_iid.clear()

        if not products:
            self._empty.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self._empty.place_forget()

        for idx, prod in enumerate(products):
            if prod.stock == 0:
                tag = "outofstock"
            elif prod.stock <= 5:
                tag = "lowstock"
            else:
                tag = "evenrow" if idx % 2 == 0 else "oddrow"

            iid = str(prod.id)
            self._products_by_iid[iid] = prod
            self._tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    prod.id,
                    prod.product_code,
                    prod.name,
                    prod.category,
                    format_rupiah(prod.price),
                    prod.stock,
                    format_datetime(prod.created_at),
                    format_datetime(prod.updated_at),
                ),
                tags=(tag,),
            )

    def _selected_product(self) -> Product | None:
        sel = self._tree.selection()
        if not sel:
            self._notify("Pilih produk dari tabel terlebih dahulu.", "warning")
            return None
        return self._products_by_iid.get(sel[0])

    def _on_add(self) -> None:
        try:
            categories = self._service.list_categories()
        except POSError as exc:
            messagebox.showerror("Koneksi Database", str(exc), parent=self)
            return
        dlg = ProductFormDialog(self, self._service, categories)
        if dlg.saved_product:
            self.refresh()
            self._notify(f"Produk '{dlg.saved_product.name}' berhasil ditambahkan.", "success")

    def _on_edit(self) -> None:
        prod = self._selected_product()
        if not prod:
            return
        try:
            categories = self._service.list_categories()
        except POSError as exc:
            messagebox.showerror("Koneksi Database", str(exc), parent=self)
            return
        dlg = ProductFormDialog(self, self._service, categories, product=prod)
        if dlg.saved_product:
            self.refresh()
            self._notify(f"Produk '{dlg.saved_product.name}' berhasil diperbarui.", "success")

    def _on_delete(self) -> None:
        prod = self._selected_product()
        if not prod:
            return
        dlg = ConfirmDialog(
            self,
            "Konfirmasi Hapus Produk",
            f"Yakin ingin menghapus produk '{prod.name}' ({prod.product_code})?\n\n"
            "Riwayat transaksi lama tetap aman karena menggunakan snapshot.",
            confirm_text="Ya, Hapus",
            danger=True,
        )
        if not dlg.result:
            return
        try:
            self._service.delete_product(prod.id)
            self.refresh()
            self._notify(f"Produk '{prod.name}' berhasil dihapus.", "success")
        except POSError as exc:
            messagebox.showerror("Gagal Menghapus Produk", str(exc), parent=self)
