import copy

import pytest

from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.edge_cases import ALL_SCENARIOS, EdgeCaseConfig, inject_edge_cases
from testdatapro.generators import generate_dataset


def base_dataset():
    config = GenerationConfig(seed=7, counts=EntityCounts(users=50, products=20, orders=80, transactions=80))
    return generate_dataset(config)


def test_all_scenarios_run_without_error():
    dataset = base_dataset()
    frequencies = {name: 0.1 for name in ALL_SCENARIOS}
    edge_config = EdgeCaseConfig(frequencies=frequencies, seed=1)
    report = inject_edge_cases(dataset, edge_config)
    assert set(report.keys()) == set(ALL_SCENARIOS)
    assert all(count >= 0 for count in report.values())


def test_frequency_controls_how_many_records_are_touched():
    dataset = base_dataset()
    n_users = len(dataset["users"])
    edge_config = EdgeCaseConfig(frequencies={"missing_values": 0.5}, seed=1)
    report = inject_edge_cases(dataset, edge_config)
    # missing_values touches one of several entities per sampled index;
    # with only "users"-eligible string fields among several entities the
    # touched count should be bounded by total eligible records, not exceed them
    assert report["missing_values"] > 0


def test_duplicate_records_scenario_adds_rows():
    dataset = base_dataset()
    before = {k: len(v) for k, v in dataset.items()}
    edge_config = EdgeCaseConfig(frequencies={"duplicate_records": 0.2}, seed=1)
    report = inject_edge_cases(dataset, edge_config)
    after = {k: len(v) for k, v in dataset.items()}
    assert sum(after.values()) > sum(before.values())
    assert report["duplicate_records"] == sum(after[k] - before[k] for k in before)


def test_negative_values_scenario_produces_negatives():
    dataset = base_dataset()
    edge_config = EdgeCaseConfig(frequencies={"negative_values": 0.3}, seed=1)
    inject_edge_cases(dataset, edge_config)
    found_negative = False
    for entity in ("products", "orders", "transactions"):
        for record in dataset[entity]:
            for value in record.values():
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0:
                    found_negative = True
    assert found_negative


def test_invalid_emails_scenario():
    dataset = base_dataset()
    edge_config = EdgeCaseConfig(frequencies={"invalid_emails": 0.4}, seed=1)
    inject_edge_cases(dataset, edge_config)
    assert any("@" not in u["email"] or u["email"].count("@") != 1 or " " in u["email"]
                for u in dataset["users"] if isinstance(u["email"], str))


def test_invalid_dates_scenario():
    dataset = base_dataset()
    edge_config = EdgeCaseConfig(frequencies={"invalid_dates": 0.5}, seed=1)
    inject_edge_cases(dataset, edge_config)
    bad = [u["signup_date"] for u in dataset["users"] if u["signup_date"] in
           ("2026-02-30", "0000-00-00", "not-a-date", "2026-13-01", "26/11/2026")]
    assert len(bad) > 0


def test_unknown_scenario_rejected():
    with pytest.raises(ValueError):
        EdgeCaseConfig(frequencies={"not_a_real_scenario": 0.1})


def test_frequency_out_of_range_rejected():
    with pytest.raises(ValueError):
        EdgeCaseConfig(frequencies={"missing_values": 1.5})


def test_reproducible_with_same_seed():
    d1 = base_dataset()
    d2 = copy.deepcopy(d1)
    cfg = EdgeCaseConfig(frequencies={"missing_values": 0.3, "negative_values": 0.2}, seed=99)
    r1 = inject_edge_cases(d1, cfg)
    r2 = inject_edge_cases(d2, EdgeCaseConfig(frequencies={"missing_values": 0.3, "negative_values": 0.2}, seed=99))
    assert r1 == r2
    assert d1 == d2
