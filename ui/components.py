"""Komponen UI yang dapat digunakan kembali (StatCard, Toast, EmptyState, dan Dialog)."""

from __future__ import annotations

import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from config.database import DatabaseConfig, DatabaseManager
from models.settings import StoreSettings
from models.transaction import Transaction
from services.receipt_service import export_receipt_pdf, format_text_receipt
from ui.theme import COLORS, FONTS
from utils.exceptions import POSError
from utils.printer import print_receipt_pdf


class StatCard(tk.Frame):
    """Kartu metrik dashboard dengan garis aksen warna di sisi atas."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        value: str = "0",
        subtitle: str = "",
        accent_color: str = COLORS["accent"],
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )
        self._bar = tk.Frame(self, bg=accent_color, height=4)
        self._bar.pack(fill="x", side="top")

        body = tk.Frame(self, bg=COLORS["surface"], padx=16, pady=12)
        body.pack(fill="both", expand=True)

        self._title_lbl = tk.Label(
            body,
            text=title,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            anchor="w",
        )
        self._title_lbl.pack(fill="x")

        self._value_lbl = tk.Label(
            body,
            text=value,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["xl_bold"],
            anchor="w",
            pady=4,
        )
        self._value_lbl.pack(fill="x")

        self._sub_lbl = tk.Label(
            body,
            text=subtitle,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["xs"],
            anchor="w",
        )
        self._sub_lbl.pack(fill="x")

    def set_data(self, value: str, subtitle: str | None = None, accent_color: str | None = None) -> None:
        self._value_lbl.configure(text=value)
        if subtitle is not None:
            self._sub_lbl.configure(text=subtitle)
        if accent_color is not None:
            self._bar.configure(bg=accent_color)


class EmptyState(tk.Frame):
    """Panel kosong yang informatif ketika tabel belum memiliki data."""

    def __init__(self, parent: tk.Misc, title: str, message: str) -> None:
        super().__init__(parent, bg=COLORS["surface"], padx=24, pady=24)
        tk.Label(
            self,
            text=title,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["md_bold"],
        ).pack(pady=(0, 4))
        tk.Label(
            self,
            text=message,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["sm"],
            wraplength=360,
            justify="center",
        ).pack()


class ToastNotification(tk.Frame):
    """Notifikasi ringan non-blocking di pojok kanan bawah jendela."""

    _THEMES = {
        "info": (COLORS["sidebar"], COLORS["sidebar_text"]),
        "success": (COLORS["success"], COLORS["on_success"]),
        "warning": (COLORS["warning"], COLORS["on_accent"]),
        "error": (COLORS["danger"], COLORS["on_danger"]),
    }

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bd=0, padx=16, pady=10)
        self._after_id: str | None = None
        self._lbl = tk.Label(self, text="", font=FONTS["sm"], anchor="w", justify="left")
        self._lbl.pack(side="left", padx=(0, 10))
        self._close_btn = tk.Button(
            self,
            text="✕",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=FONTS["sm"],
            command=self.hide,
        )
        self._close_btn.pack(side="right")

    def show(self, message: str, level: str = "info", duration_ms: int = 3500) -> None:
        bg, fg = self._THEMES.get(level, self._THEMES["info"])
        self.configure(bg=bg)
        self._lbl.configure(text=message, bg=bg, fg=fg)
        self._close_btn.configure(bg=bg, fg=fg, activebackground=bg, activeforeground=fg)

        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

        self.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")
        self.lift()
        self._after_id = self.after(duration_ms, self.hide)

    def hide(self) -> None:
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        self.place_forget()


def center_modal(win: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    win.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = max(parent.winfo_width(), width)
    ph = max(parent.winfo_height(), height)
    x = px + (pw - width) // 2
    y = py + (ph - height) // 2
    win.geometry(f"{width}x{height}+{max(x, 20)}+{max(y, 20)}")


class ConfirmDialog(tk.Toplevel):
    """Dialog konfirmasi bergaya modern untuk aksi destruktif / penting."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        message: str,
        confirm_text: str = "Ya, Lanjutkan",
        cancel_text: str = "Batal",
        danger: bool = True,
    ) -> None:
        super().__init__(parent)
        self.result = False
        self.title(title)
        self.configure(bg=COLORS["surface"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        body = tk.Frame(self, bg=COLORS["surface"], padx=22, pady=18)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=title,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        tk.Label(
            body,
            text=message,
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["base"],
            wraplength=360,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 18))

        btn_row = tk.Frame(body, bg=COLORS["surface"])
        btn_row.pack(fill="x")

        ttk.Button(
            btn_row,
            text=confirm_text,
            style="Danger.TButton" if danger else "Primary.TButton",
            command=self._on_confirm,
        ).pack(side="right", padx=(8, 0))

        ttk.Button(
            btn_row,
            text=cancel_text,
            style="Secondary.TButton",
            command=self._on_cancel,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self._on_cancel())
        self.bind("<Return>", lambda _e: self._on_confirm())
        center_modal(self, parent.winfo_toplevel(), 420, 185)
        self.wait_window()

    def _on_confirm(self) -> None:
        self.result = True
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = False
        self.destroy()


class ReceiptPreviewDialog(tk.Toplevel):
    """Modal preview struk (58mm / 80mm), cetak Windows, dan ekspor PDF."""

    def __init__(
        self,
        parent: tk.Misc,
        transaction: Transaction,
        settings: StoreSettings,
        notify: Callable[[str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._tx = transaction
        self._settings = settings
        self._notify = notify
        self._last_pdf_path: Path | None = None
        self._paper_var = tk.StringVar(value="80mm")

        self.title(f"Struk Pembelian - {transaction.invoice_number}")
        self.configure(bg=COLORS["surface"])
        self.minsize(460, 560)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        header = tk.Frame(self, bg=COLORS["surface"], padx=18, pady=14)
        header.pack(fill="x")

        tk.Label(
            header,
            text=f"Struk {transaction.invoice_number}",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
        ).pack(side="left")

        mode_box = tk.Frame(header, bg=COLORS["surface"])
        mode_box.pack(side="right")
        tk.Label(mode_box, text="Ukuran:", bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONTS["sm"]).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(
            mode_box, text="58 mm", value="58mm", variable=self._paper_var, command=self._render_preview
        ).pack(side="left", padx=4)
        ttk.Radiobutton(
            mode_box, text="80 mm", value="80mm", variable=self._paper_var, command=self._render_preview
        ).pack(side="left", padx=4)

        ttk.Separator(self, orient="horizontal").pack(fill="x")

        preview_wrap = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=14)
        preview_wrap.pack(fill="both", expand=True)

        self._text = tk.Text(
            preview_wrap,
            font=FONTS["mono"],
            bg=COLORS["surface"],
            fg=COLORS["text"],
            relief="solid",
            bd=1,
            padx=14,
            pady=12,
            wrap="none",
        )
        yscroll = ttk.Scrollbar(preview_wrap, orient="vertical", command=self._text.yview)
        self._text.configure(yscrollcommand=yscroll.set)
        self._text.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

        self._status_lbl = tk.Label(
            self,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["xs"],
            anchor="w",
            padx=18,
        )
        self._status_lbl.pack(fill="x", pady=(4, 0))

        actions = tk.Frame(self, bg=COLORS["surface"], padx=18, pady=14)
        actions.pack(fill="x")

        ttk.Button(actions, text="Cetak Struk", style="Primary.TButton", command=self._on_print).pack(side="left")
        ttk.Button(actions, text="Ekspor PDF", style="Success.TButton", command=self._on_export_pdf).pack(side="left", padx=(8, 0))
        self._open_pdf_btn = ttk.Button(
            actions, text="Buka PDF", style="Secondary.TButton", command=self._on_open_pdf, state="disabled"
        )
        self._open_pdf_btn.pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Tutup", style="Secondary.TButton", command=self.destroy).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self._render_preview()
        center_modal(self, parent.winfo_toplevel(), 520, 650)

    def _render_preview(self) -> None:
        paper = self._paper_var.get()
        content = format_text_receipt(self._tx, self._settings, paper)
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.insert("1.0", content)
        self._text.configure(state="disabled")

    def _ensure_pdf(self) -> Path | None:
        try:
            pdf_path = export_receipt_pdf(self._tx, self._settings, self._paper_var.get())
            self._last_pdf_path = pdf_path
            self._open_pdf_btn.configure(state="normal")
            self._status_lbl.configure(text=f"File PDF: {pdf_path}", fg=COLORS["success"])
            return pdf_path
        except POSError as exc:
            messagebox.showerror("Gagal Ekspor PDF", str(exc), parent=self)
            return None

    def _on_export_pdf(self) -> None:
        pdf_path = self._ensure_pdf()
        if pdf_path:
            if self._notify:
                self._notify(f"PDF struk disimpan: {pdf_path.name}", "success")
            messagebox.showinfo(
                "PDF Berhasil Dibuat",
                f"Struk berhasil disimpan sebagai PDF:\n{pdf_path}",
                parent=self,
            )

    def _on_print(self) -> None:
        pdf_path = self._ensure_pdf()
        if not pdf_path:
            return
        ok, msg = print_receipt_pdf(pdf_path)
        if ok:
            if self._notify:
                self._notify(msg, "success")
            messagebox.showinfo("Cetak Struk", msg, parent=self)
        else:
            if self._notify:
                self._notify("Printer tidak tersedia — struk disimpan ke PDF.", "warning")
            messagebox.showwarning("Informasi Printer", msg, parent=self)

    def _on_open_pdf(self) -> None:
        if self._last_pdf_path and self._last_pdf_path.exists():
            try:
                os.startfile(str(self._last_pdf_path))  # type: ignore[attr-defined]
            except OSError as exc:
                messagebox.showerror("Gagal Membuka PDF", f"Tidak dapat membuka file PDF ({exc}).", parent=self)


class DatabaseConfigDialog(tk.Toplevel):
    """Modal konfigurasi koneksi MySQL XAMPP (Host, Port, Database, User, Password)."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._on_saved = on_saved
        cfg = db.config

        self.title("Konfigurasi Koneksi Database MySQL")
        self.configure(bg=COLORS["surface"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        wrap = tk.Frame(self, bg=COLORS["surface"], padx=22, pady=18)
        wrap.pack(fill="both", expand=True)

        tk.Label(
            wrap,
            text="Pengaturan Koneksi MySQL (XAMPP)",
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=FONTS["lg_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 4))
        tk.Label(
            wrap,
            text="Perubahan disimpan ke db_config.json di luar kode aplikasi.",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["xs"],
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        self._vars = {
            "host": tk.StringVar(value=cfg.host),
            "port": tk.StringVar(value=str(cfg.port)),
            "database": tk.StringVar(value=cfg.database),
            "user": tk.StringVar(value=cfg.user),
            "password": tk.StringVar(value=cfg.password),
        }

        fields = [
            ("Host", "host", False),
            ("Port", "port", False),
            ("Nama Database", "database", False),
            ("Username", "user", False),
            ("Password", "password", True),
        ]
        form = tk.Frame(wrap, bg=COLORS["surface"])
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        for idx, (label, key, is_secret) in enumerate(fields):
            tk.Label(
                form,
                text=label,
                bg=COLORS["surface"],
                fg=COLORS["text"],
                font=FONTS["sm"],
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", pady=6, padx=(0, 12))
            entry = ttk.Entry(form, textvariable=self._vars[key], show="•" if is_secret else "")
            entry.grid(row=idx, column=1, sticky="ew", pady=6)

        self._feedback_lbl = tk.Label(
            wrap,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["text_muted"],
            font=FONTS["xs"],
            wraplength=390,
            justify="left",
            anchor="w",
        )
        self._feedback_lbl.pack(fill="x", pady=(10, 12))

        btn_row = tk.Frame(wrap, bg=COLORS["surface"])
        btn_row.pack(fill="x")
        ttk.Button(btn_row, text="Uji Koneksi", style="Secondary.TButton", command=self._on_test).pack(side="left")
        ttk.Button(btn_row, text="Simpan", style="Primary.TButton", command=self._on_save).pack(side="right", padx=(8, 0))
        ttk.Button(btn_row, text="Batal", style="Secondary.TButton", command=self.destroy).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        center_modal(self, parent.winfo_toplevel(), 440, 385)

    def _build_candidate(self) -> DatabaseConfig | None:
        try:
            port = int(self._vars["port"].get().strip() or "3306")
            if port <= 0 or port > 65535:
                raise ValueError
        except ValueError:
            self._feedback_lbl.configure(text="Port harus berupa angka antara 1 sampai 65535.", fg=COLORS["danger"])
            return None

        return DatabaseConfig(
            host=self._vars["host"].get().strip() or "localhost",
            port=port,
            database=self._vars["database"].get().strip() or "kasir_sederhana",
            user=self._vars["user"].get().strip() or "root",
            password=self._vars["password"].get(),
        )

    def _on_test(self) -> None:
        candidate = self._build_candidate()
        if not candidate:
            return
        ok, msg = self._db.test_connection(candidate)
        self._feedback_lbl.configure(
            text=msg,
            fg=COLORS["success"] if ok else COLORS["danger"],
        )

    def _on_save(self) -> None:
        candidate = self._build_candidate()
        if not candidate:
            return
        self._db.update_config(
            candidate.host,
            candidate.port,
            candidate.database,
            candidate.user,
            candidate.password,
            persist=True,
        )
        if self._on_saved:
            self._on_saved()
        self.destroy()
