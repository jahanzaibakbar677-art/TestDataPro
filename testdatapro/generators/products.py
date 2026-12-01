"""Synthetic product catalog generation."""

from __future__ import annotations

import random

from . import base


def generate_products(rng: random.Random, config, count: int | None = None) -> list[dict]:
    n = config.counts.products if count is None else count
    low, high = config.product_price_range
    products = []
    for i in range(1, n + 1):
        category = base.weighted_choice(rng, config.product_category_dist)
        price = round(rng.uniform(low, high), 2)
        product = {
            "product_id": base.make_id("PRD", i),
            "name": base.random_product_name(rng, category),
            "category": category,
            "price": price,
            "stock_quantity": rng.randint(0, 500),
            "status": rng.choices(
                ["active", "discontinued"], weights=[0.9, 0.1], k=1
            )[0],
        }
        products.append(product)
    return products
