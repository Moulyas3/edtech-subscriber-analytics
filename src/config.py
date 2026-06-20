"""Shared paths and business constants used across the pipeline.

Keeping these in one place means a price change or a different data folder
only has to be edited once, and every stage stays consistent with the rest.
"""

from pathlib import Path

# Folder layout. parents[1] is the project root (one level above src/).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
SQL_DIR = PROJECT_ROOT / "sql"
DB_PATH = DATA_DIR / "analytics.db"

# One seed for the whole project so every run reproduces the same figures.
RANDOM_SEED = 42

# Plan pricing for the fictional service, in GBP.
MONTHLY_PRICE = 12.99
ANNUAL_PRICE = 119.00  # works out at about 9.92 a month, the discount for paying up front

# The data is treated as a snapshot taken on this date. Subscriptions still
# open on this day are right-censored: we know they lasted at least this long
# but not how much longer, which the retention and lifetime-value code respects.
OBSERVATION_CUTOFF = "2025-06-30"

# Raw table file names, referenced by the generator and every reader.
USERS_CSV = DATA_DIR / "users.csv"
SUBSCRIPTIONS_CSV = DATA_DIR / "subscriptions.csv"
PAYMENTS_CSV = DATA_DIR / "payments.csv"
ACTIVITY_CSV = DATA_DIR / "monthly_activity.csv"


def ensure_dirs() -> None:
    """Create the output folders if they are not there yet."""
    for folder in (DATA_DIR, REPORTS_DIR, FIGURES_DIR):
        folder.mkdir(parents=True, exist_ok=True)
