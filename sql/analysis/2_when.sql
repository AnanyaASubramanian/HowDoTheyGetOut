-- WHEN: dismissals per 100 balls faced in each phase, against everyone else's rate.
-- Shortened innings are left out: over 4 of a 5-over game is not really a powerplay over.
CREATE OR REPLACE VIEW phase_rates AS
WITH balls AS (
    SELECT batter_id, phase, count(*) AS balls
    FROM deliveries
    WHERE is_ball_faced AND NOT is_shortened_innings
    GROUP BY ALL
),
outs AS (
    SELECT x.player_out_id AS batter_id, x.phase, count(*) AS outs
    FROM dismissals x
    JOIN deliveries d USING (match_id, innings, ball_seq)
    WHERE x.is_dismissal AND NOT d.is_shortened_innings
    GROUP BY ALL
),
counts AS (   -- FULL JOIN: someone can be run out in a phase without facing a ball in it
    SELECT batter_id, phase, coalesce(balls, 0) AS balls, coalesce(outs, 0) AS outs
    FROM balls FULL JOIN outs USING (batter_id, phase)
),
league AS (
    SELECT *,
           sum(outs)  OVER (PARTITION BY phase) - outs  AS league_outs,
           sum(balls) OVER (PARTITION BY phase) - balls AS league_balls
    FROM counts
)
SELECT *,
       100.0 * outs / nullif(balls, 0)     AS rate,
       100.0 * league_outs / league_balls  AS league_rate,
       balls * league_outs / league_balls  AS expected_outs,
       outs / nullif(balls * league_outs / league_balls, 0) AS index
FROM league;
