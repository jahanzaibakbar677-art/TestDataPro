"""End-to-end workflow test: Generate -> Inject edge cases -> Mask ->
Validate -> Export -> Report, exercised through the public library API
(the CLI equivalent is covered in test_cli.py)."""

import json
import sqlite3
from pathlib import Path

from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.edge_cases import EdgeCaseConfig, inject_edge_cases
from testdatapro.export import export_dataset
from testdatapro.generators import generate_dataset
from testdatapro.masking import mask_dataset
from testdatapro.reporting import build_report, write_html_report, write_json_report
from testdatapro.validation import validate_dataset


def test_end_to_end_workflow(tmp_path):
    # 1. Generate
    config = GenerationConfig(seed=2026, counts=EntityCounts(users=150, products=60, orders=400, transactions=400))
    dataset = generate_dataset(config)
    assert all(len(v) > 0 for v in dataset.values())

    # 2. Inject edge cases
    edge_config = EdgeCaseConfig(
        frequencies={
            "missing_values": 0.05,
            "duplicate_records": 0.02,
            "invalid_emails": 0.03,
            "negative_values": 0.02,
            "extreme_values": 0.01,
            "invalid_dates": 0.02,
            "empty_strings": 0.02,
            "unexpected_types": 0.01,
            "boundary_values": 0.01,
        },
        seed=55,
    )
    edge_report = inject_edge_cases(dataset, edge_config)
    assert sum(edge_report.values()) > 0

    # 3. Mask
    masked, mask_report = mask_dataset(
        dataset,
        {"users": ["first_name", "last_name", "email", "phone", "address"]},
        seed=11,
    )
    assert mask_report["users"]["email"] > 0

    # 4. Validate
    validation = validate_dataset(masked)
    # With edge cases deliberately injected, we expect real validation failures
    assert validation.error_count > 0
    assert validation.invalid_record_count > 0

    # 5. Export
    export_locations = export_dataset(masked, tmp_path / "exports", formats=["csv", "json", "sqlite"])
    for entity_path in export_locations["csv"].values():
        assert Path(entity_path).exists()
    assert Path(export_locations["json"]).exists()
    assert Path(export_locations["sqlite"]).exists()

    conn = sqlite3.connect(export_locations["sqlite"])
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        assert cur.fetchone()[0] == len(masked["users"])
    finally:
        conn.close()

    # 6. Report
    report = build_report(
        masked,
        edge_case_report=edge_report,
        masking_report=mask_report,
        validation_report=validation,
        export_locations=export_locations,
        seed=config.seed,
    )
    json_path = write_json_report(report, tmp_path / "reports" / "report.json")
    html_path = write_html_report(report, tmp_path / "reports" / "report.html")

    reloaded = json.loads(Path(json_path).read_text(encoding="utf-8"))
    assert reloaded["invalid_record_count"] == validation.invalid_record_count
    assert reloaded["total_records"] == sum(len(v) for v in masked.values())
    assert "<html" in Path(html_path).read_text(encoding="utf-8")


def test_idempotent_rerun_with_same_seeds_matches(tmp_path):
    """Running the whole pipeline twice with identical seeds must produce
    byte-identical datasets (reproducibility is a hard requirement)."""
    def run_once():
        config = GenerationConfig(seed=4, counts=EntityCounts(users=40, products=20, orders=80, transactions=80))
        dataset = generate_dataset(config)
        inject_edge_cases(dataset, EdgeCaseConfig(frequencies={"missing_values": 0.1}, seed=9))
        masked, _ = mask_dataset(dataset, {"users": ["email"]}, seed=2)
        return masked

    assert run_once() == run_once()
