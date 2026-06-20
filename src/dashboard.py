"""Assemble a single-file HTML dashboard from the metrics and figures.

It reads the three metrics files written by the analysis, churn and A/B steps,
lays out the headline numbers as cards, and embeds the charts. The output is a
self-contained reports/dashboard.html that opens in any browser with no server.

Run with:  python -m src.dashboard
"""

from __future__ import annotations

import json

from src import config


def _load(name: str) -> dict:
    with open(config.REPORTS_DIR / name, encoding="utf-8") as handle:
        return json.load(handle)


def _money(value: float) -> str:
    return f"£{value:,.0f}"


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _card(label: str, value: str, note: str = "") -> str:
    note_html = f'<div class="note">{note}</div>' if note else ""
    return f'<div class="card"><div class="value">{value}</div>' \
           f'<div class="label">{label}</div>{note_html}</div>'


def _figure(src: str, caption: str) -> str:
    return f'<figure><img src="figures/{src}" alt="{caption}"><figcaption>{caption}</figcaption></figure>'


def build() -> None:
    config.ensure_dirs()
    metrics = _load("metrics.json")
    churn = _load("churn_metrics.json")
    ab = _load("ab_results.json")
    conv = ab["conversion"]

    cards = "".join([
        _card("Trial-to-paid conversion", _pct(metrics["conversion_rate"])),
        _card("Active subscribers", f"{metrics['active_subscribers']:,}",
              f"of {metrics['paying_subscribers']:,} ever paid"),
        _card("Monthly churn", _pct(metrics["monthly_churn_rate"]), "monthly-plan subscribers"),
        _card("Monthly recurring revenue", _money(metrics["latest_mrr"]), "latest month"),
        _card("Revenue per subscriber", _money(metrics["avg_revenue_per_subscriber"]),
              "realised to date"),
        _card("12-month retention", _pct(metrics["retention_12m_annual"]),
              f"annual plan vs {_pct(metrics['retention_12m_monthly'])} monthly"),
        _card("Churn model AUC", f"{churn['logistic_roc_auc']:.3f}",
              "logistic, held-out subscribers"),
        _card("14-day trial lift", f"+{_pct(conv['absolute_lift'])}",
              f"p = {conv['p_value']}, significant" if conv["significant_at_95"]
              else f"p = {conv['p_value']}"),
    ])

    figures = "".join([
        _figure("retention_by_plan.png",
                "Retention by plan. Annual subscribers stay far longer than monthly ones."),
        _figure("cohort_retention_heatmap.png",
                "Cohort retention. Each row is a signup month, each column a month since signup."),
        _figure("engagement_segments.png",
                "Engagement tiers. The least engaged quarter churns many times more than the most engaged."),
        _figure("mrr_trend.png",
                "Monthly recurring revenue over time."),
        _figure("revenue_by_channel.png",
                "Average revenue per subscriber by acquisition channel."),
        _figure("churn_roc.png",
                "Churn model ROC on subscribers held out of training."),
        _figure("churn_drivers.png",
                "Churn drivers. Green factors lower churn, red factors raise it."),
        _figure("ab_trial_length.png",
                "Free-trial length experiment: conversion and revenue per converted subscriber."),
    ])

    html = _TEMPLATE.format(cards=cards, figures=figures,
                            total_users=f"{metrics['total_users']:,}",
                            revenue=_money(metrics["total_revenue_to_date"]))
    (config.REPORTS_DIR / "dashboard.html").write_text(html, encoding="utf-8")


_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Subscriber Retention and Revenue</title>
<style>
  :root {{
    --ink: #1f2733; --muted: #5d6573; --line: #e4e8ee;
    --bg: #f6f8fb; --card: #ffffff; --accent: #2f5d8a;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink);
    font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; }}
  header {{ background: var(--card); border-bottom: 1px solid var(--line); padding: 28px 32px; }}
  header h1 {{ margin: 0 0 4px; font-size: 22px; }}
  header p {{ margin: 0; color: var(--muted); font-size: 14px; }}
  main {{ max-width: 1060px; margin: 0 auto; padding: 28px 32px 64px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 36px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; }}
  .card .value {{ font-size: 25px; font-weight: 650; color: var(--accent); }}
  .card .label {{ font-size: 13px; color: var(--ink); margin-top: 2px; }}
  .card .note {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
  h2 {{ font-size: 16px; margin: 30px 0 14px; }}
  .figs {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }}
  figure {{ margin: 0; background: var(--card); border: 1px solid var(--line);
    border-radius: 10px; padding: 14px; }}
  figure img {{ width: 100%; height: auto; border-radius: 4px; }}
  figcaption {{ font-size: 12px; color: var(--muted); margin-top: 8px; line-height: 1.45; }}
  footer {{ color: var(--muted); font-size: 12px; margin-top: 36px; }}
  @media (max-width: 820px) {{ .grid, .figs {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header>
  <h1>Subscriber Retention and Revenue</h1>
  <p>A subscription learning service, {total_users} users and {revenue} collected to date.
     Built on a synthetic dataset by Moulya Shreedhara.</p>
</header>
<main>
  <div class="grid">{cards}</div>
  <h2>Charts</h2>
  <div class="figs">{figures}</div>
  <footer>Figures and metrics are regenerated by the pipeline in this repository.
    The data is simulated, so the numbers illustrate the method rather than a real service.</footer>
</main>
</body>
</html>
"""


if __name__ == "__main__":
    build()
    print("Dashboard written to", config.REPORTS_DIR / "dashboard.html")
