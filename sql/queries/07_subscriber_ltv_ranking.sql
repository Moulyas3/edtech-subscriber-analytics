-- The 20 highest-revenue subscribers so far, with a RANK window function.
-- Annual subscribers from Referral and Organic Search tend to dominate the top,
-- which is the same pattern the lifetime-value analysis shows in aggregate.

WITH revenue AS (
    SELECT
        u.user_id,
        u.acquisition_channel,
        u.plan,
        SUM(p.amount) AS total_revenue
    FROM users u
    JOIN payments p ON p.user_id = u.user_id
    GROUP BY u.user_id, u.acquisition_channel, u.plan
)
SELECT
    user_id,
    acquisition_channel,
    plan,
    total_revenue,
    RANK() OVER (ORDER BY total_revenue DESC) AS revenue_rank
FROM revenue
ORDER BY revenue_rank
LIMIT 20;
