-- WHO (1): bowler type within each phase. Only wickets credited to the bowler count,
-- so run outs are excluded. Shortened innings are left out, as in WHEN.
CREATE OR REPLACE VIEW bowler_type_by_phase AS
WITH balls AS (
    SELECT d.batter_id, s.type, d.phase, count(*) AS balls
    FROM deliveries d JOIN bowler_styles s USING (bowler_id)
    WHERE d.is_ball_faced AND NOT d.is_shortened_innings
    GROUP BY ALL
),
outs AS (
    SELECT x.player_out_id AS batter_id, s.type, x.phase, count(*) AS outs
    FROM dismissals x
    JOIN deliveries d USING (match_id, innings, ball_seq)
    JOIN bowler_styles s ON s.bowler_id = x.bowler_id   -- drops uncredited wickets
    WHERE x.is_dismissal AND NOT d.is_shortened_innings
    GROUP BY ALL
),
counts AS (
    SELECT batter_id, type, phase, coalesce(balls, 0) AS balls, coalesce(outs, 0) AS outs
    FROM balls FULL JOIN outs USING (batter_id, type, phase)
),
league AS (
    SELECT *,
           sum(outs)  OVER (PARTITION BY type, phase) - outs  AS league_outs,
           sum(balls) OVER (PARTITION BY type, phase) - balls AS league_balls
    FROM counts
)
SELECT *,
       100.0 * outs / nullif(balls, 0)               AS rate,
       100.0 * league_outs / nullif(league_balls, 0) AS league_rate,
       balls * league_outs / nullif(league_balls, 0) AS expected_outs
FROM league;

-- WHO (2): one row per type. expected_outs is how many times an average batter would
-- have been out facing the same types in the same phases. The index is actual / expected.
CREATE OR REPLACE VIEW bowler_types AS
SELECT batter_id, type,
       sum(balls)                               AS balls,
       sum(outs)                                AS outs,
       sum(expected_outs)                       AS expected_outs,
       100.0 * sum(outs) / nullif(sum(balls), 0)          AS rate,
       100.0 * sum(expected_outs) / nullif(sum(balls), 0) AS league_rate,
       sum(outs) / nullif(sum(expected_outs), 0)          AS index
FROM bowler_type_by_phase
GROUP BY ALL;

-- WHO (3): head to head with each bowler. These are plain counts with no phase
-- comparison, so shortened innings stay in and the numbers match published records.
CREATE OR REPLACE VIEW head_to_head AS
WITH balls AS (
    SELECT batter_id, bowler_id,
           count(*) FILTER (WHERE is_ball_faced) AS balls,
           sum(batter_runs)                      AS runs
    FROM deliveries GROUP BY ALL
),
outs AS (
    SELECT player_out_id AS batter_id, bowler_id, count(*) AS outs
    FROM dismissals WHERE is_dismissal AND bowler_id IS NOT NULL GROUP BY ALL
)
SELECT batter_id, bowler_id, s.name AS bowler, s.type, balls, runs,
       coalesce(outs, 0) AS outs
FROM balls LEFT JOIN outs USING (batter_id, bowler_id)
JOIN bowler_styles s USING (bowler_id);
