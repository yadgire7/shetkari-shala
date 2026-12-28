"""Builds real district price pages for readPrices.test.mjs, into the folder given.

Uses the price site's own builder and settings, so a change of markup there
reaches the test. The prices are made up.
"""
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "mandi-prices"
sys.path.insert(0, str(ROOT))

from mandi import marathi, pages  # noqa: E402
from mandi.config import load_config  # noqa: E402
from mandi.rows import Price  # noqa: E402

NOW = dt.datetime(2026, 11, 25, 13, 0, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30)))
TODAY = NOW.date()
YESTERDAY = TODAY - dt.timedelta(days=1)


def price(district, market, commodity, variety, modal, day=TODAY, grade="FAQ"):
    return Price(district, market, commodity, variety, grade, day, modal - 500, modal, modal + 500)


PRICES = [
    # Today, in two markets. Lasalgaon has the crops we would rather show, two
    # kinds of onion (the first by name is yesterday's) and a crop from yesterday.
    price("Nashik", "APMC Lasalgaon", "Tomato", "Local", 1050),
    price("Nashik", "APMC Lasalgaon", "Onion", "Red", 4000, YESTERDAY, "Local"),
    price("Nashik", "APMC Lasalgaon", "Onion", "Unhali", 4250),
    price("Nashik", "APMC Lasalgaon", "Soyabean", "Yellow", 7900, YESTERDAY),
    price("Nashik", "APMC Lasalgaon", "Drumstick", "Other", 6000),
    price("Nashik", "APMC Yeola", "Tomato", "Local", 900),
    # Only yesterday's prices.
    price("Pune", "Pune(Moshi)", "Tomato", "Local", 1150, YESTERDAY),
    # Akola has none.
]

cfg = load_config(ROOT / "config.yaml")
pages.build_site(Path(sys.argv[1]), cfg, marathi.Names(cfg),
                 {p.series: (p, None) for p in PRICES}, set(), set(), NOW)
