-- Regular batters: the ones who get a page on the site.
CREATE OR REPLACE VIEW regulars AS
SELECT player_out_id AS batter_id, count(*) AS dismissals
FROM dismissals
WHERE is_dismissal
GROUP BY ALL
HAVING count(*) >= 30;

-- All four panels in one shape, for regular batters only.
-- `exposure` is what the outs are measured against: balls faced, or for HOW, dismissals.
-- `stratum` is the phase in WHO, so bowler types are only compared within a phase.
CREATE OR REPLACE VIEW panel_counts AS
WITH everyone AS (
    SELECT batter_id, 'how' AS panel, kind AS category, '' AS stratum,
           outs, batter_total AS exposure, batter_total * league_share / 100 AS league_expected
    FROM how
    UNION ALL
    SELECT batter_id, 'when', phase, '', outs, balls, expected_outs FROM phase_rates
    UNION ALL
    SELECT batter_id, 'who', type, phase, outs, balls, expected_outs FROM bowler_type_by_phase
    UNION ALL
    SELECT batter_id, 'far', stage, '', outs, balls, expected_outs FROM balls_in
)
SELECT everyone.* FROM everyone JOIN regulars USING (batter_id);

-- The PATTERN question: of this batter's dismissals, what share came from each category,
-- and what share would we expect if he got out in the usual pattern of OTHER regular
-- batters, given the balls he actually faced? His overall quality cancels out.
-- Tailenders are left out of this baseline because they are weak in different places
-- (mostly their first 10 balls), which would make every good batter look unusual.
CREATE OR REPLACE VIEW pattern AS
WITH expected AS (
    SELECT *,
           exposure * (sum(outs) OVER w - outs)
               / nullif(sum(exposure) OVER w - exposure, 0) AS usual_expected
    FROM panel_counts
    WINDOW w AS (PARTITION BY panel, category, stratum)
),
categories AS (
    SELECT batter_id, panel, category,
           sum(outs)::INTEGER                AS outs,
           sum(exposure)::INTEGER            AS exposure,
           coalesce(sum(league_expected), 0) AS league_expected,
           coalesce(sum(usual_expected), 0)  AS usual_expected
    FROM expected
    GROUP BY ALL
)
SELECT *,
       (sum(outs) OVER b)::INTEGER             AS panel_outs,
       usual_expected / sum(usual_expected) OVER b AS expected_share
FROM categories
WINDOW b AS (PARTITION BY batter_id, panel);
