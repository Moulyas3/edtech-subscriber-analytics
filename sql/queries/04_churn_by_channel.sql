-- Monthly churn rate by acquisition channel, for monthly-plan subscribers.
-- Each row of monthly_activity is one subscriber-month, so the average of the
-- churn flag is the monthly churn rate. This is where Paid Social stands out.

SELECT
    u.acquisition_channel,
    COUNT(*)                                    AS subscriber_months,
    SUM(a.churned_this_month)                   AS cancellations,
    ROUND(100.0 * AVG(a.churned_this_month), 2) AS monthly_churn_pct
FROM monthly_activity a
JOIN users u ON u.user_id = a.user_id
WHERE u.plan = 'Monthly'
GROUP BY u.acquisition_channel
ORDER BY monthly_churn_pct DESC;
