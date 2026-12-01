import copy

from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.generators import generate_dataset
from testdatapro.validation import validate_dataset


def base_dataset():
    config = GenerationConfig(seed=11, counts=EntityCounts(users=30, products=15, orders=40, transactions=40))
    return generate_dataset(config)


def test_clean_dataset_has_no_errors():
    dataset = base_dataset()
    report = validate_dataset(dataset)
    assert report.error_count == 0
    assert report.invalid_record_count == 0


def test_missing_required_field_detected():
    dataset = base_dataset()
    dataset["users"][0] = dict(dataset["users"][0])
    del dataset["users"][0]["email"]
    report = validate_dataset(dataset)
    assert any(e.field == "email" and "missing" in e.message for e in report.errors)


def test_null_required_field_detected():
    dataset = base_dataset()
    dataset["users"][0]["first_name"] = None
    report = validate_dataset(dataset)
    assert any(e.field == "first_name" for e in report.errors)


def test_invalid_email_format_detected():
    dataset = base_dataset()
    dataset["users"][0]["email"] = "not-an-email"
    report = validate_dataset(dataset)
    assert any(e.field == "email" and "invalid email" in e.message for e in report.errors)


def test_invalid_date_format_detected():
    dataset = base_dataset()
    dataset["orders"][0]["order_date"] = "not-a-date"
    report = validate_dataset(dataset)
    assert any(e.field == "order_date" for e in report.errors)


def test_numeric_range_violation_detected():
    dataset = base_dataset()
    dataset["products"][0]["price"] = -10.0
    report = validate_dataset(dataset)
    assert any(e.field == "price" and "below minimum" in e.message for e in report.errors)


def test_referential_integrity_violation_detected():
    dataset = base_dataset()
    dataset["orders"][0]["user_id"] = "USR-999999"
    report = validate_dataset(dataset)
    assert any(e.field == "user_id" and "missing users" in e.message for e in report.errors)


def test_duplicate_identifier_detected():
    dataset = base_dataset()
    dup = copy.deepcopy(dataset["users"][0])
    dup["user_id"] = dataset["users"][1]["user_id"]
    dataset["users"].append(dup)
    report = validate_dataset(dataset)
    assert any(e.message == "duplicate identifier" for e in report.errors)


def test_duplicate_record_content_detected():
    dataset = base_dataset()
    dataset["users"].append(copy.deepcopy(dataset["users"][0]))
    # duplicate ids too, since append reused id -> check row content message present
    report = validate_dataset(dataset)
    assert any(e.message == "duplicate record content" for e in report.errors)


def test_unexpected_type_detected():
    dataset = base_dataset()
    dataset["products"][0]["price"] = "not-a-number"
    report = validate_dataset(dataset)
    assert any(e.field == "price" and "expected type" in e.message for e in report.errors)


def test_error_has_record_identifier_and_field_name():
    dataset = base_dataset()
    dataset["users"][0]["email"] = "bad-email"
    report = validate_dataset(dataset)
    errors = [e for e in report.errors if e.field == "email"]
    assert errors
    assert errors[0].record_id == dataset["users"][0]["user_id"]
    assert errors[0].entity == "users"


def test_invalid_record_count_counts_unique_records_not_errors():
    dataset = base_dataset()
    # two separate problems on the SAME record should count as one invalid record
    dataset["users"][0]["email"] = "bad-email"
    dataset["users"][0]["first_name"] = None
    report = validate_dataset(dataset)
    assert report.invalid_record_count == 1
    assert report.error_count >= 2
