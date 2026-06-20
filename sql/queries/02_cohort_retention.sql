-- Monthly signup cohorts and how much of each cohort is still subscribed.
-- Recent cohorts have not been observed long enough to reach the later
-- milestones, so their 6-month figures read low. The Python analysis blanks
-- those unobservable cells out; here they are left in with this caveat noted.

WITH cohort AS (
    SELECT
        substr(u.signup_date, 1, 7) AS cohort_month,
        s.tenure_months_observed,
        s.is_active
    FROM users u
    JOIN subscriptions s ON s.user_id = u.user_id
)
SELECT
    cohort_month,
    COUNT(*)                                                                   AS subscribers,
    ROUND(100.0 * AVG(CASE WHEN tenure_months_observed > 3 THEN 1 ELSE 0 END), 1) AS retained_3m_pct,
    ROUND(100.0 * AVG(CASE WHEN tenure_months_observed > 6 THEN 1 ELSE 0 END), 1) AS retained_6m_pct,
    ROUND(100.0 * AVG(is_active), 1)                                           AS still_active_pct
FROM cohort
GROUP BY cohort_month
ORDER BY cohort_month;
