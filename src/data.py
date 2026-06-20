"""Typed loaders for the four CSV tables.

Every analysis module reads its data through here so date parsing and column
names are defined once. Booleans survive the CSV round trip on their own, so the
only thing that needs care is parsing the date columns.
"""

from __future__ import annotations

import pandas as pd

from src import config


def load_users() -> pd.DataFrame:
    return pd.read_csv(config.USERS_CSV, parse_dates=["signup_date"])


def load_subscriptions() -> pd.DataFrame:
    return pd.read_csv(config.SUBSCRIPTIONS_CSV, parse_dates=["start_date", "end_date"])


def load_payments() -> pd.DataFrame:
    return pd.read_csv(config.PAYMENTS_CSV, parse_dates=["payment_date"])


def load_activity() -> pd.DataFrame:
    return pd.read_csv(config.ACTIVITY_CSV, parse_dates=["activity_month"])


def load_all() -> dict:
    """Return all four tables in one dict, keyed by table name."""
    return {
        "users": load_users(),
        "subscriptions": load_subscriptions(),
        "payments": load_payments(),
        "activity": load_activity(),
    }
