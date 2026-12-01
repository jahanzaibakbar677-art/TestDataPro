"""JSON and HTML reporting for a full pipeline run."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def build_report(
    dataset: dict,
    edge_case_report: dict | None = None,
    masking_report: dict | None = None,
    validation_report=None,
    export_locations: dict | None = None,
    seed: int | None = None,
) -> dict:
    dataset_sizes = {entity: len(records) for entity, records in dataset.items()}

    if validation_report is None:
        validation_dict, invalid_count = None, None
    elif hasattr(validation_report, "to_dict"):
        validation_dict = validation_report.to_dict()
        invalid_count = validation_report.invalid_record_count
    else:
        validation_dict = validation_report
        invalid_count = validation_report.get("invalid_record_count")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "records_generated": dataset_sizes,
        "total_records": sum(dataset_sizes.values()),
        "edge_cases_injected": edge_case_report or {},
        "masking_operations": masking_report or {},
        "validation": validation_dict,
        "invalid_record_count": invalid_count,
        "export_locations": export_locations or {},
    }
    return report


def write_json_report(report: dict, out_path: Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=str)
    return str(out_path)


def _html_table(rows: list, headers: list) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = ""
    for row in rows:
        body += "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
    return f"<table border='1' cellpadding='6' cellspacing='0'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html_report(report: dict) -> str:
    sizes_rows = [(k, v) for k, v in report["records_generated"].items()]
    edge_rows = [(k, v) for k, v in report["edge_cases_injected"].items()]
    masking_rows = []
    for entity, fields in report["masking_operations"].items():
        for fname, count in fields.items():
            masking_rows.append((entity, fname, count))
    validation = report.get("validation") or {}
    errors_by_entity = validation.get("errors_by_entity", {})
    validation_rows = [(k, v) for k, v in errors_by_entity.items()]
    export_rows = []
    for fmt, loc in report.get("export_locations", {}).items():
        export_rows.append((fmt, loc if isinstance(loc, str) else json.dumps(loc)))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>TestDataPro Report</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif; margin: 2rem; color: #1a1a1a; }}
  h1 {{ margin-bottom: 0; }}
  .meta {{ color: #666; margin-bottom: 1.5rem; }}
  h2 {{ margin-top: 2rem; border-bottom: 2px solid #eee; padding-bottom: .25rem; }}
  table {{ border-collapse: collapse; margin-top: .5rem; }}
  th {{ background: #f4f4f4; text-align: left; }}
  .stat {{ display: inline-block; margin-right: 2rem; }}
  .stat .n {{ font-size: 1.6rem; font-weight: bold; display: block; }}
</style>
</head>
<body>
<h1>TestDataPro Generation Report</h1>
<div class="meta">Generated: {report.get('generated_at')} &middot; Seed: {report.get('seed')}</div>

<div>
  <div class="stat"><span class="n">{report.get('total_records', 0)}</span>Total records</div>
  <div class="stat"><span class="n">{report.get('invalid_record_count', 0) or 0}</span>Invalid records</div>
  <div class="stat"><span class="n">{sum(report.get('edge_cases_injected', {}).values())}</span>Edge cases injected</div>
</div>

<h2>Dataset sizes</h2>
{_html_table(sizes_rows, ["Entity", "Records"])}

<h2>Edge cases injected</h2>
{_html_table(edge_rows, ["Scenario", "Records touched"]) if edge_rows else "<p>None injected.</p>"}

<h2>Masking operations</h2>
{_html_table(masking_rows, ["Entity", "Field", "Values masked"]) if masking_rows else "<p>No masking performed.</p>"}

<h2>Validation results</h2>
<p>Total errors: {validation.get('error_count', 0)} &middot; Invalid records: {validation.get('invalid_record_count', 0)}</p>
{_html_table(validation_rows, ["Entity", "Error count"]) if validation_rows else "<p>No validation errors.</p>"}

<h2>Export locations</h2>
{_html_table(export_rows, ["Format", "Location"]) if export_rows else "<p>Not exported.</p>"}

</body>
</html>"""
    return html


def write_html_report(report: dict, out_path: Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(render_html_report(report))
    return str(out_path)
