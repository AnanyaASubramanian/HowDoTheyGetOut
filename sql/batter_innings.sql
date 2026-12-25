-- One row per batter per innings, INCLUDING not-outs and batters who never faced a ball.
-- The "how far in" analysis needs the not-outs in its denominator.
CREATE TABLE batter_innings AS
WITH at_crease AS (
    SELECT match_id, innings, batter_id FROM deliveries
    UNION                                   -- UNION also removes duplicates
    SELECT match_id, innings, non_striker_id FROM deliveries
),
batting AS (
    SELECT match_id, innings, batter_id,
           count(*) FILTER (WHERE is_ball_faced) AS balls_faced,
           sum(batter_runs)                      AS runs
    FROM deliveries
    GROUP BY ALL
),
exits AS (
    SELECT match_id, innings, player_out_id AS batter_id,
           bool_or(is_dismissal)                AS was_out,
           arg_max(kind, (ball_seq, wicket_no)) AS how_ended
    FROM dismissals
    GROUP BY ALL
)
SELECT c.match_id, c.innings, c.batter_id,
       coalesce(b.balls_faced, 0)::INTEGER AS balls_faced,
       coalesce(b.runs, 0)::INTEGER        AS runs,
       coalesce(e.was_out, false)          AS was_out,
       coalesce(e.how_ended, 'not out')    AS how_ended
FROM at_crease c
LEFT JOIN batting b USING (match_id, innings, batter_id)
LEFT JOIN exits   e USING (match_id, innings, batter_id);
