"""Data-quality checks on the generated tables.

These guard the assumptions the rest of the project relies on: that ids are
unique, that only converted users have subscriptions and payments, that dates
line up, and that a subscriber churns at most once and only on their last
observed month. Generate the data first, then run either of:

    python -m pytest tests
    python tests/test_data_quality.py

The second form runs the same checks without pytest and prints a short report.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running the file directly (python tests/test_data_quality.py).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import data  # noqa: E402

_TABLES = data.load_all()
USERS = _TABLES["users"]
SUBS = _TABLES["subscriptions"]
PAYMENTS = _TABLES["payments"]
ACTIVITY = _TABLES["activity"]


def test_user_ids_unique_and_present():
    assert USERS["user_id"].is_unique
    assert USERS["user_id"].notna().all()


def test_conversion_rate_is_plausible():
    rate = USERS["converted"].mean()
    assert 0.40 <= rate <= 0.80, f"conversion rate {rate:.2f} outside the expected range"


def test_only_converted_users_have_subscriptions():
    converted_ids = set(USERS.loc[USERS["converted"], "user_id"])
    assert set(SUBS["user_id"]).issubset(converted_ids)
    # Exactly one subscription per converted user.
    assert len(SUBS) == len(converted_ids)


def test_subscription_starts_after_signup():
    merged = SUBS.merge(USERS[["user_id", "signup_date"]], on="user_id")
    assert (merged["start_date"] >= merged["signup_date"]).all()


def test_active_and_cancelled_end_dates_are_consistent():
    active = SUBS[SUBS["is_active"]]
    cancelled = SUBS[~SUBS["is_active"]]
    assert active["end_date"].isna().all(), "active subscriptions must have no end date"
    assert cancelled["end_date"].notna().all(), "cancelled subscriptions must have an end date"
    assert (cancelled["status"] == "cancelled").all()


def test_payments_are_positive_and_belong_to_subscribers():
    assert (PAYMENTS["amount"] > 0).all()
    assert set(PAYMENTS["user_id"]).issubset(set(SUBS["user_id"]))


def test_activity_values_are_in_range():
    assert (ACTIVITY["tenure_month"] >= 0).all()
    assert (ACTIVITY["days_active"].between(0, 30)).all()
    for column in ["lessons_completed", "minutes_watched", "quizzes_taken"]:
        assert (ACTIVITY[column] >= 0).all(), f"{column} has negative values"


def test_churn_happens_at_most_once_on_the_last_month():
    grouped = ACTIVITY.groupby("user_id")
    # At most one cancellation flag per subscriber.
    assert (grouped["churned_this_month"].sum() <= 1).all()
    # Any cancellation is on the subscriber's last observed month.
    churn_rows = ACTIVITY[ACTIVITY["churned_this_month"]]
    last_month = grouped["tenure_month"].max()
    aligned = churn_rows.set_index("user_id")["tenure_month"]
    assert (aligned == last_month.reindex(aligned.index)).all()


def test_activity_users_are_all_subscribers():
    assert set(ACTIVITY["user_id"]).issubset(set(SUBS["user_id"]))


def _run() -> int:
    """Run every check without pytest and print a short pass/fail report."""
    checks = [value for name, value in sorted(globals().items())
              if name.startswith("test_") and callable(value)]
    failures = 0
    for check in checks:
        try:
            check()
            print(f"  PASS  {check.__name__}")
        except AssertionError as error:
            failures += 1
            print(f"  FAIL  {check.__name__}: {error}")
    print(f"\n{len(checks) - failures}/{len(checks)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(_run())
