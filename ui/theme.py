"""Konfigurasi tema modern, palet warna, dan tipografi ttk untuk Kasir Sederhana."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#F4F6F9",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "sidebar": "#0F172A",
    "sidebar_hover": "#1E293B",
    "sidebar_text": "#F8FAFC",
    "sidebar_muted": "#94A3B8",
    "border": "#E2E8F0",
    "border_input": "#64748B",
    "text": "#0F172A",
    "text_muted": "#475569",
    "accent": "#1D4ED8",
    "accent_hover": "#1E40AF",
    "on_accent": "#FFFFFF",
    "success": "#15803D",
    "success_hover": "#166534",
    "on_success": "#FFFFFF",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "danger": "#B91C1C",
    "danger_hover": "#991B1B",
    "on_danger": "#FFFFFF",
    "danger_bg": "#FEE2E2",
    "disabled_bg": "#CBD5E1",
    "disabled_fg": "#64748B",
}

FONTS = {
    "xs": ("Segoe UI", 9),
    "sm": ("Segoe UI", 10),
    "base": ("Segoe UI", 11),
    "md_bold": ("Segoe UI", 11, "bold"),
    "lg_bold": ("Segoe UI", 14, "bold"),
    "xl_bold": ("Segoe UI", 18, "bold"),
    "display": ("Segoe UI", 22, "bold"),
    "mono": ("Consolas", 10),
    "mono_sm": ("Consolas", 9),
}


def apply_app_theme(root: tk.Misc) -> ttk.Style:
    """Menerapkan tema ttk modern berbasis clam dengan warna dan spacing konsisten."""
    style = ttk.Style(root)
    style.theme_use("clam")

    root.option_add("*Font", FONTS["base"])

    style.configure(
        ".",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        font=FONTS["base"],
    )
    style.configure("App.TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["surface"])
    style.configure("SurfaceAlt.TFrame", background=COLORS["surface_alt"])

    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["base"])
    style.configure("Card.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=FONTS["base"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["text_muted"], font=FONTS["sm"])
    style.configure("CardMuted.TLabel", background=COLORS["surface"], foreground=COLORS["text_muted"], font=FONTS["sm"])
    style.configure("PageTitle.TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["xl_bold"])
    style.configure("SectionTitle.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=FONTS["lg_bold"])

    # Tombol aksi
    button_specs = [
        ("Primary.TButton", COLORS["accent"], COLORS["accent_hover"], COLORS["on_accent"]),
        ("Success.TButton", COLORS["success"], COLORS["success_hover"], COLORS["on_success"]),
        ("Danger.TButton", COLORS["danger"], COLORS["danger_hover"], COLORS["on_danger"]),
    ]
    for name, bg_col, hover_col, fg_col in button_specs:
        style.configure(
            name,
            background=bg_col,
            foreground=fg_col,
            borderwidth=0,
            focusthickness=1,
            focuscolor=bg_col,
            padding=(14, 8),
            font=FONTS["md_bold"],
        )
        style.map(
            name,
            background=[
                ("disabled", COLORS["disabled_bg"]),
                ("pressed", hover_col),
                ("active", hover_col),
            ],
            foreground=[("disabled", COLORS["disabled_fg"])],
        )

    style.configure(
        "Secondary.TButton",
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_input"],
        lightcolor=COLORS["surface_alt"],
        darkcolor=COLORS["surface_alt"],
        borderwidth=1,
        padding=(12, 7),
        font=FONTS["sm"],
    )
    style.map(
        "Secondary.TButton",
        background=[("disabled", COLORS["disabled_bg"]), ("active", COLORS["border"])],
        foreground=[("disabled", COLORS["disabled_fg"])],
    )

    style.configure(
        "Small.TButton",
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_input"],
        borderwidth=1,
        padding=(8, 4),
        font=FONTS["sm"],
    )
    style.map(
        "Small.TButton",
        background=[("active", COLORS["border"])],
    )

    # Input & Combobox
    style.configure(
        "TEntry",
        fieldbackground=COLORS["surface"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_input"],
        lightcolor=COLORS["border_input"],
        darkcolor=COLORS["border_input"],
        padding=(8, 6),
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", COLORS["accent"])],
        lightcolor=[("focus", COLORS["accent"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["surface"],
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_input"],
        padding=(8, 6),
    )

    # Treeview Tabel Data
    style.configure(
        "Treeview",
        background=COLORS["surface"],
        fieldbackground=COLORS["surface"],
        foreground=COLORS["text"],
        rowheight=34,
        borderwidth=0,
        font=FONTS["sm"],
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        relief="flat",
        borderwidth=1,
        bordercolor=COLORS["border"],
        padding=(10, 8),
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", "#DBEAFE")],
        foreground=[("selected", COLORS["text"])],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", COLORS["border"])],
    )

    style.configure("TSeparator", background=COLORS["border"])
    style.configure("TRadiobutton", background=COLORS["surface"], foreground=COLORS["text"], font=FONTS["sm"])
    return style


def configure_treeview_tags(tree: ttk.Treeview) -> None:
    tree.tag_configure("evenrow", background=COLORS["surface"])
    tree.tag_configure("oddrow", background=COLORS["surface_alt"])
    tree.tag_configure("lowstock", background=COLORS["warning_bg"], foreground=COLORS["warning"])
    tree.tag_configure("outofstock", background=COLORS["danger_bg"], foreground=COLORS["danger"])
