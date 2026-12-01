# TestDataPro

A reusable Python framework for generating realistic synthetic test datasets,
injecting deliberate edge cases, masking sensitive-looking fields, validating
data quality, and exporting to CSV, JSON, and SQLite with JSON/HTML reports.

All generated data is entirely synthetic. No real personal data is used or
required anywhere in this project.

## 1. Overview and architecture

```
testdatapro/
  config.py        GenerationConfig / EntityCounts: seed, record counts, distributions
  generators/       users, products, orders, transactions generators (stdlib random only)
  edge_cases.py     9 configurable edge-case injection scenarios
  masking.py        format-preserving masking for names/emails/phones/addresses
  validation.py     schema-driven validator (required fields, types, ranges,
                     emails, dates, referential integrity, duplicates)
  export.py         CSV / JSON / SQLite export from one shared in-memory dataset
  reporting.py      JSON + HTML report generation
  cli.py            argparse-based CLI chaining all of the above
tests/              pytest suite (51 tests) covering every module + a CLI
                    pipeline test + a full end-to-end workflow test
sample_output/      a small real run's output (dataset + reports), checked in
                    as an example
```

Entities and their relationships:

- **Users** (`user_id`) — name, email, phone, address, signup date, status
- **Products** (`product_id`) — name, category, price, stock, status
- **Orders** (`order_id`) — references `user_id` and `product_id`, quantity,
  unit price, total amount, status
- **Transactions** (`transaction_id`) — references `order_id`, amount,
  payment method, status

A single `random.Random(seed)` instance is threaded through every generator
call in a fixed order, so the same seed always reproduces byte-identical
output.

## 2. Installation

Requires Python 3.10+. No third-party dependencies are required for the core
library (generation, edge cases, masking, validation, export, CLI) — it is
built entirely on the standard library. `pytest` is required to run the test
suite.

```bash
cd 48_TestDataPro
python3 -m pip install -e .   # optional: installs the `testdatapro` command
# or just run it in place:
python3 -m testdatapro --help
```

## 3. CLI commands

All commands operate on a workspace directory (`--workdir`, default
`./testdatapro_workspace`) that holds the current dataset (`dataset.json`)
and accumulated run state (`state.json`), so commands chain together.

```bash
testdatapro --workdir ws generate --users 500 --products 150 --orders 2000 --transactions 2000 --seed 2026
testdatapro --workdir ws edge-cases --scenario missing_values=0.04 --scenario invalid_emails=0.03 --seed 99
testdatapro --workdir ws mask --field users.email --field users.phone --seed 7
testdatapro --workdir ws validate --verbose --limit 10 [--fail-on-error]
testdatapro --workdir ws export --formats csv,json,sqlite
testdatapro --workdir ws summary
```

| Command      | Purpose |
|--------------|---------|
| `generate`   | Create a new dataset: `--users/--products/--orders/--transactions`, `--seed` |
| `edge-cases` | Inject scenarios: repeatable `--scenario name=frequency` (0.0–1.0) |
| `mask`       | Mask fields: repeatable `--field entity.field` |
| `validate`   | Run full validation; `--verbose` prints individual errors; `--fail-on-error` sets exit code 1 |
| `export`     | Export current dataset: `--formats csv,json,sqlite`, `--out DIR` |
| `summary`    | Print a summary and write `reports/report.json` + `reports/report.html` |

Unknown scenarios, malformed `--field` values, or running a command before
`generate` all produce a clear error message and a non-zero exit code rather
than a traceback.

## 4. Dataset generation examples

```bash
# Library usage
python3 -c "
from testdatapro.config import GenerationConfig, EntityCounts
from testdatapro.generators import generate_dataset

config = GenerationConfig(seed=42, counts=EntityCounts(users=100, products=50, orders=200, transactions=200))
dataset = generate_dataset(config)
print({k: len(v) for k, v in dataset.items()})
"
```

