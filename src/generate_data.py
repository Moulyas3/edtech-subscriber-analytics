"""Build a synthetic but realistic dataset for the learning service.

None of this is real customer data. A hand-built simulator is used on purpose:
because the rules are known, the analysis can be judged against the truth. The
simulator deliberately makes annual plans churn less than monthly ones, makes a
subscriber's engagement drift down in the months before they cancel, and gives
each acquisition channel a different quality of user. The later notebooks and
scripts then try to recover those patterns from the data alone.

The simulation runs one user at a time:

  1. draw fixed attributes (channel, plan, trial length, country, device)
  2. decide whether the free trial converts to a paid subscription
  3. for converted users, step month by month, generating engagement and
     drawing a monthly churn decision from a hazard that depends on tenure,
     engagement, plan and channel

It writes four tables to the data/ folder: users, subscriptions, payments and
monthly_activity. Run with:  python -m src.generate_data
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config

# ---------------------------------------------------------------------------
# Simulation settings
# ---------------------------------------------------------------------------

N_USERS = 6000
COHORT_START = "2023-01"      # first month users sign up
COHORT_END = "2024-12"        # last month users sign up
MAX_MONTHS = 42               # safety cap on how long one subscription is simulated

# Acquisition channels with a quality score that shifts the user's latent
# satisfaction, plus a small direct effect on the monthly churn log-odds. Both
# are needed: quality flows through engagement, and the direct term lets a
# channel still look better or worse after engagement is accounted for.
CHANNELS = {
    "Referral":       {"weight": 0.16, "quality": 0.60, "churn_shift": -0.30},
    "Organic Search": {"weight": 0.30, "quality": 0.25, "churn_shift": -0.10},
    "Email":          {"weight": 0.16, "quality": 0.00, "churn_shift": 0.00},
    "Partnership":    {"weight": 0.14, "quality": -0.10, "churn_shift": 0.10},
    "Paid Social":    {"weight": 0.24, "quality": -0.45, "churn_shift": 0.35},
}

COUNTRIES = {
    "United Kingdom": 0.34, "United States": 0.24, "India": 0.16,
    "Germany": 0.10, "Canada": 0.09, "Australia": 0.07,
}
AGE_BANDS = {"18-24": 0.22, "25-34": 0.34, "35-44": 0.22, "45-54": 0.14, "55+": 0.08}
DEVICES = {"Web": 0.46, "iOS": 0.31, "Android": 0.23}

# Plan mix and the price each plan pays.
P_ANNUAL = 0.30               # share of users who pick the annual plan

# Free-trial conversion. The 14-day group converts a little better; that lift is
# what the A/B-test script is meant to detect.
CONV_INTERCEPT = 0.40         # sets the overall conversion rate near 60%
CONV_TRIAL14 = 0.25           # extra log-odds of converting on the 14-day trial
CONV_QUALITY = 0.50           # better-quality users convert more often

# Monthly churn hazard (for monthly-plan subscribers). Churn responds to two
# things: how engaged the subscriber is this month, and whether their engagement
# has dropped since last month. The drop matters because a falling trend is the
# real-world warning sign a churn model is supposed to catch.
HAZ_INTERCEPT = -3.00         # baseline monthly churn around 7 to 8%
TENURE_EARLY = 0.70           # extra churn risk in the first months, fades with tenure
ENGAGE_LEVEL_WEIGHT = 4.00    # low engagement level raises churn
ENGAGE_TREND_WEIGHT = 3.50    # a fall in engagement since last month raises churn

# Engagement is modelled as a slow-moving process: this month looks a lot like
# last month, which is what makes a sustained decline visible in the data.
ENGAGE_AR = 0.55              # weight on last month's engagement (persistence)
ENGAGE_NOISE = 0.42
NOVELTY_DECAY = 0.05          # engagement drifts down slightly as the novelty fades

# Annual renewal churn (only decided at the end of each paid year).
ANN_INTERCEPT = -1.50         # roughly 80% of annual subscribers renew each year
ANN_ENGAGE_WEIGHT = 1.60

# Mild seasonality in engagement: people study more in January and September,
# less over the summer. Keyed by calendar month number.
SEASON = {1: 0.18, 2: 0.05, 3: 0.0, 4: -0.02, 5: -0.05, 6: -0.10,
          7: -0.12, 8: -0.06, 9: 0.16, 10: 0.08, 11: 0.02, 12: -0.04}


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + np.exp(-x))


def _weighted_choice(rng: np.random.Generator, mapping: dict, size: int) -> np.ndarray:
    """Draw `size` values from the keys of `mapping`, using its values as weights."""
    keys = list(mapping.keys())
    weights = np.array(list(mapping.values()), dtype=float)
    weights /= weights.sum()
    return rng.choice(keys, size=size, p=weights)


def _draw_users(rng: np.random.Generator) -> pd.DataFrame:
    """Create the fixed, time-independent attributes for every user."""
    # Spread signups across monthly cohorts, growing slightly over time so the
    # service looks like it is acquiring more users as it matures.
    cohorts = pd.period_range(COHORT_START, COHORT_END, freq="M")
    growth = np.linspace(0.6, 1.4, len(cohorts))
    growth /= growth.sum()
    cohort_idx = rng.choice(len(cohorts), size=N_USERS, p=growth)

    # A random day within the assigned cohort month.
    signup_dates = []
    for idx in cohort_idx:
        period = cohorts[idx]
        day = rng.integers(1, period.days_in_month + 1)
        signup_dates.append(pd.Timestamp(year=period.year, month=period.month, day=int(day)))

    channel = _weighted_choice(rng, {k: v["weight"] for k, v in CHANNELS.items()}, N_USERS)
    quality = np.array([CHANNELS[c]["quality"] for c in channel])

    # Latent satisfaction per user: channel quality plus personal variation. It
    # is the single hidden driver behind both engagement and churn.
    latent_quality = quality + rng.normal(0, 0.68, N_USERS)

    plan = np.where(rng.random(N_USERS) < P_ANNUAL, "Annual", "Monthly")
    trial_group = np.where(rng.random(N_USERS) < 0.50, "14-day", "7-day")

    users = pd.DataFrame({
        "user_id": np.arange(1, N_USERS + 1),
        "signup_date": signup_dates,
        "country": _weighted_choice(rng, COUNTRIES, N_USERS),
        "acquisition_channel": channel,
        "plan": plan,
        "trial_group": trial_group,
        "age_band": _weighted_choice(rng, AGE_BANDS, N_USERS),
        "device": _weighted_choice(rng, DEVICES, N_USERS),
        "_latent_quality": latent_quality,
    })

    # Trial-to-paid conversion. Randomised trial length keeps the experiment
    # clean: quality is balanced across the two groups, so any conversion gap is
    # down to trial length.
    is14 = (users["trial_group"] == "14-day").to_numpy()
    conv_logit = CONV_INTERCEPT + CONV_TRIAL14 * is14 + CONV_QUALITY * latent_quality
    conv_prob = 1.0 / (1.0 + np.exp(-conv_logit))
    users["converted"] = rng.random(N_USERS) < conv_prob
    return users


def _engagement_logit(rng, quality, prev_logit, month_idx, calendar_month) -> float:
    """One month of engagement on the log-odds scale.

    Each month is pulled towards a target set by the user's quality, the season
    and a slow novelty decline, but it starts from where last month left off, so
    engagement moves gradually rather than jumping around. The caller squashes
    the returned value to (0, 1) and feeds it back in as prev_logit next month.
    """
    target = quality + SEASON.get(calendar_month, 0.0) - NOVELTY_DECAY * month_idx
    if prev_logit is None:
        return target + rng.normal(0, ENGAGE_NOISE)
    return ENGAGE_AR * prev_logit + (1 - ENGAGE_AR) * target + rng.normal(0, ENGAGE_NOISE)


def _activity_metrics(rng, engagement: float) -> dict:
    """Turn an engagement level into the month's usage counts."""
    minutes = max(0, int(rng.normal(40 + 320 * engagement, 35)))
    lessons = int(rng.poisson(1 + 14 * engagement))
    days_active = int(rng.binomial(30, float(np.clip(0.08 + 0.70 * engagement, 0.01, 0.99))))
    quizzes = int(rng.poisson(0.4 + 6 * engagement))
    return {
        "lessons_completed": lessons,
        "minutes_watched": minutes,
        "days_active": days_active,
        "quizzes_taken": quizzes,
    }


