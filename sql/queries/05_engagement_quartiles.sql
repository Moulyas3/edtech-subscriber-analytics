-- Split subscribers into four engagement quartiles by their average active days,
-- then show how retention and revenue climb with engagement. Quartile 1 is the
-- least engaged, quartile 4 the most. Uses a window function (NTILE) over a
-- per-subscriber summary built in a CTE.

WITH per_user AS (
    SELECT
        user_id,
        AVG(days_active)    AS avg_days_active,
        AVG(minutes_watched) AS avg_minutes
    FROM monthly_activity
    GROUP BY user_id
),
ranked AS (
    SELECT
        user_id,
        avg_days_active,
        NTILE(4) OVER (ORDER BY avg_days_active) AS engagement_quartile
    FROM per_user
),
revenue AS (
    SELECT user_id, SUM(amount) AS total_revenue
    FROM payments
    GROUP BY user_id
)
SELECT
    r.engagement_quartile,
    COUNT(*)                            AS subscribers,
    ROUND(AVG(r.avg_days_active), 1)    AS avg_active_days,
    ROUND(100.0 * AVG(s.is_active), 1)  AS still_active_pct,
    ROUND(AVG(rev.total_revenue), 2)    AS avg_revenue
FROM ranked r
JOIN subscriptions s ON s.user_id = r.user_id
JOIN revenue rev     ON rev.user_id = r.user_id
GROUP BY r.engagement_quartile
ORDER BY r.engagement_quartile;
