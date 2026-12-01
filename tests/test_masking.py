from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.generators import generate_dataset
from testdatapro.masking import mask_address, mask_dataset, mask_email, mask_name, mask_phone


def base_dataset():
    config = GenerationConfig(seed=5, counts=EntityCounts(users=30, products=10, orders=20, transactions=20))
    return generate_dataset(config)


def test_mask_email_preserves_domain():
    masked = mask_email("jane.doe@example.com")
    assert masked.endswith("@example.com")
    assert masked != "jane.doe@example.com"
    assert masked[0] == "j"


def test_mask_phone_preserves_format_and_last_digits():
    original = "555-123-4567"
    masked = mask_phone(original)
    assert masked.count("-") == original.count("-")
    assert len(masked) == len(original)
    assert masked[-2:] == original[-2:]
    assert "X" in masked


def test_mask_name_keeps_first_letter():
    masked = mask_name("Jennifer")
    assert masked[0] == "J"
    assert masked != "Jennifer"
    assert len(masked) == len("Jennifer")


def test_mask_address_keeps_house_number():
    masked = mask_address("1234 Maple St")
    assert masked.startswith("1234 ")
    assert "Maple" not in masked


def test_mask_handles_none_and_non_string_gracefully():
    assert mask_email(None) is None
    assert mask_phone(None) is None
    assert mask_name(123) == 123


def test_mask_dataset_only_touches_requested_fields():
    dataset = base_dataset()
    masked, report = mask_dataset(dataset, {"users": ["email", "phone"]}, seed=1)
    for original, m in zip(dataset["users"], masked["users"]):
        assert m["email"] != original["email"]
        assert m["phone"] != original["phone"]
        assert m["first_name"] == original["first_name"]
    assert report["users"]["email"] == len(dataset["users"])
    assert report["users"]["phone"] == len(dataset["users"])


def test_mask_dataset_does_not_mutate_input():
    dataset = base_dataset()
    original_email = dataset["users"][0]["email"]
    mask_dataset(dataset, {"users": ["email"]}, seed=1)
    assert dataset["users"][0]["email"] == original_email


def test_masking_is_deterministic_for_same_seed():
    dataset = base_dataset()
    masked1, _ = mask_dataset(dataset, {"users": ["first_name", "last_name"]}, seed=42)
    masked2, _ = mask_dataset(dataset, {"users": ["first_name", "last_name"]}, seed=42)
    assert masked1 == masked2
