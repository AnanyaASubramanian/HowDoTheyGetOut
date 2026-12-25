"""Keep bowler_styles.csv in step with the data without losing hand-entered styles."""
from pathlib import Path

import pandas as pd

# Committed to git, unlike /data, because it is typed in by hand.
STYLES_CSV = Path(__file__).with_name("bowler_styles.csv")
COLUMNS = ["bowler_id", "name", "arm", "type", "source"]


def sync_styles(con, path=STYLES_CSV):
    """List every bowler, most balls bowled first. New bowlers start as 'unknown'."""
    bowlers = con.execute("""
        SELECT d.bowler_id, p.name
        FROM deliveries d JOIN players p ON p.player_id = d.bowler_id
        WHERE d.wides = 0 AND d.noballs = 0
        GROUP BY ALL
        ORDER BY count(*) DESC, d.bowler_id
    """).df()
    if path.exists():
        saved = pd.read_csv(path, dtype=str, keep_default_na=False)
    else:
        saved = pd.DataFrame(columns=COLUMNS, dtype=str)

    styles = bowlers.merge(saved.drop(columns="name"), on="bowler_id", how="left")
    for column in ("arm", "type"):
        styles[column] = styles[column].fillna("").str.strip().replace("", "unknown")
    styles["source"] = styles["source"].fillna("")
    styles = styles[COLUMNS]
    styles.to_csv(path, index=False)
    con.execute("INSERT INTO bowler_styles BY NAME SELECT * FROM styles")


def coverage(con):
    """Percentage of legal balls bowled by someone whose type is known."""
    return con.execute("""
        SELECT 100.0 * count(*) FILTER (WHERE s.type <> 'unknown') / count(*)
        FROM deliveries d JOIN bowler_styles s USING (bowler_id)
        WHERE d.wides = 0 AND d.noballs = 0
    """).fetchone()[0]
