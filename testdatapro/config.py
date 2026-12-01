"""Configuration objects for dataset generation.

All generation is driven by a :class:`GenerationConfig`, which captures
record counts, the random seed, and per-entity distributions/probabilities
so that runs are fully reproducible and callers can tune realism without
touching generator code.
"""

from __future__ import annotations

from dataclasses import dataclass, field


DEFAULT_USER_STATUS_DIST = {"active": 0.75, "inactive": 0.15, "suspended": 0.10}
DEFAULT_PRODUCT_CATEGORY_DIST = {
    "electronics": 0.25,
    "home": 0.20,
    "clothing": 0.20,
    "books": 0.15,
    "toys": 0.10,
    "sports": 0.10,
}
DEFAULT_ORDER_STATUS_DIST = {
    "completed": 0.65,
    "pending": 0.15,
    "shipped": 0.12,
    "cancelled": 0.08,
}
DEFAULT_TRANSACTION_STATUS_DIST = {
    "success": 0.85,
    "failed": 0.10,
    "refunded": 0.05,
}
DEFAULT_PAYMENT_METHOD_DIST = {
    "credit_card": 0.55,
    "debit_card": 0.20,
    "paypal": 0.15,
    "bank_transfer": 0.10,
}


def _normalize(dist: dict) -> dict:
    total = sum(dist.values())
    if total <= 0:
        raise ValueError("distribution weights must sum to a positive number")
    return {k: v / total for k, v in dist.items()}


@dataclass
class EntityCounts:
    """How many records to generate per entity."""

    users: int = 100
    products: int = 50
    orders: int = 200
    transactions: int = 200


@dataclass
class GenerationConfig:
    """Top-level configuration for a generation run."""

    seed: int = 42
    counts: EntityCounts = field(default_factory=EntityCounts)

    user_status_dist: dict = field(
        default_factory=lambda: dict(DEFAULT_USER_STATUS_DIST)
    )
    product_category_dist: dict = field(
        default_factory=lambda: dict(DEFAULT_PRODUCT_CATEGORY_DIST)
    )
    order_status_dist: dict = field(
        default_factory=lambda: dict(DEFAULT_ORDER_STATUS_DIST)
    )
    transaction_status_dist: dict = field(
        default_factory=lambda: dict(DEFAULT_TRANSACTION_STATUS_DIST)
    )
    payment_method_dist: dict = field(
        default_factory=lambda: dict(DEFAULT_PAYMENT_METHOD_DIST)
    )

    # Price/quantity ranges, kept configurable rather than hard-coded.
    product_price_range: tuple = (2.99, 999.99)
    order_quantity_range: tuple = (1, 5)

    def __post_init__(self) -> None:
        self.user_status_dist = _normalize(self.user_status_dist)
        self.product_category_dist = _normalize(self.product_category_dist)
        self.order_status_dist = _normalize(self.order_status_dist)
        self.transaction_status_dist = _normalize(self.transaction_status_dist)
        self.payment_method_dist = _normalize(self.payment_method_dist)

    @classmethod
    def from_dict(cls, data: dict) -> "GenerationConfig":
        data = dict(data)
        counts_data = data.pop("counts", {})
        counts = EntityCounts(**counts_data)
        return cls(counts=counts, **data)

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "counts": {
                "users": self.counts.users,
                "products": self.counts.products,
                "orders": self.counts.orders,
                "transactions": self.counts.transactions,
            },
            "user_status_dist": self.user_status_dist,
            "product_category_dist": self.product_category_dist,
            "order_status_dist": self.order_status_dist,
            "transaction_status_dist": self.transaction_status_dist,
            "payment_method_dist": self.payment_method_dist,
            "product_price_range": list(self.product_price_range),
            "order_quantity_range": list(self.order_quantity_range),
        }
