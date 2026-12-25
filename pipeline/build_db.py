"""Build data/cricket.duckdb from the raw files.  Run: python -m pipeline.build_db"""
import json
from collections import defaultdict
from pathlib import Path

import duckdb
import pandas as pd

from pipeline.bowler_styles import STYLES_CSV, coverage, sync_styles
from pipeline.parse import parse_match

RAW_DIR = Path("data/raw/ipl_json")
DB_PATH = Path("data/cricket.duckdb")
SQL_DIR = Path("sql")


def load_matches(raw_dir):
    matches = [parse_match(path.stem, json.loads(path.read_text()))
               for path in raw_dir.glob("*.json")]
    # Date order, so the last name seen for a player is the most recent one.
    return sorted(matches, key=lambda m: (m["match"]["date"], m["match"]["match_id"]))


def player_rows(matches):
    names = defaultdict(list)
    for match in matches:
        for player_id, name in match["players"].items():
            if name in names[player_id]:
                names[player_id].remove(name)
            names[player_id].append(name)
    return [{"player_id": i, "name": n[-1], "all_names": " | ".join(n)}
            for i, n in names.items()]


def insert(con, table, rows):
    frame = pd.DataFrame(rows)
    con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM frame")


def build(raw_dir=RAW_DIR, db_path=DB_PATH, styles_csv=STYLES_CSV):
    matches = load_matches(raw_dir)
    if not matches:
        raise SystemExit(f"No match files in {raw_dir}. Run: python -m pipeline.download")

    Path(db_path).unlink(missing_ok=True)   # always rebuilt from scratch
    con = duckdb.connect(str(db_path))
    con.execute((SQL_DIR / "schema.sql").read_text())
    insert(con, "matches", [m["match"] for m in matches])
    insert(con, "players", player_rows(matches))
    insert(con, "deliveries", [row for m in matches for row in m["deliveries"]])
    insert(con, "dismissals", [row for m in matches for row in m["dismissals"]])
    con.execute((SQL_DIR / "batter_innings.sql").read_text())
    sync_styles(con, styles_csv)
    for path in sorted((SQL_DIR / "analysis").glob("*.sql")):
        con.execute(path.read_text())
    return con


def main():
    con = build()
    for table in ("matches", "players", "deliveries", "dismissals",
                  "batter_innings", "bowler_styles"):
        count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"{table:15}{count:>9,}")
    print(f"Bowling style known for {coverage(con):.1f}% of balls")
    con.close()


if __name__ == "__main__":
    main()
