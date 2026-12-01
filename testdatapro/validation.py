"""Data quality validation.

Validates required fields, data types, unique identifiers, email formats,
numeric ranges, date formats, referential integrity, and duplicate
records. Every failure is reported as a :class:`ValidationError` carrying
the entity, record identifier, and field name so problems can be traced
back to a specific record.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SCHEMAS = {
    "users": {
        "id_field": "user_id",
        "required": [
            "user_id", "first_name", "last_name", "email", "phone",
            "address", "city", "state", "zip_code", "country",
            "signup_date", "status",
        ],
        "types": {
            "user_id": str, "first_name": str, "last_name": str,
            "email": str, "phone": str, "address": str, "city": str,
            "state": str, "zip_code": str, "country": str,
            "signup_date": str, "status": str,
        },
        "email_fields": ["email"],
        "date_fields": ["signup_date"],
        "numeric_ranges": {},
        "foreign_keys": [],
        "allowed_values": {"status": {"active", "inactive", "suspended"}},
    },
    "products": {
        "id_field": "product_id",
        "required": ["product_id", "name", "category", "price", "stock_quantity", "status"],
        "types": {
            "product_id": str, "name": str, "category": str,
            "price": (int, float), "stock_quantity": int, "status": str,
        },
        "email_fields": [],
        "date_fields": [],
        "numeric_ranges": {"price": (0, None), "stock_quantity": (0, None)},
        "foreign_keys": [],
        "allowed_values": {"status": {"active", "discontinued"}},
    },
    "orders": {
        "id_field": "order_id",
        "required": [
            "order_id", "user_id", "product_id", "quantity", "unit_price",
            "total_amount", "order_date", "status",
        ],
        "types": {
            "order_id": str, "user_id": str, "product_id": str,
            "quantity": int, "unit_price": (int, float),
            "total_amount": (int, float), "order_date": str, "status": str,
        },
        "email_fields": [],
        "date_fields": ["order_date"],
        "numeric_ranges": {
            "quantity": (1, None), "unit_price": (0, None), "total_amount": (0, None),
        },
        "foreign_keys": [
            ("user_id", "users", "user_id"),
            ("product_id", "products", "product_id"),
        ],
        "allowed_values": {"status": {"completed", "pending", "shipped", "cancelled"}},
    },
    "transactions": {
        "id_field": "transaction_id",
        "required": [
            "transaction_id", "order_id", "amount", "payment_method",
            "status", "transaction_date",
        ],
        "types": {
            "transaction_id": str, "order_id": str, "amount": (int, float),
            "payment_method": str, "status": str, "transaction_date": str,
        },
        "email_fields": [],
        "date_fields": ["transaction_date"],
        "numeric_ranges": {"amount": (0, None)},
        "foreign_keys": [("order_id", "orders", "order_id")],
        "allowed_values": {
            "status": {"success", "failed", "refunded"},
            "payment_method": {"credit_card", "debit_card", "paypal", "bank_transfer"},
        },
    },
}


@dataclass
class ValidationError:
    entity: str
    record_id: str
    field: str
    message: str

    def to_dict(self) -> dict:
        return {
            "entity": self.entity,
            "record_id": self.record_id,
            "field": self.field,
            "message": self.message,
        }


@dataclass
class ValidationReport:
    errors: list = field(default_factory=list)

    def add(self, entity, record_id, field_name, message):
        self.errors.append(ValidationError(entity, record_id, field_name, message))

    @property
    def invalid_record_count(self) -> int:
        return len({(e.entity, e.record_id) for e in self.errors})

    @property
    def error_count(self) -> int:
        return len(self.errors)

    def by_entity(self) -> dict:
        counts: dict = {}
        for e in self.errors:
            counts.setdefault(e.entity, 0)
            counts[e.entity] += 1
        return counts

    def to_dict(self) -> dict:
        return {
            "error_count": self.error_count,
            "invalid_record_count": self.invalid_record_count,
            "errors_by_entity": self.by_entity(),
            "errors": [e.to_dict() for e in self.errors],
        }


def _is_valid_date(value) -> bool:
    if not isinstance(value, str) or not value:
        return False
    for parser in (date.fromisoformat, lambda v: datetime.fromisoformat(v)):
        try:
            parser(value)
            return True
        except ValueError:
            continue
    return False


def _record_id(record: dict, id_field: str):
    return record.get(id_field, "<missing-id>")


def validate_dataset(dataset: dict, schemas: dict | None = None) -> ValidationReport:
    """Validate every entity in ``dataset`` against ``schemas`` (defaults
    to the framework's built-in schema set) and return a full report."""
    schemas = schemas or SCHEMAS
    report = ValidationReport()

    id_indexes: dict = {}
    for entity, schema in schemas.items():
        id_field = schema["id_field"]
        id_indexes[entity] = {
            r.get(id_field) for r in dataset.get(entity, []) if r.get(id_field) is not None
        }

    for entity, schema in schemas.items():
        records = dataset.get(entity, [])
        id_field = schema["id_field"]
        seen_ids: dict = {}
        seen_rows: dict = {}

        for record in records:
            rid = _record_id(record, id_field)

            # Required fields
            for fname in schema["required"]:
                value = record.get(fname, None)
                if fname not in record:
                    report.add(entity, rid, fname, "missing required field")
                elif value is None:
                    report.add(entity, rid, fname, "required field is null")
                elif isinstance(value, str) and value == "":
                    report.add(entity, rid, fname, "required field is an empty string")

            # Types (skip fields already flagged as missing/null/empty)
            for fname, expected_type in schema["types"].items():
                if fname not in record or record[fname] in (None, ""):
                    continue
                value = record[fname]
                if expected_type in (int, float) or expected_type == (int, float):
                    pass
                if isinstance(expected_type, tuple):
                    ok = isinstance(value, expected_type) and not isinstance(value, bool)
                else:
                    ok = isinstance(value, expected_type)
                    if expected_type is int:
                        ok = ok and not isinstance(value, bool)
                if not ok:
                    report.add(
                        entity, rid, fname,
                        f"expected type {expected_type}, got {type(value).__name__}",
                    )

            # Email format
            for fname in schema["email_fields"]:
                value = record.get(fname)
                if value and isinstance(value, str) and not _EMAIL_RE.match(value):
                    report.add(entity, rid, fname, f"invalid email format: {value!r}")

            # Date format
            for fname in schema["date_fields"]:
                value = record.get(fname)
                if value is not None and value != "" and not _is_valid_date(value):
                    report.add(entity, rid, fname, f"invalid date format: {value!r}")

            # Numeric ranges
            for fname, (low, high) in schema["numeric_ranges"].items():
                value = record.get(fname)
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    continue
                if low is not None and value < low:
                    report.add(entity, rid, fname, f"value {value} is below minimum {low}")
                if high is not None and value > high:
                    report.add(entity, rid, fname, f"value {value} is above maximum {high}")

            # Allowed values (enum-like status fields)
            for fname, allowed in schema.get("allowed_values", {}).items():
                value = record.get(fname)
                if value is not None and value != "" and value not in allowed:
                    report.add(entity, rid, fname, f"value {value!r} not in allowed set {sorted(allowed)}")

            # Referential integrity
            for fk_field, ref_entity, ref_id_field in schema["foreign_keys"]:
                value = record.get(fk_field)
                if value is not None and value not in id_indexes.get(ref_entity, set()):
                    report.add(
                        entity, rid, fk_field,
                        f"references missing {ref_entity}.{ref_id_field} = {value!r}",
                    )

            # Unique IDs
            if rid in seen_ids:
                report.add(entity, rid, id_field, "duplicate identifier")
            else:
                seen_ids[rid] = True

            # Full-row duplicate detection (ignoring the id field so a
            # deliberately-duplicated record with a reused id still counts)
            row_key = tuple(sorted((k, str(v)) for k, v in record.items() if k != id_field))
            if row_key in seen_rows:
                report.add(entity, rid, "<record>", "duplicate record content")
            else:
                seen_rows[row_key] = True

    return report
