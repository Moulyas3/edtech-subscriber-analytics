-- Trial-to-paid conversion by trial group: the primary metric of the
-- trial-length experiment. The 14-day group is expected to convert higher.
-- The significance test itself is done in src/ab_test.py.

SELECT
    trial_group,
    COUNT(*)                         AS users,
    SUM(converted)                   AS converted,
    ROUND(100.0 * AVG(converted), 2) AS conversion_pct
FROM users
GROUP BY trial_group
ORDER BY trial_group;
