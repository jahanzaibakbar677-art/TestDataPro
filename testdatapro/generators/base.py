"""Shared helpers for synthetic data generation.

Uses only the standard library. A dedicated ``random.Random`` instance is
threaded through every generator call so that a given seed always produces
the exact same dataset (reproducibility is a hard requirement).
"""

from __future__ import annotations

import random
import string
from datetime import date, datetime, timedelta

FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael",
    "Linda", "David", "Elizabeth", "William", "Barbara", "Richard", "Susan",
    "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", "Daniel",
    "Nancy", "Matthew", "Lisa", "Anthony", "Betty", "Mark", "Margaret",
    "Donald", "Sandra", "Amina", "Wei", "Fatima", "Carlos", "Yuki", "Ivan",
    "Priya", "Omar", "Elena", "Kwame",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark",
    "Ramirez", "Lewis", "Robinson", "Chen", "Khan", "Nguyen", "Kim",
    "Okafor", "Ivanov", "Silva", "Mueller", "Haddad", "Dubois",
]
EMAIL_DOMAINS = [
    "example.com", "mailbox.test", "sample-mail.org", "inbox.example",
    "demo-mail.net",
]
STREET_NAMES = [
    "Maple", "Oak", "Cedar", "Pine", "Elm", "Washington", "Lake", "Hill",
    "Sunset", "River", "Park", "Main", "Highland", "Birch", "Church",
]
STREET_TYPES = ["St", "Ave", "Blvd", "Rd", "Ln", "Dr", "Ct"]
CITIES = [
    ("Springfield", "IL"), ("Franklin", "TN"), ("Georgetown", "TX"),
    ("Clinton", "IA"), ("Salem", "OR"), ("Madison", "WI"), ("Fairview", "NC"),
    ("Riverside", "CA"), ("Greenville", "SC"), ("Arlington", "VA"),
    ("Bristol", "CT"), ("Auburn", "WA"), ("Oakland", "CA"), ("Dover", "DE"),
]
COUNTRIES = ["US", "CA", "GB", "AU", "DE", "FR"]
PRODUCT_ADJECTIVES = [
    "Premium", "Compact", "Wireless", "Portable", "Eco-Friendly",
    "Heavy-Duty", "Smart", "Classic", "Ultra", "Essential",
]
PRODUCT_NOUNS_BY_CATEGORY = {
    "electronics": ["Headphones", "Speaker", "Charger", "Monitor", "Webcam"],
    "home": ["Blender", "Lamp", "Pillow", "Rug", "Organizer"],
    "clothing": ["Jacket", "T-Shirt", "Sneakers", "Hat", "Scarf"],
    "books": ["Novel", "Cookbook", "Journal", "Guidebook", "Textbook"],
    "toys": ["Puzzle", "Action Figure", "Board Game", "Building Blocks", "Doll"],
    "sports": ["Yoga Mat", "Dumbbell Set", "Water Bottle", "Tennis Racket", "Bike Helmet"],
}


def weighted_choice(rng: random.Random, dist: dict):
    """Pick a key from ``dist`` (value -> probability weight)."""
    keys = list(dist.keys())
    weights = list(dist.values())
    return rng.choices(keys, weights=weights, k=1)[0]


def random_name(rng: random.Random) -> tuple[str, str]:
    return rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)


def random_email(rng: random.Random, first: str, last: str, unique_suffix: int) -> str:
    domain = rng.choice(EMAIL_DOMAINS)
    local = f"{first.lower()}.{last.lower()}{unique_suffix}"
    return f"{local}@{domain}"


def random_phone(rng: random.Random) -> str:
    return "{}-{:03d}-{:04d}".format(rng.randint(200, 989), rng.randint(0, 999), rng.randint(0, 9999))


def random_address(rng: random.Random) -> dict:
    city, state = rng.choice(CITIES)
    return {
        "street": f"{rng.randint(100, 9999)} {rng.choice(STREET_NAMES)} {rng.choice(STREET_TYPES)}",
        "city": city,
        "state": state,
        "zip_code": f"{rng.randint(10000, 99999)}",
        "country": rng.choice(COUNTRIES),
    }


def random_date(rng: random.Random, start: date, end: date) -> date:
    delta_days = (end - start).days
    if delta_days <= 0:
        return start
    return start + timedelta(days=rng.randint(0, delta_days))


def random_datetime(rng: random.Random, start: date, end: date) -> datetime:
    d = random_date(rng, start, end)
    return datetime(d.year, d.month, d.day, rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59))


def random_product_name(rng: random.Random, category: str) -> str:
    nouns = PRODUCT_NOUNS_BY_CATEGORY.get(category, ["Item"])
    return f"{rng.choice(PRODUCT_ADJECTIVES)} {rng.choice(nouns)}"


def make_id(prefix: str, index: int, width: int = 6) -> str:
    return f"{prefix}-{index:0{width}d}"


def random_token(rng: random.Random, length: int = 8) -> str:
    return "".join(rng.choices(string.ascii_uppercase + string.digits, k=length))
