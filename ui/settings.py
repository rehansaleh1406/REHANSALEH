"""Halaman Pengaturan Toko dan Konfigurasi Database."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from config.database import DatabaseManager
from services.settings_service import SettingsService
from ui.components import DatabaseConfigDialog
from ui.theme import COLORS, FONTS
from utils.exceptions import POSError


class SettingsView(tk.Frame):
    """Halaman untuk mengubah identitas toko, footer struk, serta koneksi database."""

    def __init__(
        self,
        parent: tk.Misc,
        settings_service: SettingsService,
        db: DatabaseManager,
        notify: Callable[[str, str], None],
        on_db_reconfigured: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._service = settings_service
        self._db = db
        self._notify = notify
        self._on_db_reconfigured = on_db_reconfigured

        self._name_var = tk.StringVar()
        self._address_var = tk.StringVar()
        self._phone_var = tk.StringVar()
        self._footer_var = tk.StringVar()

        for var in (self._name_var, self._address_var, self._phone_var, self._footer_var):
            var.trace_add("write", lambda *_: self._update_preview())

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(1, weight=1)

        header = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=18)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")

        tk.Label(
            header,
            text="Pengaturan Toko & Database",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            header,
            text="Informasi toko di bawah ini akan ditampilkan pada setiap struk pembelian.",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Kolom Kiri: Form Pengaturan Toko
        form_card = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=22,
            pady=20,
        )
        form_card.grid(row=1, column=0, sticky="new", padx=(24, 12), pady=(0, 20))
        form_card.columnconfigure(0, weight=1)

        tk.Label(
            form_card,
            text="Identitas Toko & Struk",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 14))

        fields = [
            ("Nama Toko *", self._name_var),
            ("Alamat Toko", self._address_var),
            ("Nomor Telepon", self._phone_var),
            ("Footer / Ucapan Struk", self._footer_var),
        ]
        row_idx = 1
        for label, var in fields:
            tk.Label(
                form_card,
                text=label,
                bg=COLORS["surface"],
                fg=COLORS["text"],
                font=FONTS["sm"],
                anchor="w",
            ).grid(row=row_idx, column=0, sticky="w", pady=(6, 2))
            row_idx += 1
            ttk.Entry(form_card, textvariable=var).grid(row=row_idx, column=0, sticky="ew", pady=(0, 8))
            row_idx += 1

        btn_bar = tk.Frame(form_card, bg=COLORS["surface"])
        btn_bar.grid(row=row_idx, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(btn_bar, text="Simpan Pengaturan", style="Primary.TButton", command=self._on_save).pack(side="left")
        ttk.Button(btn_bar, text="Muat Ulang", style="Secondary.TButton", command=self.refresh).pack(side="left", padx=(8, 0))

        # Kolom Kanan: Preview Header/Footer Struk & Info Koneksi DB
        right_col = tk.Frame(self, bg=COLORS["bg"])
        right_col.grid(row=1, column=1, sticky="new", padx=(12, 24), pady=(0, 20))
        right_col.columnconfigure(0, weight=1)

        preview_card = tk.Frame(
            right_col,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=16,
        )
        preview_card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(
            preview_card,
            text="Pratinjau Header & Footer Struk",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["md_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        self._preview_lbl = tk.Label(
            preview_card,
            text="",
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            font=FONTS["mono_sm"],
            justify="center",
            padx=14,
            pady=14,
            relief="solid",
            bd=1,
        )
        self._preview_lbl.pack(fill="x")

        db_card = tk.Frame(
            right_col,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=16,
        )
        db_card.grid(row=1, column=0, sticky="ew")
        tk.Label(
            db_card,
            text="Koneksi Database MySQL (XAMPP)",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["md_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        self._db_info_lbl = tk.Label(
            db_card,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            justify="left",
            anchor="w",
        )
        self._db_info_lbl.pack(fill="x", pady=(0, 12))

        ttk.Button(
            db_card,
            text="Ubah Konfigurasi Database",
            style="Secondary.TButton",
            command=self._open_db_config,
        ).pack(anchor="w")

    def refresh(self) -> None:
        cfg = self._db.config
        self._db_info_lbl.configure(
            text=f"Host: {cfg.host}:{cfg.port}\nDatabase: {cfg.database}\nUsername: {cfg.user}"
        )
        try:
            settings = self._service.get_settings()
            self._name_var.set(settings.store_name)
            self._address_var.set(settings.store_address)
            self._phone_var.set(settings.store_phone)
            self._footer_var.set(settings.receipt_footer)
        except POSError as exc:
            self._notify(str(exc), "error")
        self._update_preview()

    def _update_preview(self) -> None:
        name = (self._name_var.get() or "TOKO KASIR SEDERHANA").strip().upper()
        addr = (self._address_var.get() or "-").strip()
        phone = (self._phone_var.get() or "-").strip()
        footer = (self._footer_var.get() or "Terima kasih telah berbelanja!").strip()
        preview = (
            f"{name}\n"
            f"{addr}\n"
            f"Telp: {phone}\n"
            f"{'=' * 34}\n"
            f"Item Produk          1 x Rp 10.000\n"
            f"TOTAL                    Rp 10.000\n"
            f"{'=' * 34}\n"
            f"{footer}"
        )
        self._preview_lbl.configure(text=preview)

    def _on_save(self) -> None:
        try:
            self._service.update_settings(
                self._name_var.get(),
                self._address_var.get(),
                self._phone_var.get(),
                self._footer_var.get(),
            )
            self._notify("Pengaturan toko berhasil disimpan ke database.", "success")
            self.refresh()
        except POSError as exc:
            messagebox.showerror("Validasi Pengaturan", str(exc), parent=self)

    def _open_db_config(self) -> None:
        DatabaseConfigDialog(self, self._db, on_saved=self._on_db_reconfigured)
