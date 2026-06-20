-- Collected revenue and paying customers by calendar month.
-- Useful as a sanity check against the MRR chart the analysis produces.

SELECT
    substr(payment_date, 1, 7)                            AS month,
    COUNT(DISTINCT user_id)                               AS paying_customers,
    ROUND(SUM(amount), 2)                                 AS revenue,
    ROUND(SUM(amount) * 1.0 / COUNT(DISTINCT user_id), 2) AS revenue_per_customer
FROM payments
GROUP BY month
ORDER BY month;
