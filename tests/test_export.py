import json
import sqlite3
from pathlib import Path

from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.export import export_dataset
from testdatapro.generators import generate_dataset


def base_dataset():
    config = GenerationConfig(seed=3, counts=EntityCounts(users=15, products=8, orders=20, transactions=20))
    return generate_dataset(config)


def test_csv_export_creates_files_with_all_rows(tmp_path):
    dataset = base_dataset()
    locations = export_dataset(dataset, tmp_path, formats=["csv"])
    for entity, path in locations["csv"].items():
        p = Path(path)
        assert p.exists()
        lines = p.read_text(encoding="utf-8").splitlines()
        # header + one row per record
        assert len(lines) == len(dataset[entity]) + 1


def test_json_export_round_trips_all_data(tmp_path):
    dataset = base_dataset()
    locations = export_dataset(dataset, tmp_path, formats=["json"])
    loaded = json.loads(Path(locations["json"]).read_text(encoding="utf-8"))
    for entity in dataset:
        assert len(loaded[entity]) == len(dataset[entity])


def test_sqlite_export_creates_tables_with_correct_counts(tmp_path):
    dataset = base_dataset()
    locations = export_dataset(dataset, tmp_path, formats=["sqlite"])
    conn = sqlite3.connect(locations["sqlite"])
    try:
        cur = conn.cursor()
        for entity in dataset:
            cur.execute(f"SELECT COUNT(*) FROM {entity}")
            count = cur.fetchone()[0]
            assert count == len(dataset[entity])
    finally:
        conn.close()


def test_relationships_consistent_across_formats(tmp_path):
    dataset = base_dataset()
    locations = export_dataset(dataset, tmp_path, formats=["csv", "json", "sqlite"])

    json_data = json.loads(Path(locations["json"]).read_text(encoding="utf-8"))
    json_order_user_ids = {o["user_id"] for o in json_data["orders"]}

    conn = sqlite3.connect(locations["sqlite"])
    try:
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT user_id FROM orders")
        sqlite_order_user_ids = {row[0] for row in cur.fetchall()}
    finally:
        conn.close()

    assert json_order_user_ids == sqlite_order_user_ids


def test_export_handles_edge_case_mutated_values(tmp_path):
    dataset = base_dataset()
    # simulate what edge-case injection can leave behind
    dataset["products"][0]["price"] = ["unexpected", "type"]
    locations = export_dataset(dataset, tmp_path, formats=["csv", "json", "sqlite"])
    assert Path(locations["csv"]["products"]).exists()
    assert Path(locations["json"]).exists()
    conn = sqlite3.connect(locations["sqlite"])
    conn.execute("SELECT * FROM products").fetchall()
    conn.close()
