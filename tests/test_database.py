"""Checks on the real database.  Build it first: python -m pipeline.build_db"""
import json
from pathlib import Path

import duckdb
import pytest

from pipeline.build_db import DB_PATH, RAW_DIR

pytestmark = pytest.mark.skipif(not Path(DB_PATH).exists(), reason="database not built")


@pytest.fixture(scope="module")
def con():
    with duckdb.connect(str(DB_PATH), read_only=True) as connection:
        yield connection


def innings_totals(con):
    """{(match_id, innings): (runs, wickets)}. A scorecard's wickets omit retired hurt."""
    rows = con.execute("""
        WITH runs AS (
            SELECT match_id, innings, sum(total_runs)::INTEGER AS runs
            FROM deliveries GROUP BY ALL),
        wickets AS (
            SELECT match_id, innings, count(*) AS wickets
            FROM dismissals WHERE kind <> 'retired hurt' GROUP BY ALL)
        SELECT match_id, innings, runs, coalesce(wickets, 0)
        FROM runs LEFT JOIN wickets USING (match_id, innings)
    """).fetchall()
    return {(match, innings): (runs, wickets) for match, innings, runs, wickets in rows}


# --- Published figures -----------------------------------------------------

# Match IDs are also ESPNcricinfo's: espncricinfo.com/ci/engine/match/<id>.html
SCORECARDS = {
    "335982": [(222, 3), (82, 10)],    # 2008, first IPL match
    "392190": [(150, 6), (150, 8)],    # 2009, tie: super over must not be counted
    "598027": [(263, 5), (133, 9)],    # 2013, Gayle 175*
    "733993": [(143, 7), (44, 2)],     # 2014, chase cut to 5 overs
    "1535465": [(155, 8), (161, 5)],   # 2026 final
}


@pytest.mark.parametrize("match_id", SCORECARDS)
def test_scorecards(con, match_id):
    totals = innings_totals(con)
    assert [totals[match_id, 1], totals[match_id, 2]] == SCORECARDS[match_id]


# (runs, dismissals, balls faced). Retired players, so the totals are final.
# Runs: myKhel. Dismissals: runs / published average. Balls: CricketAddictor season
# tables for de Villiers and Dhawan, and the IPL website for Raina.
PUBLISHED = {
    "AB de Villiers": (5162, 130, 3403),
    "S Dhawan": (6769, 192, 5324),
    "SK Raina": (5528, 170, 4042),
}
# Sources disagree by one ball in three of Raina's seasons (2008, 2014, 2015).
# The net effect is that Cricsheet has one more ball than the IPL website.
KNOWN_BALL_GAPS = {"SK Raina": 1}


@pytest.mark.parametrize("name", PUBLISHED)
def test_career_totals(con, name):
    ours = con.execute("""
        SELECT sum(b.runs)::INTEGER, count(*) FILTER (WHERE b.was_out),
               sum(b.balls_faced)::INTEGER
        FROM batter_innings b JOIN players p ON p.player_id = b.batter_id
        WHERE p.name = ?
    """, [name]).fetchone()
    runs, dismissals, balls = PUBLISHED[name]
    assert ours == (runs, dismissals, balls + KNOWN_BALL_GAPS.get(name, 0))


# --- Checks on every match -------------------------------------------------

def test_every_match_is_loaded(con):
    assert con.execute("SELECT count(*) FROM matches").fetchone()[0] == \
        len(list(RAW_DIR.glob("*.json")))


def test_winning_margins(con):
    """Our totals must reproduce the recorded margin of every match without D/L."""
    totals, checked = innings_totals(con), 0
    for path in RAW_DIR.glob("*.json"):
        outcome = json.loads(path.read_text())["info"]["outcome"]
        if "by" not in outcome or "method" in outcome:
            continue
        first, second = totals[path.stem, 1], totals[path.stem, 2]
        margin = ({"runs": first[0] - second[0]} if first[0] > second[0]
                  else {"wickets": 10 - second[1]})
        assert margin == outcome["by"], path.stem
        checked += 1
    assert checked > 1000


def test_dismissals_by_kind_add_up_for_every_batter(con):
    mismatches = con.execute("""
        WITH by_kind AS (
            SELECT player_out_id AS batter_id, kind, count(*) AS n
            FROM dismissals WHERE is_dismissal GROUP BY ALL),
        kinds AS (SELECT batter_id, sum(n) AS total FROM by_kind GROUP BY ALL),
        innings AS (
            SELECT batter_id, count(*) FILTER (WHERE was_out) AS total
            FROM batter_innings GROUP BY ALL)
        SELECT * FROM innings LEFT JOIN kinds USING (batter_id)
        WHERE innings.total <> coalesce(kinds.total, 0)
    """).fetchall()
    assert mismatches == []


@pytest.mark.parametrize("rule, violation", [
    ("runs add up", """SELECT 1 FROM deliveries WHERE total_runs <>
        batter_runs + wides + noballs + byes + legbyes + penalty"""),
    ("overs are 1-20", "SELECT 1 FROM deliveries WHERE over NOT BETWEEN 1 AND 20"),
    ("only wides are not faced",
        "SELECT 1 FROM deliveries WHERE is_ball_faced = (wides > 0)"),
    ("running count ends at the innings total", """
        SELECT 1 FROM deliveries JOIN batter_innings USING (match_id, innings, batter_id)
        GROUP BY match_id, innings, batter_id
        HAVING max(batter_balls_faced) <> any_value(balls_faced)"""),
    ("the player out was at the crease", """
        SELECT 1 FROM dismissals JOIN deliveries USING (match_id, innings, ball_seq)
        WHERE player_out_id NOT IN (batter_id, non_striker_id)"""),
    ("run outs have no bowler", """
        SELECT 1 FROM dismissals WHERE kind = 'run out' AND bowler_id IS NOT NULL"""),
])
def test_no_row_breaks_the_rule(con, rule, violation):
    assert con.execute(violation).fetchall() == [], rule
