"""Command-line interface for TestDataPro.

Commands operate on a workspace directory holding the current dataset
(``dataset.json``) plus accumulated run state (``state.json``), so they can
be chained: generate -> edge-cases -> mask -> validate -> export -> summary.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import export as export_mod
from . import reporting
from .config import EntityCounts, GenerationConfig
from .edge_cases import ALL_SCENARIOS, EdgeCaseConfig, inject_edge_cases
from .generators import generate_dataset
from .masking import mask_dataset
from .validation import validate_dataset

DATASET_FILE = "dataset.json"
STATE_FILE = "state.json"


def _workdir(args) -> Path:
    path = Path(args.workdir)
    path.mkdir(parents=True, exist_ok=True)
    return path


class WorkspaceError(Exception):
    """Raised when a command needs a dataset/state that isn't there yet."""


def _load_dataset(workdir: Path) -> dict:
    path = workdir / DATASET_FILE
    if not path.exists():
        raise WorkspaceError(f"no dataset found in {workdir} (run 'generate' first)")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _save_dataset(workdir: Path, dataset: dict) -> None:
    with open(workdir / DATASET_FILE, "w", encoding="utf-8") as fh:
        json.dump(dataset, fh, indent=2, default=str)


def _load_state(workdir: Path) -> dict:
    path = workdir / STATE_FILE
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"seed": None, "edge_cases_injected": {}, "masking_operations": {}, "export_locations": {}}


def _save_state(workdir: Path, state: dict) -> None:
    with open(workdir / STATE_FILE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, default=str)


def cmd_generate(args) -> int:
    workdir = _workdir(args)
    counts = EntityCounts(
        users=args.users, products=args.products, orders=args.orders,
        transactions=args.transactions,
    )
    config = GenerationConfig(seed=args.seed, counts=counts)
    dataset = generate_dataset(config)
    _save_dataset(workdir, dataset)
    state = _load_state(workdir)
    state["seed"] = args.seed
    state["config"] = config.to_dict()
    _save_state(workdir, state)
    sizes = {k: len(v) for k, v in dataset.items()}
    print(f"Generated dataset (seed={args.seed}): {sizes}")
    return 0


def cmd_edge_cases(args) -> int:
    workdir = _workdir(args)
    dataset = _load_dataset(workdir)
    frequencies = {}
    for item in args.scenario or []:
        name, _, freq = item.partition("=")
        if name not in ALL_SCENARIOS:
            print(f"error: unknown scenario {name!r}. Choices: {', '.join(ALL_SCENARIOS)}", file=sys.stderr)
            return 2
        frequencies[name] = float(freq) if freq else 0.1
    if not frequencies:
        print("error: provide at least one --scenario name=frequency", file=sys.stderr)
        return 2
    edge_config = EdgeCaseConfig(frequencies=frequencies, seed=args.seed)
    report = inject_edge_cases(dataset, edge_config)
    _save_dataset(workdir, dataset)
    state = _load_state(workdir)
    existing = state.get("edge_cases_injected", {})
    for k, v in report.items():
        existing[k] = existing.get(k, 0) + v
    state["edge_cases_injected"] = existing
    _save_state(workdir, state)
    print(f"Injected edge cases: {report}")
    return 0


def cmd_mask(args) -> int:
    workdir = _workdir(args)
    dataset = _load_dataset(workdir)
    fields_by_entity: dict = {}
    for item in args.field or []:
        if "." not in item:
            print(f"error: --field must be entity.field, got {item!r}", file=sys.stderr)
            return 2
        entity, _, fname = item.partition(".")
        fields_by_entity.setdefault(entity, []).append(fname)
    if not fields_by_entity:
        print("error: provide at least one --field entity.field", file=sys.stderr)
        return 2
    masked, report = mask_dataset(dataset, fields_by_entity, seed=args.seed)
    _save_dataset(workdir, masked)
    state = _load_state(workdir)
    existing = state.get("masking_operations", {})
    for entity, fields in report.items():
        entity_counts = existing.setdefault(entity, {})
        for fname, count in fields.items():
            entity_counts[fname] = entity_counts.get(fname, 0) + count
    state["masking_operations"] = existing
    _save_state(workdir, state)
    print(f"Masked fields: {report}")
    return 0


