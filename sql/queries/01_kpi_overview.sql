-- Headline KPIs for the service, returned as a single summary row.
-- Run with:  sqlite3 data/analytics.db < sql/queries/01_kpi_overview.sql

SELECT
    (SELECT COUNT(*) FROM users)                             AS total_users,
    (SELECT COUNT(*) FROM users WHERE converted = 1)         AS paying_subscribers,
    ROUND(100.0 * AVG(converted), 1)                         AS conversion_rate_pct,
    (SELECT COUNT(*) FROM subscriptions WHERE is_active = 1) AS active_subscribers,
    (SELECT ROUND(SUM(amount), 2) FROM payments)            AS revenue_to_date
FROM users;
