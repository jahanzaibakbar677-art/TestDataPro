"""Synthetic payment transaction generation, tied to real orders."""

from __future__ import annotations

import random
from datetime import timedelta

from . import base


def generate_transactions(
    rng: random.Random, config, orders: list[dict], count: int | None = None
) -> list[dict]:
    n = config.counts.transactions if count is None else count
    transactions = []
    for i in range(1, n + 1):
        order = rng.choice(orders)
        order_dt = base.datetime.fromisoformat(order["order_date"])
        txn_dt = order_dt + timedelta(minutes=rng.randint(1, 180))
        transaction = {
            "transaction_id": base.make_id("TXN", i),
            "order_id": order["order_id"],
            "amount": order["total_amount"],
            "payment_method": base.weighted_choice(rng, config.payment_method_dist),
            "status": base.weighted_choice(rng, config.transaction_status_dist),
            "transaction_date": txn_dt.isoformat(),
        }
        transactions.append(transaction)
    return transactions