def _simulate_subscriber(rng, user: pd.Series, cutoff: pd.Timestamp):
    """Walk one converted user month by month until they churn or we hit the cutoff.

    Returns a (subscription, payments, activity) tuple of plain dicts/lists ready
    to be collected into the output tables.
    """
    quality = user["_latent_quality"]
    channel_shift = CHANNELS[user["acquisition_channel"]]["churn_shift"]
    is_annual = user["plan"] == "Annual"
    trial_days = 14 if user["trial_group"] == "14-day" else 7
    paid_start = user["signup_date"] + pd.Timedelta(days=trial_days)

    payments, activity = [], []
    status, end_date = "active", None
    prev_logit, prev_e = None, None
    month = 0

    while month <= MAX_MONTHS:
        month_date = paid_start + pd.DateOffset(months=month)
        # Still open on the snapshot date: right-censored, we stop observing here.
        if month_date > cutoff:
            status, end_date = "active", None
            break

        cur_logit = _engagement_logit(rng, quality, prev_logit, month, month_date.month)
        engagement = float(_sigmoid(cur_logit))
        trend = 0.0 if prev_e is None else engagement - prev_e  # negative means a drop

        # Charge at the start of each paid period.
        if is_annual:
            if month % 12 == 0:
                payments.append({"user_id": user["user_id"],
                                 "payment_date": month_date.date().isoformat(),
                                 "amount": config.ANNUAL_PRICE, "plan": "Annual"})
        else:
            payments.append({"user_id": user["user_id"],
                             "payment_date": month_date.date().isoformat(),
                             "amount": config.MONTHLY_PRICE, "plan": "Monthly"})

        # Churn decision, taken at the end of the month after that month's usage.
        # It depends on the engagement level and on the drop since last month.
        # Monthly subscribers can leave any month; annual subscribers only at the
        # end of a paid year.
        if is_annual:
            renewal_month = (month % 12 == 11)
            hazard = _sigmoid(ANN_INTERCEPT
                              - ANN_ENGAGE_WEIGHT * (engagement - 0.5)
                              - ENGAGE_TREND_WEIGHT * trend
                              + channel_shift) if renewal_month else 0.0
        else:
            hazard = _sigmoid(HAZ_INTERCEPT
                              + TENURE_EARLY * np.exp(-month / 2.0)
                              - ENGAGE_LEVEL_WEIGHT * (engagement - 0.5)
                              - ENGAGE_TREND_WEIGHT * trend
                              + channel_shift)
        churned = rng.random() < hazard

        metrics = _activity_metrics(rng, engagement)
        activity.append({
            "user_id": user["user_id"],
            "activity_month": month_date.to_period("M").to_timestamp().date().isoformat(),
            "tenure_month": month,
            **metrics,
            "churned_this_month": bool(churned),
        })

        if churned:
            status = "cancelled"
            end_date = (paid_start + pd.DateOffset(months=month + 1)).date().isoformat()
            break
        prev_logit, prev_e = cur_logit, engagement
        month += 1

    subscription = {
        "user_id": user["user_id"],
        "plan": user["plan"],
        "start_date": paid_start.date().isoformat(),
        "end_date": end_date,
        "status": status,
        "monthly_price": config.MONTHLY_PRICE if user["plan"] == "Monthly"
        else round(config.ANNUAL_PRICE / 12, 2),
        "tenure_months_observed": len(activity),
        "is_active": status == "active",
    }
    return subscription, payments, activity


