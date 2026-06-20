"""Analyse the free-trial length experiment.

New signups were randomly given either a 7-day trial (control) or a 14-day trial
(treatment). The question is whether the longer trial earns its keep.

The primary metric, fixed before looking at the data, is trial-to-paid
conversion. It is tested with a two-proportion z-test. A secondary metric,
average revenue per converted subscriber, is checked with a Welch t-test to make
sure a higher conversion rate is not won by bringing in subscribers who then pay
little. Reading only the primary metric for the decision keeps the analysis from
being talked into significance by checking many outcomes at once.

run() saves a chart, writes ab_results.json, and returns the results.
"""

from __future__ import annotations

import json

import numpy as np
from scipy import stats

from src import config, data, plotting

CONTROL = "7-day"
TREATMENT = "14-day"
Z_95 = 1.959964  # two-sided 95% normal critical value


def two_proportion_test(success_c, n_c, success_t, n_t) -> dict:
    """Two-proportion z-test for treatment minus control, with a 95% CI."""
    p_c, p_t = success_c / n_c, success_t / n_t
    pooled = (success_c + success_t) / (n_c + n_t)
    se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / n_c + 1 / n_t))
    z = (p_t - p_c) / se_pooled
    p_value = 2 * stats.norm.sf(abs(z))

    # The confidence interval uses the unpooled standard error, which is the
    # usual pairing: pooled SE for the test, separate variances for the interval.
    se_diff = np.sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    diff = p_t - p_c
    return {
        "rate_control": round(float(p_c), 4),
        "rate_treatment": round(float(p_t), 4),
        "absolute_lift": round(float(diff), 4),
        "relative_lift": round(float(diff / p_c), 4),
        "ci_95": [round(float(diff - Z_95 * se_diff), 4),
                  round(float(diff + Z_95 * se_diff), 4)],
        "z_statistic": round(float(z), 3),
        "p_value": round(float(p_value), 5),
        "significant_at_95": bool(p_value < 0.05),
    }


def _conversion_ci(success, n):
    p = success / n
    half = Z_95 * np.sqrt(p * (1 - p) / n)
    return p, half


def _mean_ci(values):
    values = np.asarray(values, dtype=float)
    mean = values.mean()
    half = Z_95 * values.std(ddof=1) / np.sqrt(len(values))
    return mean, half


def _plot(conversion, revenue) -> None:
    plotting.set_style()
    fig, axes = plotting.plt.subplots(1, 2, figsize=(10, 4.4))
    groups = [CONTROL, TREATMENT]
    colours = [plotting.PALETTE["neutral"], plotting.PALETTE["primary"]]

    means = [conversion[g][0] * 100 for g in groups]
    errs = [conversion[g][1] * 100 for g in groups]
    axes[0].bar(groups, means, yerr=errs, capsize=6, color=colours)
    axes[0].set_title("Trial-to-paid conversion")
    axes[0].set_ylabel("Converted (%)")

    means = [revenue[g][0] for g in groups]
    errs = [revenue[g][1] for g in groups]
    axes[1].bar(groups, means, yerr=errs, capsize=6, color=colours)
    axes[1].set_title("Revenue per converted subscriber")
    axes[1].set_ylabel("Realised revenue (GBP)")
    for ax in axes:
        ax.set_xlabel("Trial length")
    plotting.save(fig, "ab_trial_length.png")


def run() -> dict:
    config.ensure_dirs()
    users = data.load_users()
    payments = data.load_payments()

    control = users[users["trial_group"] == CONTROL]
    treatment = users[users["trial_group"] == TREATMENT]
    n_c, n_t = len(control), len(treatment)
    s_c, s_t = int(control["converted"].sum()), int(treatment["converted"].sum())

    primary = two_proportion_test(s_c, n_c, s_t, n_t)

    # Secondary metric: revenue among converted subscribers in each group.
    revenue_by_user = payments.groupby("user_id")["amount"].sum()
    rev_c = revenue_by_user.reindex(control.loc[control["converted"], "user_id"]).fillna(0).to_numpy()
    rev_t = revenue_by_user.reindex(treatment.loc[treatment["converted"], "user_id"]).fillna(0).to_numpy()
    t_stat, t_p = stats.ttest_ind(rev_t, rev_c, equal_var=False)

    conversion_ci = {CONTROL: _conversion_ci(s_c, n_c), TREATMENT: _conversion_ci(s_t, n_t)}
    revenue_ci = {CONTROL: _mean_ci(rev_c), TREATMENT: _mean_ci(rev_t)}
    _plot(conversion_ci, revenue_ci)

    results = {
        "control_size": n_c,
        "treatment_size": n_t,
        "primary_metric": "trial_to_paid_conversion",
        "conversion": primary,
        "secondary_revenue_per_subscriber": {
            "control_mean": round(float(rev_c.mean()), 2),
            "treatment_mean": round(float(rev_t.mean()), 2),
            "welch_t": round(float(t_stat), 3),
            "p_value": round(float(t_p), 5),
            "significant_at_95": bool(t_p < 0.05),
        },
    }
    with open(config.REPORTS_DIR / "ab_results.json", "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2)
    return results


if __name__ == "__main__":
    output = run()
    c = output["conversion"]
    print("A/B test: free-trial length (7-day control vs 14-day treatment)")
    print(f"  conversion: {c['rate_control']:.1%} -> {c['rate_treatment']:.1%} "
          f"(+{c['absolute_lift']:.1%}, relative +{c['relative_lift']:.1%})")
    print(f"  95% CI on the lift: [{c['ci_95'][0]:.1%}, {c['ci_95'][1]:.1%}]")
    print(f"  z = {c['z_statistic']}, p = {c['p_value']}, "
          f"significant = {c['significant_at_95']}")
    sec = output["secondary_revenue_per_subscriber"]
    print(f"  revenue per subscriber: GBP {sec['control_mean']} vs GBP {sec['treatment_mean']} "
          f"(p = {sec['p_value']})")
