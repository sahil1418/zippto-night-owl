"""Shared definitions. Every module, page and PDF reads these; nothing redefines them."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql"
OUT = ROOT / "outputs"

DATA_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
DATA_SHA256 = "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"

LAUNCH = "2026-09-28"
WEEKS = 8
NIGHTS = 56
PAID_FEE = 25.0
PROMISE_DAY, PROMISE_NIGHT = 10, 15
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
ARMS = {"control": "Paid (control)", "free_delivery": "Free delivery"}

# Hour bands are half-open [start, end) in IST. No orders exist from 04:00 to 05:59.
BANDS = {
    "All hours": (0, 24),
    "Night 00-04": (0, 4),
    "Day 04-24": (4, 24),
    "Morning 04-12": (4, 12),
    "Afternoon 12-16": (12, 16),
    "Evening 16-20": (16, 20),
    "Late 20-24": (20, 24),
}
