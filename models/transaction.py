"""Model data Keranjang, Transaksi, dan Detail Transaksi."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP


@dataclass(slots=True)
class CartItem:
    product_id: int
    product_code: str
    product_name: str
    price: Decimal
    quantity: int
    available_stock: int

    @property
    def subtotal(self) -> Decimal:
        return (self.price * self.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(slots=True)
class TransactionDetail:
    id: int | None
    transaction_id: int | None
    product_id: int | None
    product_name: str
    price: Decimal
    quantity: int
    subtotal: Decimal


@dataclass(slots=True)
class Transaction:
    id: int | None
    invoice_number: str
    total: Decimal
    cash_received: Decimal
    change_amount: Decimal
    created_at: datetime | None = None
    details: list[TransactionDetail] = field(default_factory=list)
