"""Add intervals to every batter's figures and write the site's JSON.

Run: python -m pipeline.export
"""
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from pipeline.build_db import DB_PATH
from pipeline.bowler_styles import coverage
from pipeline.headline import NOTHING, league_summary, write_headline
from pipeline.stats import ShareModel, RateModel, is_unusual

OUT_DIR = Path("docs/data")
NAMES_CSV = Path(__file__).with_name("full_names.csv")   # Cricsheet only has "V Kohli"
PANELS = {
    "how": ["caught", "bowled", "run out", "lbw", "caught and bowled", "stumped", "other"],
    "when": ["powerplay", "middle", "death"],
    "who": ["pace", "off spin", "leg spin", "left-arm orthodox", "left-arm wrist spin", "unknown"],
    "far": ["1-10", "11-20", "21-30", "31+"],
}
NEVER_UNUSUAL = ["other", "unknown"]   # mixed bags, so a finding would mean nothing
SMALL_SAMPLE = 5                       # typical dismissals below this are shown faded


def add_statistics(pattern):
    """Add both indexes with intervals, and the flags. One model per panel and category."""
    # A category he has never been exposed to says nothing about him.
    rows = pattern[pattern.usual_expected > 0].copy()
    models = {}
    for (panel, category), group in rows.groupby(["panel", "category"]):
        outs, total, share = group.outs, group.panel_outs, group.expected_share
        model = models[panel, category] = ShareModel(outs, total, share)
        rows.loc[group.index, ["index", "low", "high"]] = np.column_stack(
            model.estimate(outs, total, share))

        if panel == "how":   # shares of a total, so the share model applies here too
            context = (total, group.league_expected / total)
            league = ShareModel(outs, *context)
        else:
            context = (group.league_expected,)
            league = RateModel(outs, *context)
        rows.loc[group.index, ["league_index", "league_low", "league_high"]] = np.column_stack(
            league.estimate(outs, *context))

    rows["raw_index"] = rows.outs / rows.panel_outs / rows.expected_share
    rows["unusual"] = is_unusual(rows.low, rows.high) & ~rows.category.isin(NEVER_UNUSUAL)
    rows["small_sample"] = rows.panel_outs * rows.expected_share < SMALL_SAMPLE
    return rows, models


def simulate_flukes(rows, models, rounds=100, seed=1):
    """Average number of 'unusual' flags if every batter really followed the usual pattern."""
    rng = np.random.default_rng(seed)
    simulated = {}   # row label -> simulated dismissals, one per round
    for _, group in rows.groupby(["batter_id", "panel"]):
        draws = rng.multinomial(group.panel_outs.iloc[0], group.expected_share, size=rounds)
        simulated.update(zip(group.index, draws.T))

    flags = 0
    for (panel, category), group in rows.groupby(["panel", "category"]):
        if category in NEVER_UNUSUAL:
            continue
        outs = np.array([simulated[label] for label in group.index])
        total, share = (np.broadcast_to(group[c].to_numpy()[:, None], outs.shape)
                        for c in ("panel_outs", "expected_share"))
        below = models[panel, category].chance_below_average(outs, total, share)
        flags += ((below < 0.025) | (below > 0.975)).sum()
    return flags / rounds


def full_names():
    return pd.read_csv(NAMES_CSV, index_col="player_id").full_name


def summaries(con):
    """One row per batter who has ever been to the crease."""
    players = con.execute("""
        SELECT p.player_id AS id, p.name, p.all_names,
               count(*)                                          AS innings,
               sum(b.runs)::INTEGER                              AS runs,
               sum(b.balls_faced)::INTEGER                       AS balls,
               count(*) FILTER (WHERE b.was_out)                 AS dismissals,
               count(*) FILTER (WHERE b.how_ended = 'retired out')  AS retired_out,
               min(m.season) AS first_season, max(m.season)      AS last_season,
               p.player_id IN (SELECT batter_id FROM regulars)   AS has_page
        FROM batter_innings b
        JOIN players p ON p.player_id = b.batter_id
        JOIN matches m USING (match_id)
        GROUP BY ALL ORDER BY dismissals DESC, p.name
    """).df()
    players["full_name"] = players.id.map(full_names()).fillna(players.name)
    return players


def top_bowlers(con, batter_id):
    bowlers = con.execute("""
        SELECT bowler_id, bowler, type, outs, balls, runs::INTEGER AS runs
        FROM head_to_head WHERE batter_id = ? AND outs > 0
        ORDER BY outs DESC, balls, bowler LIMIT 10
    """, [batter_id]).df()
    bowlers["bowler"] = bowlers.bowler_id.map(full_names()).fillna(bowlers.bowler)
    return bowlers.drop(columns="bowler_id").to_dict("records")


def panel_rows(batter_rows, panel):
    keep = ["category", "outs", "exposure", "panel_outs", "expected_share", "raw_index",
            "index", "low", "high", "league_expected", "league_index", "league_low",
            "league_high", "unusual", "small_sample"]
    rows = batter_rows[batter_rows.panel == panel].set_index("category", drop=False)
    rows = rows.reindex([c for c in PANELS[panel] if c in rows.index])
    return rows[keep].round(4).to_dict("records")


def write_json(path, data):
    path.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")))


def export(con, out_dir=OUT_DIR):
    rows, models = add_statistics(con.execute(
        "FROM pattern ORDER BY batter_id, panel, category").df())
    players = summaries(con)
    batters_dir = Path(out_dir) / "batters"
    batters_dir.mkdir(parents=True, exist_ok=True)

    by_batter = dict(list(rows.groupby("batter_id")))
    findings = []   # batters with a supported weakness, for the landing page
    for player in players[players.has_page].to_dict("records"):
        batter_rows = by_batter[player["id"]]
        panels = {panel: panel_rows(batter_rows, panel) for panel in PANELS}
        headline = write_headline(batter_rows.to_dict("records"))
        if not headline.startswith(NOTHING):
            findings.append({"id": player["id"], "full_name": player["full_name"],
                             "headline": headline})
        write_json(batters_dir / f"{player['id']}.json", {
            **player,
            "headline": headline,
            "league_summary": league_summary(panels["when"]),
            "panels": panels,
            "bowlers": top_bowlers(con, player["id"]),
        })

    # Everyone is searchable. Those under 30 dismissals get an explanation, not a page.
    write_json(Path(out_dir) / "players.json", players[
        ["id", "full_name", "name", "all_names", "dismissals", "has_page"]].to_dict("records"))

    tested = ~rows.category.isin(NEVER_UNUSUAL)
    first, last, matches = con.execute(
        "SELECT min(date)::VARCHAR, max(date)::VARCHAR, count(*) FROM matches").fetchone()
    meta = {
        "first_match": first, "last_match": last, "matches": matches,
        "batters": int(players.has_page.sum()),
        "style_coverage": round(coverage(con), 1),
        "comparisons": int(tested.sum()), "unusual": int(rows.unusual.sum()),
        "expected_flukes": round(simulate_flukes(rows, models), 1),
        "findings": findings,
        "prior_strength": {f"{panel}: {category}": round(model.typical_strength)
                           for (panel, category), model in models.items()},
    }
    write_json(Path(out_dir) / "meta.json", meta)
    return rows, meta


def main():
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        rows, meta = export(con)
    print(f"{meta['batters']} batters, {meta['comparisons']} comparisons, "
          f"{meta['unusual']} unusual (about {meta['expected_flukes']} expected by chance)")


if __name__ == "__main__":
    main()