Distributions (status mixes, categories, payment methods) and ranges (price,
order quantity) are all configurable on `GenerationConfig`; see
`config.py` for every field and its default.

## 5. Edge-case configuration

Nine scenarios are available, each with an independently configurable
frequency (fraction of records in the targeted entity/entities):

`missing_values`, `duplicate_records`, `invalid_emails`, `negative_values`,
`extreme_values`, `invalid_dates`, `empty_strings`, `unexpected_types`,
`boundary_values`.

```python
from testdatapro.edge_cases import EdgeCaseConfig, inject_edge_cases

report = inject_edge_cases(dataset, EdgeCaseConfig(
    frequencies={"missing_values": 0.05, "invalid_emails": 0.03, "negative_values": 0.02},
    seed=55,
))
# report == {"missing_values": 186, "invalid_emails": 15, "negative_values": 85, ...}
```

`inject_edge_cases` mutates the dataset in place and returns exactly how many
records each scenario touched — nothing is injected silently.

## 6. Masking functionality

Reusable, format-preserving masking functions in `masking.py`:
`mask_name`, `mask_email` (keeps the domain), `mask_phone` (keeps the format
and last two digits), `mask_address` (keeps the house number), and a generic
fallback for any other configurable field. Masking is deterministic per
value for a given seed.

```python
from testdatapro.masking import mask_dataset

masked, report = mask_dataset(dataset, {"users": ["email", "phone", "address"]}, seed=7)
```

## 7. Validation

`validate_dataset` checks, per entity: required fields, data types, unique
identifiers, email formats, date formats, numeric ranges, allowed
enum-like values, referential integrity (orders → users/products,
transactions → orders), and duplicate record content. Every failure is a
`ValidationError(entity, record_id, field, message)` so it can be traced to
a specific record.

```python
from testdatapro.validation import validate_dataset

report = validate_dataset(dataset)
print(report.error_count, report.invalid_record_count, report.by_entity())
```

## 8. Export formats

`export_dataset(dataset, out_dir, formats=["csv", "json", "sqlite"])` writes
all formats from the same in-memory dataset, so relationships are
guaranteed to match across formats:

- **CSV** — one file per entity (`users.csv`, `products.csv`, ...)
- **JSON** — a single `dataset.json` with all four entities
- **SQLite** — a single `dataset.db`; tables have no `PRIMARY KEY`/`FOREIGN
  KEY` constraints on the business id columns (only indexes), deliberately,
  because edge-case injection can legitimately produce duplicate ids or
  dangling references and export must still succeed so the dirty data can
  be validated and reported on downstream

## 9. Running tests

```bash
python3 -m pytest -q
```

51 tests covering: reproducible generation, unique IDs, entity
relationships, all 9 edge-case scenarios, masking correctness and
determinism, every validation rule, CSV/JSON/SQLite export (including
relationship consistency across formats and edge-case-mutated values),
CLI behavior (success and error paths), report generation, and two
full end-to-end workflow tests (Generate → Inject → Mask → Validate →
Export → Report), including an idempotent-rerun check for
reproducibility.

## 10. Known limitations

- **No `ruff`, no network access in the build environment.** `ruff`
  could not be installed (PyPI was unreachable), so static-lint results are
  not available for this build. The code follows a consistent style by
  hand, but linting has not actually been run — don't take its absence as a
  pass.
- **No `Faker`.** Synthetic names/addresses/emails are drawn from small
  curated lists in `generators/base.py` rather than a dedicated faker
  library (also unavailable without network access), so variety is more
  limited than a full faker dataset would give.
- **Orders are single-line-item.** Each order references exactly one
  product; there is no separate order-line-items table.
- **SQLite export has no primary/foreign key constraints** on business id
  columns by design (see §8) — don't rely on SQLite itself to catch
  integrity problems; use `validate_dataset` for that.
- **No distribution/CLI package has been published** — this is run via
  `python -m testdatapro` or an editable install, not from PyPI.
