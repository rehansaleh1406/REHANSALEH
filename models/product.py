"""Model data Produk."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(slots=True)
class Product:
    id: int
    product_code: str
    name: str
    category: str
    price: Decimal
    stock: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
