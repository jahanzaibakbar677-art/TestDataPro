import json
import sqlite3
from pathlib import Path

from testdatapro.cli import main


def test_generate_command_writes_dataset(tmp_path):
    workdir = tmp_path / "ws"
    rc = main(["--workdir", str(workdir), "generate", "--users", "10", "--products", "5",
               "--orders", "15", "--transactions", "15", "--seed", "1"])
    assert rc == 0
    data = json.loads((workdir / "dataset.json").read_text(encoding="utf-8"))
    assert len(data["users"]) == 10
    assert len(data["orders"]) == 15


def test_full_cli_pipeline(tmp_path):
    workdir = tmp_path / "ws"

    rc = main(["--workdir", str(workdir), "generate", "--users", "20", "--products", "10",
               "--orders", "30", "--transactions", "30", "--seed", "7"])
    assert rc == 0

    rc = main(["--workdir", str(workdir), "edge-cases",
               "--scenario", "missing_values=0.2", "--scenario", "invalid_emails=0.1", "--seed", "3"])
    assert rc == 0

    rc = main(["--workdir", str(workdir), "mask", "--field", "users.email", "--field", "users.phone", "--seed", "1"])
    assert rc == 0

    rc = main(["--workdir", str(workdir), "validate", "--verbose"])
    assert rc == 0  # no --fail-on-error, so exit 0 even with validation errors

    rc = main(["--workdir", str(workdir), "export", "--formats", "csv,json,sqlite"])
    assert rc == 0

    rc = main(["--workdir", str(workdir), "summary"])
    assert rc == 0

    state = json.loads((workdir / "state.json").read_text(encoding="utf-8"))
    assert state["edge_cases_injected"]["missing_values"] > 0 or state["edge_cases_injected"]["invalid_emails"] > 0
    assert "users" in state["masking_operations"]
    assert "validation" in state

    report_json = json.loads((workdir / "reports" / "report.json").read_text(encoding="utf-8"))
    assert report_json["total_records"] == 20 + 10 + 30 + 30
    assert (workdir / "reports" / "report.html").exists()

    exports = state["export_locations"]
    assert Path(exports["sqlite"]).exists()
    conn = sqlite3.connect(exports["sqlite"])
    conn.execute("SELECT COUNT(*) FROM users").fetchone()
    conn.close()


def test_validate_fail_on_error_exit_code(tmp_path):
    workdir = tmp_path / "ws"
    main(["--workdir", str(workdir), "generate", "--users", "20", "--products", "10",
          "--orders", "30", "--transactions", "30", "--seed", "4"])
    main(["--workdir", str(workdir), "edge-cases", "--scenario", "negative_values=0.5", "--seed", "1"])
    rc = main(["--workdir", str(workdir), "validate", "--fail-on-error"])
    assert rc == 1


def test_export_before_generate_errors_cleanly(tmp_path):
    workdir = tmp_path / "ws"
    rc = main(["--workdir", str(workdir), "export"])
    assert rc == 2


def test_edge_cases_unknown_scenario_errors(tmp_path):
    workdir = tmp_path / "ws"
    main(["--workdir", str(workdir), "generate", "--users", "5", "--products", "5",
          "--orders", "5", "--transactions", "5"])
    rc = main(["--workdir", str(workdir), "edge-cases", "--scenario", "not_a_scenario=0.1"])
    assert rc == 2


def test_mask_bad_field_format_errors(tmp_path):
    workdir = tmp_path / "ws"
    main(["--workdir", str(workdir), "generate", "--users", "5", "--products", "5",
          "--orders", "5", "--transactions", "5"])
    rc = main(["--workdir", str(workdir), "mask", "--field", "bad_field_no_dot"])
    assert rc == 2
