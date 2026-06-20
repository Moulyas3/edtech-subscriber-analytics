"""Retention, engagement and revenue analysis.

This module turns the raw tables into the headline numbers and the charts that
go in the report:

  * Kaplan-Meier retention curves, split by plan, which respect the fact that
    subscriptions still open on the snapshot date are censored, not churned
  * a cohort retention triangle (signup month by months since signup)
  * an engagement-based segmentation of subscribers and how it relates to churn
  * monthly recurring revenue (MRR) over time
  * average revenue per subscriber by acquisition channel

run() saves every figure to reports/figures/, writes a metrics.json the
dashboard reads, and returns the metrics dictionary.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src import config, data, plotting


# ---------------------------------------------------------------------------
# Retention
# ---------------------------------------------------------------------------

def km_survival(durations: np.ndarray, events: np.ndarray):
    """Kaplan-Meier survival estimate.

    durations: months each subscriber was observed as paying.
    events:    1 if the subscriber churned, 0 if still active at the snapshot
               (censored). Treating active subscribers as censored rather than
               as "not churned yet" is what stops short-tenure recent joiners
               from dragging the curve down.
    Returns (times, survival_probabilities) including the t=0 point at S=1.
    """
    durations = np.asarray(durations)
    events = np.asarray(events)
    unique_times = np.sort(np.unique(durations))

    at_risk = len(durations)
    survival = 1.0
    times_out, surv_out = [0], [1.0]
    for t in unique_times:
        churned = int(np.sum((durations == t) & (events == 1)))
        censored = int(np.sum((durations == t) & (events == 0)))
        if at_risk > 0:
            survival *= 1.0 - churned / at_risk
        times_out.append(int(t))
        surv_out.append(survival)
        at_risk -= churned + censored
    return np.array(times_out), np.array(surv_out)


def retention_by_plan(subs: pd.DataFrame) -> dict:
    """KM curves for monthly and annual plans, plus 6 and 12 month survival."""
    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(7.5, 4.8))

    summary = {}
    for plan, colour in (("Monthly", plotting.PALETTE["primary"]),
                         ("Annual", plotting.PALETTE["accent"])):
        g = subs[subs["plan"] == plan]
        events = (g["status"] == "cancelled").astype(int).to_numpy()
        times, surv = km_survival(g["tenure_months_observed"].to_numpy(), events)
        ax.step(times, surv * 100, where="post", label=plan, color=colour, linewidth=2)
        summary[plan] = {
            "survival_6m": round(float(np.interp(6, times, surv)), 3),
            "survival_12m": round(float(np.interp(12, times, surv)), 3),
        }

    ax.set_xlabel("Months since subscription started")
    ax.set_ylabel("Still subscribed (%)")
    ax.set_title("Subscriber retention by plan")
    ax.set_ylim(0, 100)
    ax.set_xlim(0, 24)
    ax.legend(title="Plan")
    plotting.save(fig, "retention_by_plan.png")
    return summary


def cohort_retention_matrix(users: pd.DataFrame, subs: pd.DataFrame,
                            max_tenure: int = 14) -> pd.DataFrame:
    """Share of each signup cohort still subscribed at each tenure month.

    A cell is left blank when that tenure has not happened yet for the cohort
    given the snapshot date, which is why recent cohorts have shorter rows.
    """
    df = subs.merge(users[["user_id", "signup_date"]], on="user_id")
    df["cohort"] = df["signup_date"].dt.to_period("M")
    cutoff = pd.Timestamp(config.OBSERVATION_CUTOFF)

    cohorts = sorted(df["cohort"].unique())
    matrix = pd.DataFrame(index=[str(c) for c in cohorts],
                          columns=range(max_tenure + 1), dtype=float)
    for cohort in cohorts:
        group = df[df["cohort"] == cohort]
        size = len(group)
        start = cohort.to_timestamp()
        for t in range(max_tenure + 1):
            if start + pd.DateOffset(months=t) > cutoff:
                continue  # not observable yet
            # "Still subscribed at tenure t" means the subscriber was active for
            # more than t months. Everyone is active at t=0, so that column is 1.
            retained = int((group["tenure_months_observed"] > t).sum())
            matrix.loc[str(cohort), t] = retained / size
    return matrix


def plot_cohort_heatmap(matrix: pd.DataFrame) -> None:
    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(8.5, 6.5))
    values = matrix.to_numpy(dtype=float)

    im = ax.imshow(values * 100, aspect="auto", cmap="YlGnBu", vmin=0, vmax=100)
    ax.set_xticks(range(matrix.shape[1]))
    ax.set_xticklabels(matrix.columns)
    ax.set_yticks(range(matrix.shape[0]))
    ax.set_yticklabels(matrix.index)
    ax.set_xlabel("Months since signup")
    ax.set_ylabel("Signup cohort")
    ax.set_title("Cohort retention (% of subscribers still active)")
    ax.grid(False)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Retained (%)")
    plotting.save(fig, "cohort_retention_heatmap.png")


# ---------------------------------------------------------------------------
# Engagement segmentation
# ---------------------------------------------------------------------------

def engagement_segments(activity: pd.DataFrame, subs: pd.DataFrame):
    """Group subscribers into four engagement tiers from their average usage.

    Each subscriber's monthly usage is averaged, the two strongest signals
    (active days and minutes watched) are standardised and added into one score,
    and subscribers are split into quartiles. Quartiles are used rather than a
    clustering method so the tiers stay easy to explain to a stakeholder.
    """
    usage = (activity.groupby("user_id")
             .agg(avg_days_active=("days_active", "mean"),
                  avg_minutes=("minutes_watched", "mean"),
                  avg_lessons=("lessons_completed", "mean"))
             .reset_index())
    usage = usage.merge(
        subs[["user_id", "status", "is_active", "tenure_months_observed", "plan"]],
        on="user_id")

    for col in ("avg_days_active", "avg_minutes"):
        usage[col + "_z"] = (usage[col] - usage[col].mean()) / usage[col].std()
    usage["engagement_score"] = usage["avg_days_active_z"] + usage["avg_minutes_z"]
    usage["segment"] = pd.qcut(usage["engagement_score"], 4,
                               labels=["Dormant", "Casual", "Regular", "Power"])

    summary = (usage.groupby("segment", observed=False)
               .agg(subscribers=("user_id", "count"),
                    churn_rate=("status", lambda s: float((s == "cancelled").mean())),
                    avg_tenure=("tenure_months_observed", "mean"),
                    avg_minutes=("avg_minutes", "mean"))
               .reset_index())
    return usage, summary


def plot_segments(summary: pd.DataFrame) -> None:
    plotting.set_style()
    fig, axes = plotting.plt.subplots(1, 2, figsize=(10, 4.4))
    order = ["Dormant", "Casual", "Regular", "Power"]
    summary = summary.set_index("segment").loc[order].reset_index()

    axes[0].bar(summary["segment"], summary["churn_rate"] * 100,
                color=plotting.PALETTE["negative"])
    axes[0].set_title("Churn rate by engagement tier")
    axes[0].set_ylabel("Subscribers cancelled (%)")

    axes[1].bar(summary["segment"], summary["avg_tenure"],
                color=plotting.PALETTE["positive"])
    axes[1].set_title("Average tenure by engagement tier")
    axes[1].set_ylabel("Months subscribed")
    for ax in axes:
        ax.set_xlabel("Engagement tier")
    plotting.save(fig, "engagement_segments.png")


# ---------------------------------------------------------------------------
# Revenue
# ---------------------------------------------------------------------------

def mrr_by_month(activity: pd.DataFrame, subs: pd.DataFrame) -> pd.DataFrame:
    """Monthly recurring revenue: one active subscriber-month at their monthly price."""
    merged = activity.merge(subs[["user_id", "monthly_price"]], on="user_id")
    mrr = (merged.groupby("activity_month")
           .agg(mrr=("monthly_price", "sum"), active_subscribers=("user_id", "nunique"))
           .reset_index())
    mrr["arpu"] = mrr["mrr"] / mrr["active_subscribers"]
    return mrr


def plot_mrr(mrr: pd.DataFrame) -> None:
    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(8, 4.4))
    ax.plot(mrr["activity_month"], mrr["mrr"], color=plotting.PALETTE["primary"], linewidth=2)
    ax.fill_between(mrr["activity_month"], mrr["mrr"], color=plotting.PALETTE["primary"], alpha=0.12)
    ax.set_title("Monthly recurring revenue")
    ax.set_xlabel("Month")
    ax.set_ylabel("MRR (GBP)")
    ax.yaxis.set_major_formatter(plotting.plt.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    plotting.save(fig, "mrr_trend.png")


def revenue_per_subscriber(payments: pd.DataFrame, users: pd.DataFrame):
    """Average realised revenue per subscriber, by channel and by plan."""
    revenue = payments.groupby("user_id")["amount"].sum().reset_index(name="revenue")
    revenue = revenue.merge(users[["user_id", "acquisition_channel", "plan"]], on="user_id")
    by_channel = revenue.groupby("acquisition_channel")["revenue"].mean().sort_values()
    by_plan = revenue.groupby("plan")["revenue"].mean()
    return revenue, by_channel, by_plan


def plot_revenue_by_channel(by_channel: pd.Series) -> None:
    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(8, 4.4))
    ax.barh(by_channel.index, by_channel.to_numpy(), color=plotting.PALETTE["primary"])
    ax.set_title("Average revenue per subscriber by acquisition channel")
    ax.set_xlabel("Realised revenue to date (GBP)")
    for y, value in enumerate(by_channel.to_numpy()):
        ax.text(value + 2, y, f"GBP {value:,.0f}", va="center", fontsize=9)
    plotting.save(fig, "revenue_by_channel.png")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def run() -> dict:
    """Run every analysis, save figures and metrics.json, return the metrics."""
    config.ensure_dirs()
    tables = data.load_all()
    users, subs = tables["users"], tables["subscriptions"]
    payments, activity = tables["payments"], tables["activity"]

    plan_survival = retention_by_plan(subs)
    cohort = cohort_retention_matrix(users, subs)
    plot_cohort_heatmap(cohort)

    _, seg_summary = engagement_segments(activity, subs)
    plot_segments(seg_summary)

    mrr = mrr_by_month(activity, subs)
    plot_mrr(mrr)

    revenue, rev_by_channel, rev_by_plan = revenue_per_subscriber(payments, users)
    plot_revenue_by_channel(rev_by_channel)

    # Monthly-plan churn drives the simple lifetime-value figure below.
    monthly_activity = activity.merge(users[["user_id", "plan"]], on="user_id")
    monthly_churn = float(
        monthly_activity.loc[monthly_activity["plan"] == "Monthly", "churned_this_month"].mean())
    monthly_arpu = float(rev_by_plan.get("Monthly", np.nan))
    # Expected lifetime months for a memoryless monthly churn rate is 1/churn,
    # so a quick lifetime-value estimate is monthly price divided by churn.
    ltv_monthly = round(config.MONTHLY_PRICE / monthly_churn, 2) if monthly_churn else None

    metrics = {
        "total_users": int(len(users)),
        "conversion_rate": round(float(users["converted"].mean()), 3),
        "paying_subscribers": int(len(subs)),
        "active_subscribers": int(subs["is_active"].sum()),
        "active_share": round(float(subs["is_active"].mean()), 3),
        "monthly_churn_rate": round(monthly_churn, 3),
        "retention_6m_monthly": plan_survival["Monthly"]["survival_6m"],
        "retention_12m_monthly": plan_survival["Monthly"]["survival_12m"],
        "retention_12m_annual": plan_survival["Annual"]["survival_12m"],
        "avg_revenue_per_subscriber": round(float(revenue["revenue"].mean()), 2),
        "avg_revenue_monthly_plan": round(monthly_arpu, 2),
        "avg_revenue_annual_plan": round(float(rev_by_plan.get("Annual", np.nan)), 2),
        "ltv_monthly_estimate": ltv_monthly,
        "latest_mrr": round(float(mrr["mrr"].iloc[-1]), 2),
        "total_revenue_to_date": round(float(payments["amount"].sum()), 2),
        "best_channel_by_revenue": rev_by_channel.idxmax(),
        "worst_channel_by_revenue": rev_by_channel.idxmin(),
    }

    with open(config.REPORTS_DIR / "metrics.json", "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    return metrics


if __name__ == "__main__":
    results = run()
    print("Analysis complete. Figures saved to", config.FIGURES_DIR)
    for key, value in results.items():
        print(f"  {key:28s}: {value}")
