"""Print one batter's figures beside the league's.

Run: python -m pipeline.show_batter "V Kohli"
"""
import sys

import duckdb

from pipeline.build_db import DB_PATH

TABLES = [
    ("HOW: share of dismissals, %", """
        SELECT kind, outs, share, league_share AS league, index
        FROM how WHERE batter_id = $id ORDER BY league_share DESC"""),
    ("WHEN: dismissals per 100 balls faced", """
        SELECT phase, balls, outs, rate, league_rate AS league, index
        FROM phase_rates WHERE batter_id = $id
        ORDER BY list_position(['powerplay', 'middle', 'death'], phase)"""),
    ("WHO: bowler type, league figure adjusted to the phases he faced each type in", """
        SELECT type, balls, outs, expected_outs AS expected, rate, league_rate AS league, index
        FROM bowler_types WHERE batter_id = $id ORDER BY balls DESC"""),
    ("WHO: pace and spin types by phase", """
        SELECT type, phase, balls, outs, rate, league_rate AS league
        FROM bowler_type_by_phase WHERE batter_id = $id AND type <> 'unknown'
        ORDER BY type, list_position(['powerplay', 'middle', 'death'], phase)"""),
    ("WHO: bowlers who dismissed him most (all innings)", """
        SELECT bowler, type, outs, balls, runs
        FROM head_to_head WHERE batter_id = $id AND outs > 0
        ORDER BY outs DESC, balls LIMIT 10"""),
    ("HOW FAR IN: risk at each stage, given he is still batting", """
        SELECT stage, innings_reaching AS innings, balls, outs, rate, league_rate AS league,
               chance_in_10 AS "chance in 10 balls %", league_chance_in_10 AS "league %", index
        FROM balls_in WHERE batter_id = $id ORDER BY stage"""),
]


def find_batter(con, name):
    matches = con.execute("SELECT player_id FROM players WHERE name = ?", [name]).fetchall()
    if len(matches) != 1:
        raise SystemExit(f"{len(matches)} players are named {name!r}; expected exactly one")
    return matches[0][0]


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "V Kohli"
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        batter_id = find_batter(con, name)
        print(f"{name}  (league = every other batter)")
        for title, query in TABLES:
            table = con.execute(query, {"id": batter_id}).df()
            print(f"\n{title}\n{table.to_string(index=False, float_format='{:.2f}'.format)}")


if __name__ == "__main__":
    main()
