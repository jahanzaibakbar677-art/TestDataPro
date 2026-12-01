"""Entity generators and the top-level dataset orchestrator."""

from __future__ import annotations

import random

from ..config import GenerationConfig
from .orders import generate_orders
from .products import generate_products
from .transactions import generate_transactions
from .users import generate_users

__all__ = [
    "generate_dataset",
    "generate_users",
    "generate_products",
    "generate_orders",
    "generate_transactions",
]


def generate_dataset(config: GenerationConfig) -> dict:
    """Generate a full, internally-consistent dataset from a config.

    Uses a single ``random.Random(config.seed)`` instance threaded through
    every generator in a fixed order, so the same seed always reproduces
    byte-identical output.
    """
    rng = random.Random(config.seed)
    users = generate_users(rng, config)
    products = generate_products(rng, config)
    orders = generate_orders(rng, config, users, products)
    transactions = generate_transactions(rng, config, orders)
    return {
        "users": users,
        "products": products,
        "orders": orders,
        "transactions": transactions,
    }
