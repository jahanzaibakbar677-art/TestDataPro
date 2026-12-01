"""Synthetic user/customer record generation."""

from __future__ import annotations

import random
from datetime import date

from . import base


def generate_users(rng: random.Random, config, count: int | None = None) -> list[dict]:
    n = config.counts.users if count is None else count
    signup_start = date(2021, 1, 1)
    signup_end = date(2026, 11, 1)
    users = []
    for i in range(1, n + 1):
        first, last = base.random_name(rng)
        address = base.random_address(rng)
        user = {
            "user_id": base.make_id("USR", i),
            "first_name": first,
            "last_name": last,
            "email": base.random_email(rng, first, last, i),
            "phone": base.random_phone(rng),
            "address": address["street"],
            "city": address["city"],
            "state": address["state"],
            "zip_code": address["zip_code"],
            "country": address["country"],
            "signup_date": base.random_date(rng, signup_start, signup_end).isoformat(),
            "status": base.weighted_choice(rng, config.user_status_dist),
        }
        users.append(user)
    return users