def cmd_validate(args) -> int:
    workdir = _workdir(args)
    dataset = _load_dataset(workdir)
    result = validate_dataset(dataset)
    state = _load_state(workdir)
    state["validation"] = result.to_dict()
    _save_state(workdir, state)
    print(
        f"Validation: {result.error_count} error(s) across "
        f"{result.invalid_record_count} record(s)."
    )
    if args.verbose:
        for err in result.errors[: args.limit]:
            print(f"  [{err.entity}] {err.record_id} / {err.field}: {err.message}")
    return 1 if (args.fail_on_error and result.error_count) else 0


def cmd_export(args) -> int:
    workdir = _workdir(args)
    dataset = _load_dataset(workdir)
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    out_dir = Path(args.out) if args.out else workdir / "exports"
    locations = export_mod.export_dataset(dataset, out_dir, formats)
    state = _load_state(workdir)
    state["export_locations"] = locations
    _save_state(workdir, state)
    print(f"Exported to: {locations}")
    return 0


def cmd_summary(args) -> int:
    workdir = _workdir(args)
    dataset = _load_dataset(workdir)
    state = _load_state(workdir)
    report = reporting.build_report(
        dataset,
        edge_case_report=state.get("edge_cases_injected"),
        masking_report=state.get("masking_operations"),
        validation_report=state.get("validation"),
        export_locations=state.get("export_locations"),
        seed=state.get("seed"),
    )
    json_path = reporting.write_json_report(report, workdir / "reports" / "report.json")
    html_path = reporting.write_html_report(report, workdir / "reports" / "report.html")
    print(json.dumps(report, indent=2, default=str))
    print(f"\nReports written: {json_path}, {html_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="testdatapro",
        description="Generate, inject edge cases into, mask, validate, export, "
                     "and report on synthetic test datasets.",
    )
    parser.add_argument(
        "--workdir", default="./testdatapro_workspace",
        help="Workspace directory holding the current dataset and run state (default: %(default)s)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate a new synthetic dataset")
    p_gen.add_argument("--users", type=int, default=100)
    p_gen.add_argument("--products", type=int, default=50)
    p_gen.add_argument("--orders", type=int, default=200)
    p_gen.add_argument("--transactions", type=int, default=200)
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.set_defaults(func=cmd_generate)

    p_edge = sub.add_parser("edge-cases", help="Inject edge-case scenarios into the current dataset")
    p_edge.add_argument(
        "--scenario", action="append",
        help=f"name=frequency, repeatable. Scenarios: {', '.join(ALL_SCENARIOS)}",
    )
    p_edge.add_argument("--seed", type=int, default=123)
    p_edge.set_defaults(func=cmd_edge_cases)

    p_mask = sub.add_parser("mask", help="Mask selected fields in the current dataset")
    p_mask.add_argument("--field", action="append", help="entity.field, repeatable")
    p_mask.add_argument("--seed", type=int, default=0)
    p_mask.set_defaults(func=cmd_mask)

    p_val = sub.add_parser("validate", help="Validate the current dataset")
    p_val.add_argument("--verbose", action="store_true", help="Print individual errors")
    p_val.add_argument("--limit", type=int, default=20, help="Max errors to print with --verbose")
    p_val.add_argument("--fail-on-error", action="store_true", help="Exit 1 if any validation errors found")
    p_val.set_defaults(func=cmd_validate)

    p_exp = sub.add_parser("export", help="Export the current dataset")
    p_exp.add_argument("--formats", default="csv,json,sqlite", help="Comma-separated: csv,json,sqlite")
    p_exp.add_argument("--out", default=None, help="Output directory (default: <workdir>/exports)")
    p_exp.set_defaults(func=cmd_export)

    p_sum = sub.add_parser("summary", help="Display a generation summary and write JSON/HTML reports")
    p_sum.set_defaults(func=cmd_summary)

    return parser


def main(argv: list | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except WorkspaceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - defensive top-level handler
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
