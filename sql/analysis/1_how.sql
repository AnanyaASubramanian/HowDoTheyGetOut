-- HOW: each kind's share of a batter's dismissals, against everyone else's share.
CREATE OR REPLACE VIEW how AS
WITH grouped AS (
    SELECT player_out_id AS batter_id,
           CASE WHEN kind IN ('hit wicket', 'obstructing the field')
                THEN 'other' ELSE kind END AS kind
    FROM dismissals
    WHERE is_dismissal
),
-- Every batter gets a row for every kind, so "never lbw" shows as 0, not as missing.
counts AS (
    SELECT b.batter_id, k.kind, count(g.kind) AS outs
    FROM (SELECT DISTINCT batter_id FROM grouped) b
    CROSS JOIN (SELECT DISTINCT kind FROM grouped) k
    LEFT JOIN grouped g ON g.batter_id = b.batter_id AND g.kind = k.kind
    GROUP BY ALL
),
totals AS (
    SELECT *,
           sum(outs) OVER (PARTITION BY batter_id)          AS batter_total,
           -- League = everybody minus this batter.
           sum(outs) OVER (PARTITION BY kind) - outs        AS league_outs,
           sum(outs) OVER () - sum(outs) OVER (PARTITION BY batter_id) AS league_total
    FROM counts
)
SELECT batter_id, kind, outs, batter_total, league_outs, league_total,
       100.0 * outs / batter_total        AS share,
       100.0 * league_outs / league_total AS league_share,
       (outs / batter_total) / (league_outs / league_total) AS index
FROM totals;
