import json
from pathlib import Path

from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.edge_cases import EdgeCaseConfig, inject_edge_cases
from testdatapro.export import export_dataset
from testdatapro.generators import generate_dataset
from testdatapro.masking import mask_dataset
from testdatapro.reporting import build_report, write_html_report, write_json_report
from testdatapro.validation import validate_dataset


def test_build_report_contains_all_required_sections(tmp_path):
    config = GenerationConfig(seed=9, counts=EntityCounts(users=20, products=10, orders=30, transactions=30))
    dataset = generate_dataset(config)
    edge_report = inject_edge_cases(dataset, EdgeCaseConfig(frequencies={"missing_values": 0.2}, seed=1))
    masked, mask_report = mask_dataset(dataset, {"users": ["email"]}, seed=1)
    validation = validate_dataset(masked)
    export_locations = export_dataset(masked, tmp_path, formats=["json"])

    report = build_report(
        masked,
        edge_case_report=edge_report,
        masking_report=mask_report,
        validation_report=validation,
        export_locations=export_locations,
        seed=config.seed,
    )

    assert report["records_generated"]["users"] == 20
    assert report["total_records"] == 20 + 10 + 30 + 30
    assert report["edge_cases_injected"]["missing_values"] >= 0
    assert report["masking_operations"]["users"]["email"] == 20
    assert report["validation"]["error_count"] == validation.error_count
    assert report["invalid_record_count"] == validation.invalid_record_count
    assert "json" in report["export_locations"]


def test_json_report_is_valid_json_on_disk(tmp_path):
    report = {"records_generated": {"users": 5}, "total_records": 5}
    path = write_json_report(report, tmp_path / "report.json")
    loaded = json.loads(Path(path).read_text(encoding="utf-8"))
    assert loaded["total_records"] == 5


def test_html_report_contains_key_sections(tmp_path):
    config = GenerationConfig(seed=2, counts=EntityCounts(users=10, products=5, orders=10, transactions=10))
    dataset = generate_dataset(config)
    validation = validate_dataset(dataset)
    report = build_report(dataset, validation_report=validation, seed=2)
    path = write_html_report(report, tmp_path / "report.html")
    html = Path(path).read_text(encoding="utf-8")
    assert "<html" in html
    assert "Dataset sizes" in html
    assert "Validation results" in html
    assert "Export locations" in html
