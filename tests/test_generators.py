from testdatapro.config import EntityCounts, GenerationConfig
from testdatapro.generators import generate_dataset


def make_config(**counts):
    return GenerationConfig(seed=42, counts=EntityCounts(**counts))


def test_reproducible_generation_same_seed():
    config = make_config(users=20, products=10, orders=30, transactions=30)
    d1 = generate_dataset(config)
    d2 = generate_dataset(config)
    assert d1 == d2


def test_different_seed_differs():
    c1 = GenerationConfig(seed=1, counts=EntityCounts(users=20, products=10, orders=30, transactions=30))
    c2 = GenerationConfig(seed=2, counts=EntityCounts(users=20, products=10, orders=30, transactions=30))
    d1 = generate_dataset(c1)
    d2 = generate_dataset(c2)
    assert d1 != d2


def test_record_counts_configurable():
    config = make_config(users=15, products=7, orders=25, transactions=40)
    dataset = generate_dataset(config)
    assert len(dataset["users"]) == 15
    assert len(dataset["products"]) == 7
    assert len(dataset["orders"]) == 25
    assert len(dataset["transactions"]) == 40


def test_unique_identifiers():
    config = make_config(users=50, products=20, orders=80, transactions=80)
    dataset = generate_dataset(config)
    for entity, id_field in [
        ("users", "user_id"), ("products", "product_id"),
        ("orders", "order_id"), ("transactions", "transaction_id"),
    ]:
        ids = [r[id_field] for r in dataset[entity]]
        assert len(ids) == len(set(ids)), f"duplicate ids in {entity}"


def test_entity_relationships_are_valid():
    config = make_config(users=20, products=10, orders=50, transactions=50)
    dataset = generate_dataset(config)
    user_ids = {u["user_id"] for u in dataset["users"]}
    product_ids = {p["product_id"] for p in dataset["products"]}
    order_ids = {o["order_id"] for o in dataset["orders"]}

    for order in dataset["orders"]:
        assert order["user_id"] in user_ids
        assert order["product_id"] in product_ids
        assert order["total_amount"] == round(order["unit_price"] * order["quantity"], 2)

    for txn in dataset["transactions"]:
        assert txn["order_id"] in order_ids


def test_configurable_distributions_are_normalized():
    config = GenerationConfig(
        seed=1,
        counts=EntityCounts(users=200, products=5, orders=5, transactions=5),
        user_status_dist={"active": 3, "inactive": 1},  # not pre-normalized
    )
    dataset = generate_dataset(config)
    statuses = [u["status"] for u in dataset["users"]]
    active_ratio = statuses.count("active") / len(statuses)
    # 3:1 weighting -> ~75% active; allow generous tolerance for randomness
    assert 0.6 < active_ratio < 0.9
    assert set(statuses) <= {"active", "inactive"}