def generate() -> dict:
    """Run the whole simulation and write the four CSV tables. Returns a summary."""
    config.ensure_dirs()
    rng = np.random.default_rng(config.RANDOM_SEED)
    cutoff = pd.Timestamp(config.OBSERVATION_CUTOFF)

    users = _draw_users(rng)

    subscriptions, payments, activity = [], [], []
    next_sub_id = 1
    for _, user in users[users["converted"]].iterrows():
        sub, pays, acts = _simulate_subscriber(rng, user, cutoff)
        sub["subscription_id"] = next_sub_id
        next_sub_id += 1
        subscriptions.append(sub)
        payments.extend(pays)
        activity.extend(acts)

    subs_df = pd.DataFrame(subscriptions)
    # Put the id first so the table reads naturally.
    subs_df = subs_df[["subscription_id", "user_id", "plan", "start_date", "end_date",
                       "status", "monthly_price", "tenure_months_observed", "is_active"]]
    pays_df = pd.DataFrame(payments)
    pays_df.insert(0, "payment_id", np.arange(1, len(pays_df) + 1))
    act_df = pd.DataFrame(activity)

    # The latent quality is an internal simulation variable, not something an
    # analyst would ever see, so it is dropped before saving.
    users_out = users.drop(columns="_latent_quality").copy()
    users_out["signup_date"] = users_out["signup_date"].dt.date.astype(str)

    users_out.to_csv(config.USERS_CSV, index=False)
    subs_df.to_csv(config.SUBSCRIPTIONS_CSV, index=False)
    pays_df.to_csv(config.PAYMENTS_CSV, index=False)
    act_df.to_csv(config.ACTIVITY_CSV, index=False)

    return {
        "users": len(users_out),
        "converted": int(users_out["converted"].sum()),
        "conversion_rate": round(float(users_out["converted"].mean()), 3),
        "subscriptions": len(subs_df),
        "active_now": int(subs_df["is_active"].sum()),
        "payments": len(pays_df),
        "activity_rows": len(act_df),
        "revenue_total": round(float(pays_df["amount"].sum()), 2),
    }


if __name__ == "__main__":
    summary = generate()
    print("Synthetic dataset written to", config.DATA_DIR)
    for key, value in summary.items():
        print(f"  {key:18s}: {value}")
