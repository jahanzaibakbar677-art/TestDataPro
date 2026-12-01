"""Reusable, format-preserving masking functions for sensitive-looking fields.

These operate on the framework's own synthetic records (the framework never
touches real personal data), but the masking functions themselves are
general-purpose and reusable against any dict-shaped records a caller
supplies.
"""

from __future__ import annotations

import hashlib
import random


def _stable_rng(value: str, seed: int) -> random.Random:
    """A deterministic per-value RNG, so the same input always masks the
    same way for a given seed (reproducible masking, not just reproducible
    generation)."""
    digest = hashlib.sha256(f"{seed}:{value}".encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def mask_name(value, seed: int = 0):
    if not value or not isinstance(value, str):
        return value
    rng = _stable_rng(value, seed)
    first_letter = value[0].upper()
    tail_len = max(len(value) - 1, 1)
    masked_tail = "".join(rng.choices("*", k=tail_len))
    return f"{first_letter}{masked_tail}"


def mask_email(value, seed: int = 0):
    if not value or not isinstance(value, str) or "@" not in value:
        return value
    local, _, domain = value.partition("@")
    if not local:
        return value
    visible = local[0]
    masked_local = visible + "*" * max(len(local) - 1, 1)
    return f"{masked_local}@{domain}"


def mask_phone(value, seed: int = 0):
    if not value or not isinstance(value, str):
        return value
    digits_kept = 2
    out = []
    digit_positions = [i for i, c in enumerate(value) if c.isdigit()]
    keep = set(digit_positions[-digits_kept:]) if digit_positions else set()
    for i, c in enumerate(value):
        if c.isdigit() and i not in keep:
            out.append("X")
        else:
            out.append(c)
    return "".join(out)


def mask_address(value, seed: int = 0):
    if not value or not isinstance(value, str):
        return value
    parts = value.split(" ", 1)
    if len(parts) == 2:
        number, rest = parts
        return f"{number} {'*' * max(len(rest), 3)}"
    return "*" * len(value)


def mask_generic(value, seed: int = 0):
    """Fallback for configurable sensitive-looking fields with no dedicated
    strategy: preserves type and rough shape without leaking the value."""
    if value is None:
        return value
    if isinstance(value, str):
        return "*" * len(value) if value else value
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return type(value)(0)
    return value


# Field-name heuristics -> masking strategy. Callers can override per field
# via the `strategies` argument of `mask_dataset`.
_DEFAULT_FIELD_STRATEGIES = {
    "first_name": mask_name,
    "last_name": mask_name,
    "name": mask_name,
    "email": mask_email,
    "phone": mask_phone,
    "address": mask_address,
}


def mask_record(record: dict, fields: list, seed: int = 0, strategies: dict | None = None) -> dict:
    """Return a copy of ``record`` with the given fields masked."""
    strategies = strategies or {}
    masked = dict(record)
    for fname in fields:
        if fname not in masked:
            continue
        strategy = strategies.get(fname) or _DEFAULT_FIELD_STRATEGIES.get(fname, mask_generic)
        masked[fname] = strategy(masked[fname], seed)
    return masked


def mask_dataset(
    dataset: dict, fields_by_entity: dict, seed: int = 0, strategies: dict | None = None
) -> tuple[dict, dict]:
    """Mask selected fields across entities.

    ``fields_by_entity``: ``{"users": ["email", "phone"], "orders": [...]}``.
    Returns ``(masked_dataset, report)`` where report counts masking
    operations performed per entity/field; the input dataset is not
    mutated.
    """
    masked_dataset = {}
    report: dict = {}
    for entity, records in dataset.items():
        fields = fields_by_entity.get(entity, [])
        if not fields:
            masked_dataset[entity] = [dict(r) for r in records]
            continue
        new_records = []
        counts = {f: 0 for f in fields}
        for record in records:
            new_records.append(mask_record(record, fields, seed, strategies))
            for f in fields:
                if f in record and record[f] not in (None, ""):
                    counts[f] += 1
        masked_dataset[entity] = new_records
        report[entity] = counts
    return masked_dataset, report
