"""Deliberate edge-case injection for test-scenario coverage.

Callers pick which scenarios to run and how frequently (0.0-1.0, the
fraction of records in the targeted entity affected) via an
``EdgeCaseConfig``. Every scenario returns how many records it touched so
callers can report exactly what was injected -- nothing is injected
silently.
"""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field


ALL_SCENARIOS = (
    "missing_values",
    "duplicate_records",
    "invalid_emails",
    "negative_values",
    "extreme_values",
    "invalid_dates",
    "empty_strings",
    "unexpected_types",
    "boundary_values",
)

_DATE_FIELDS = {
    "users": ["signup_date"],
    "orders": ["order_date"],
    "transactions": ["transaction_date"],
}
_NUMERIC_FIELDS = {
    "products": ["price", "stock_quantity"],
    "orders": ["quantity", "unit_price", "total_amount"],
    "transactions": ["amount"],
}
_STRING_FIELDS = {
    "users": ["first_name", "last_name", "email", "phone", "address", "city"],
    "products": ["name", "category"],
    "orders": ["status"],
    "transactions": ["payment_method", "status"],
}


@dataclass
class EdgeCaseConfig:
    """Which scenarios to run and at what frequency, per entity.

    ``frequencies`` maps scenario name -> fraction of records (0.0-1.0) in
    each *targeted* entity that should be affected. Only scenarios present
    in this mapping are run; omit a scenario to skip it entirely.
    """

    frequencies: dict = field(default_factory=dict)
    seed: int | None = None

    def __post_init__(self) -> None:
        for name, freq in self.frequencies.items():
            if name not in ALL_SCENARIOS:
                raise ValueError(f"unknown edge-case scenario: {name!r}")
            if not 0.0 <= freq <= 1.0:
                raise ValueError(f"frequency for {name!r} must be within [0.0, 1.0]")


def _sample_indices(rng: random.Random, n: int, frequency: float) -> list[int]:
    count = round(n * frequency)
    if count <= 0:
        return []
    count = min(count, n)
    return rng.sample(range(n), count)


def _inject_missing_values(rng, dataset, frequency, report):
    touched = 0
    for entity, fields in _STRING_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = None
            touched += 1
    report["missing_values"] = touched


def _inject_duplicate_records(rng, dataset, frequency, report):
    touched = 0
    for entity, records in dataset.items():
        for idx in _sample_indices(rng, len(records), frequency):
            dup = copy.deepcopy(records[idx])
            dup["_duplicate_of"] = True
            records.append(dup)
            touched += 1
    report["duplicate_records"] = touched


def _inject_invalid_emails(rng, dataset, frequency, report):
    touched = 0
    records = dataset.get("users", [])
    bad_emails = ["not-an-email", "missing@domain", "@no-local-part.com", "spaces in@email.com", "double@@at.com"]
    for idx in _sample_indices(rng, len(records), frequency):
        records[idx]["email"] = rng.choice(bad_emails)
        touched += 1
    report["invalid_emails"] = touched


def _inject_negative_values(rng, dataset, frequency, report):
    touched = 0
    for entity, fields in _NUMERIC_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            value = records[idx][fname]
            records[idx][fname] = -abs(value) if value else -1
            touched += 1
    report["negative_values"] = touched


def _inject_extreme_values(rng, dataset, frequency, report):
    touched = 0
    extreme = [1e12, 9.99e9, -1e12, 1e-9]
    for entity, fields in _NUMERIC_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = rng.choice(extreme)
            touched += 1
    report["extreme_values"] = touched


def _inject_invalid_dates(rng, dataset, frequency, report):
    touched = 0
    bad_dates = ["2026-02-30", "0000-00-00", "not-a-date", "2026-13-01", "26/11/2026"]
    for entity, fields in _DATE_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = rng.choice(bad_dates)
            touched += 1
    report["invalid_dates"] = touched


def _inject_empty_strings(rng, dataset, frequency, report):
    touched = 0
    for entity, fields in _STRING_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = ""
            touched += 1
    report["empty_strings"] = touched


def _inject_unexpected_types(rng, dataset, frequency, report):
    touched = 0
    for entity, fields in _NUMERIC_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = rng.choice(["N/A", ["unexpected"], {"bad": "type"}])
            touched += 1
    report["unexpected_types"] = touched


def _inject_boundary_values(rng, dataset, frequency, report):
    touched = 0
    boundaries = [0, -0.0, 0.01, 2**31 - 1, -(2**31)]
    for entity, fields in _NUMERIC_FIELDS.items():
        records = dataset.get(entity, [])
        for idx in _sample_indices(rng, len(records), frequency):
            fname = rng.choice(fields)
            records[idx][fname] = rng.choice(boundaries)
            touched += 1
    report["boundary_values"] = touched


_SCENARIO_FUNCS = {
    "missing_values": _inject_missing_values,
    "duplicate_records": _inject_duplicate_records,
    "invalid_emails": _inject_invalid_emails,
    "negative_values": _inject_negative_values,
    "extreme_values": _inject_extreme_values,
    "invalid_dates": _inject_invalid_dates,
    "empty_strings": _inject_empty_strings,
    "unexpected_types": _inject_unexpected_types,
    "boundary_values": _inject_boundary_values,
}


def inject_edge_cases(dataset: dict, edge_config: EdgeCaseConfig) -> dict:
    """Mutate ``dataset`` in place, injecting the configured scenarios.

    Returns a report: ``{scenario_name: records_touched}``.
    """
    rng = random.Random(edge_config.seed)
    report: dict = {}
    for name, frequency in edge_config.frequencies.items():
        _SCENARIO_FUNCS[name](rng, dataset, frequency, report)
    return report
