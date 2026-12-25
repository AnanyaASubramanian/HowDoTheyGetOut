"""Rebuilding the database must never lose or invent a bowling style."""
import duckdb
import pandas as pd

from pipeline.bowler_styles import coverage, sync_styles


def make_db():
    con = duckdb.connect()
    con.execute("CREATE TABLE players AS SELECT * FROM (VALUES ('a','Ann'), ('b','Bob')) t(player_id, name)")
    # Bob bowls three legal balls and Ann one.
    con.execute("""CREATE TABLE deliveries AS
        SELECT * FROM (VALUES ('a',0,0), ('b',0,0), ('b',0,0), ('b',0,0), ('a',1,0))
        t(bowler_id, wides, noballs)""")
    con.execute("CREATE TABLE bowler_styles (bowler_id TEXT, name TEXT, arm TEXT, type TEXT, source TEXT)")
    return con


def test_new_bowlers_are_unknown_and_sorted_by_balls(tmp_path):
    con, path = make_db(), tmp_path / "styles.csv"
    sync_styles(con, path)
    styles = pd.read_csv(path)
    assert list(styles["bowler_id"]) == ["b", "a"]
    assert set(styles["type"]) == {"unknown"}
    assert coverage(con) == 0


def test_hand_entered_styles_survive_a_rebuild(tmp_path):
    path = tmp_path / "styles.csv"
    path.write_text("bowler_id,name,arm,type,source\nb,Bob,right,pace,a website\n")
    con = make_db()
    sync_styles(con, path)
    saved = pd.read_csv(path).set_index("bowler_id").loc["b"]
    assert (saved["arm"], saved["type"], saved["source"]) == ("right", "pace", "a website")
    assert coverage(con) == 75
