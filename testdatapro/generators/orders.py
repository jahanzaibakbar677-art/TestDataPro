"""Synthetic order generation.

Each order references a real user_id and product_id so that referential
integrity holds by construction (edge-case injection can later break this
deliberately, which is the point of that module).
"""

from __future__ import annotations

import random
from datetime import date

from . import base


def generate_orders(
    rng: random.Random, config, users: list[dict], products: list[dict], count: int | None = None
) -> list[dict]:
    n = config.counts.orders if count is None else count
    order_start = date(2024, 1, 1)
    order_end = date(2026, 11, 26)
    qty_low, qty_high = config.order_quantity_range

    orders = []
    for i in range(1, n + 1):
        user = rng.choice(users)
        product = rng.choice(products)
        quantity = rng.randint(qty_low, qty_high)
        total = round(product["price"] * quantity, 2)
        order = {
            "order_id": base.make_id("ORD", i),
            "user_id": user["user_id"],
            "product_id": product["product_id"],
            "quantity": quantity,
            "unit_price": product["price"],
            "total_amount": total,
            "order_date": base.random_date(rng, order_start, order_end).isoformat(),
            "status": base.weighted_choice(rng, config.order_status_dist),
        }
        orders.append(order)
    return orders
