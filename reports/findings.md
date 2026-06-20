# Subscriber Retention and Revenue: Findings

Author: Moulya Shreedhara

This note summarises what the analysis found and what the service could do about
it. The figures referenced here are in `reports/figures/` and are reproduced by
the pipeline in this repository. The data is synthetic, so treat the numbers as a
demonstration of the method rather than a claim about a real company.

## Background

The subject is a subscription-based online learning service. New users get a free
trial, then either convert to a paid plan (monthly at £12.99 or annual at £119) or
leave. The analysis covers 6,000 users who signed up between January 2023 and
December 2024, observed up to a snapshot on 30 June 2025. Of those, 3,784 (63.1%)
converted to paid, and 1,805 were still subscribed at the snapshot. The service
has collected £532,424 to date.

Four questions framed the work: how well do we keep subscribers, where do good
subscribers come from, can we see churn coming, and does a longer free trial pay
off.

## 1. Annual plans hold on, monthly plans leak early

Retention splits sharply by plan (`retention_by_plan.png`). Estimated with a
Kaplan-Meier curve, which keeps subscribers who are still active as censored
rather than counting them as churned, 78.7% of annual subscribers are still paying
after 12 months, against 41.6% of monthly subscribers. Monthly churn averages 7.4%
a month and is highest in the first two months after the trial, which is where the
cohort heatmap (`cohort_retention_heatmap.png`) loses most of its colour.

The reading is that the monthly plan loses people before they form a habit, while
the annual plan both commits the subscriber for a year and attracts people who
were more sure to begin with.

## 2. Acquisition channels differ a lot in quality

Where a subscriber comes from is one of the strongest signals in the data. Monthly
churn by channel runs from 4.0% for Referral up to 14.1% for Paid Social, and
average revenue per subscriber moves the opposite way:

| Channel        | Monthly churn | Revenue per subscriber |
|----------------|--------------:|-----------------------:|
| Referral       | 4.0%          | £166                   |
| Organic Search | 5.9%          | £151                   |
| Email          | 7.6%          | £143                   |
| Partnership    | 9.3%          | £132                   |
| Paid Social    | 14.1%         | £110                   |

Paid Social brings in the cheapest-to-reach users and the ones who leave fastest,
so it earns the least per subscriber. Referral and Organic Search are the reverse.
This gap should feed directly into how much the service is willing to pay to
acquire through each channel.

## 3. Engagement predicts who stays

Splitting subscribers into four tiers by their average monthly usage shows a clean
gradient (`engagement_segments.png`). The least engaged quarter ("Dormant") has
cancelled 64.6% of the time; the most engaged quarter ("Power") only 35.7%. Power
subscribers watch roughly 268 minutes a month against 126 for Dormant ones.

Engagement is something the service can act on through onboarding and content, so
it is a more useful lever than fixed traits like country or device, which barely
move retention here.

## 4. A model can flag at-risk subscribers a month ahead

Framing churn one subscriber-month at a time, a model was trained to predict
whether a monthly-plan subscriber cancels at the end of the month, using that
month's activity, the change since the previous month, tenure and acquisition
channel. The train and test sets were split by subscriber so no one appears in
both.

A logistic regression reaches a ROC AUC of 0.715 on held-out subscribers, with
gradient boosting slightly behind at 0.702 (`churn_roc.png`). The simpler model is
kept as the main one because it is as accurate here and its coefficients are
readable. The strongest signals (`churn_drivers.png`) are low active days, few
lessons and minutes, a drop in usage since last month, and being in the first
month. Coming from Referral or Organic Search lowers risk; Paid Social raises it.

A model at this accuracy is enough to rank subscribers by risk and concentrate
retention effort on the riskiest, rather than mailing everyone.

## 5. The 14-day trial converts better, with no revenue penalty

New signups were randomly given a 7-day trial (3,007 users) or a 14-day trial
(2,993 users). Conversion rose from 61.3% on the 7-day trial to 64.9% on the
14-day trial, a lift of 3.6 percentage points (`ab_trial_length.png`). A
two-proportion z-test puts this at z = 2.91, p = 0.004, with a 95% confidence
interval on the lift of 1.2 to 6.1 percentage points, so it is unlikely to be
noise.

The obvious worry is that a longer trial pulls in weaker subscribers who then pay
less. The secondary check finds no sign of that: revenue per converted subscriber
is £142 on the 14-day trial against £139 on the 7-day, a difference that is not
significant (p = 0.23). On this evidence the 14-day trial is worth rolling out.

## Recommendations

1. Rebalance acquisition spend away from Paid Social toward Referral and Organic
   Search, which retain better and earn more per subscriber. Treat the per-channel
   churn and revenue figures as the ceiling on acceptable acquisition cost.
2. Make the 14-day trial the default, given the conversion lift and no revenue
   penalty.
3. Put effort into the first month, where monthly churn is highest. Onboarding
   that gets new subscribers to a few active days early should pay back.
4. Use the churn model and the usage-trend signal to trigger retention outreach
   when a subscriber's activity drops, instead of contacting everyone.
5. Encourage the annual plan, including at the point of trial conversion, because
   annual subscribers retain far better and are worth more over time.

## Caveats

The data is simulated, so these findings show how the analysis behaves, not the
state of a real service. Revenue per subscriber is what has been collected so far;
because many subscribers are still active, it understates true lifetime value. The
channel differences are observational and need an experiment before being read as
cause. The churn model's accuracy is moderate, which is normal for month-to-month
behavioural churn, and it should be monitored if it were ever put into use.
