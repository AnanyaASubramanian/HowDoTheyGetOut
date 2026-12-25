-- HOW FAR IN: the risk of getting out at each stage of an innings, given the batter is
-- still in. A 14-ball innings adds 10 balls to '1-10' and 4 to '11-20', whether or not it
-- ended in a dismissal. That is how not-out innings count in the denominator.
CREATE OR REPLACE VIEW balls_in AS
WITH stages (stage, first_ball, last_ball) AS (
    VALUES ('1-10', 1, 10), ('11-20', 11, 20), ('21-30', 21, 30), ('31+', 31, 9999)
),
counts AS (
    SELECT i.batter_id, s.stage,
           count(*) FILTER (WHERE i.balls_faced >= s.first_ball) AS innings_reaching,
           sum(greatest(least(i.balls_faced, s.last_ball) - s.first_ball + 1, 0)) AS balls,
           -- greatest(..., 1): out before facing a ball belongs in the first stage.
           count(*) FILTER (WHERE i.was_out
               AND greatest(i.balls_faced, 1) BETWEEN s.first_ball AND s.last_ball) AS outs
    FROM batter_innings i CROSS JOIN stages s
    GROUP BY ALL
),
league AS (
    SELECT *,
           sum(outs)  OVER (PARTITION BY stage) - outs  AS league_outs,
           sum(balls) OVER (PARTITION BY stage) - balls AS league_balls
    FROM counts
)
SELECT *,
       100.0 * outs / nullif(balls, 0)    AS rate,
       100.0 * league_outs / league_balls AS league_rate,
       -- Chance of being out within 10 balls if every ball in the stage is equally risky.
       100 * (1 - (1 - least(outs / nullif(balls, 0), 1)) ** 10) AS chance_in_10,
       100 * (1 - (1 - league_outs / league_balls) ** 10)       AS league_chance_in_10,
       balls * league_outs / league_balls                       AS expected_outs,
       outs / nullif(balls * league_outs / league_balls, 0)     AS index
FROM league;
