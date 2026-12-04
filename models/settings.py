"""Model data Pengaturan Toko."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class StoreSettings:
    id: int = 1
    store_name: str = "Toko Kasir Sederhana"
    store_address: str = "Jl. Merdeka No. 10, Jakarta"
    store_phone: str = "021-5550123"
    receipt_footer: str = "Terima kasih telah berbelanja!"
