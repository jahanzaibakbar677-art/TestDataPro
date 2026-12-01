"""Export datasets to CSV, JSON, and SQLite.

All three formats are generated from the same in-memory dataset, so
relationships (foreign keys) are guaranteed to match across formats -
there is no per-format re-derivation that could drift.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

_SQLITE_SCHEMA = {
    # Deliberately no PRIMARY KEY / FOREIGN KEY constraints on the business
    # id columns: edge-case injection can legitimately produce duplicate
    # ids or dangling references, and export must still succeed so that
    # the exported data can be validated and reported on downstream. An
    # indexed (non-unique) column on each id still keeps lookups fast.
    "users": """
        CREATE TABLE users (
            row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            first_name TEXT, last_name TEXT, email TEXT, phone TEXT,
            address TEXT, city TEXT, state TEXT, zip_code TEXT,
            country TEXT, signup_date TEXT, status TEXT
        )
    """,
    "products": """
        CREATE TABLE products (
            row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id TEXT,
            name TEXT, category TEXT, price REAL, stock_quantity INTEGER,
            status TEXT
        )
    """,
    "orders": """
        CREATE TABLE orders (
            row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT,
            user_id TEXT, product_id TEXT, quantity INTEGER,
            unit_price REAL, total_amount REAL, order_date TEXT, status TEXT
        )
    """,
    "transactions": """
        CREATE TABLE transactions (
            row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT,
            order_id TEXT, amount REAL, payment_method TEXT, status TEXT,
            transaction_date TEXT
        )
    """,
}
_INDEX_DDL = [
    "CREATE INDEX idx_users_user_id ON users(user_id)",
    "CREATE INDEX idx_products_product_id ON products(product_id)",
    "CREATE INDEX idx_orders_order_id ON orders(order_id)",
    "CREATE INDEX idx_orders_user_id ON orders(user_id)",
    "CREATE INDEX idx_orders_product_id ON orders(product_id)",
    "CREATE INDEX idx_transactions_transaction_id ON transactions(transaction_id)",
    "CREATE INDEX idx_transactions_order_id ON transactions(order_id)",
]

_COLUMN_ORDER = {
    "users": [
        "user_id", "first_name", "last_name", "email", "phone", "address",
        "city", "state", "zip_code", "country", "signup_date", "status",
    ],
    "products": ["product_id", "name", "category", "price", "stock_quantity", "status"],
    "orders": [
        "order_id", "user_id", "product_id", "quantity", "unit_price",
        "total_amount", "order_date", "status",
    ],
    "transactions": [
        "transaction_id", "order_id", "amount", "payment_method", "status",
        "transaction_date",
    ],
}


def _serializable(value):
    """Coerce a value for CSV/SQLite storage (edge-case injection can leave
    lists/dicts in a field; stringify rather than crash the export)."""
    if isinstance(value, (list, dict)):
        return json.dumps(value)
    return value


def export_csv(dataset: dict, out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    locations = {}
    for entity, records in dataset.items():
        path = out_dir / f"{entity}.csv"
        columns = _COLUMN_ORDER.get(entity)
        if columns is None:
            keys: list = []
            for r in records:
                for k in r:
                    if k not in keys:
                        keys.append(k)
            columns = keys
        else:
            extra = sorted({k for r in records for k in r if k not in columns})
            columns = columns + extra
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for record in records:
                writer.writerow({k: _serializable(record.get(k)) for k in columns})
        locations[entity] = str(path)
    return locations


def export_json(dataset: dict, out_path: Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(dataset, fh, indent=2, default=str)
    return str(out_path)


def export_sqlite(dataset: dict, out_path: Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    conn = sqlite3.connect(out_path)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")  # synthetic data may intentionally violate FKs
        cur = conn.cursor()
        for entity, ddl in _SQLITE_SCHEMA.items():
            cur.execute(ddl)
        for ddl in _INDEX_DDL:
            cur.execute(ddl)
        for entity, columns in _COLUMN_ORDER.items():
            records = dataset.get(entity, [])
            placeholders = ", ".join("?" for _ in columns)
            col_list = ", ".join(columns)
            rows = [tuple(_serializable(r.get(c)) for c in columns) for r in records]
            if rows:
                cur.executemany(
                    f"INSERT INTO {entity} ({col_list}) VALUES ({placeholders})", rows
                )
        conn.commit()
    finally:
        conn.close()
    return str(out_path)


def export_dataset(dataset: dict, out_dir: Path, formats: list | None = None) -> dict:
    """Export ``dataset`` in the requested formats (default: all three).

    Returns a dict of export locations, e.g.
    ``{"csv": {...}, "json": "...", "sqlite": "..."}``.
    """
    formats = formats or ["csv", "json", "sqlite"]
    out_dir = Path(out_dir)
    locations: dict = {}
    if "csv" in formats:
        locations["csv"] = export_csv(dataset, out_dir / "csv")
    if "json" in formats:
        locations["json"] = export_json(dataset, out_dir / "json" / "dataset.json")
    if "sqlite" in formats:
        locations["sqlite"] = export_sqlite(dataset, out_dir / "sqlite" / "dataset.db")
    return locations
