"""Recompute the SQL results in pandas, dropping the batter's rows from the league entirely."""
from pathlib import Path

import duckdb
import pytest

from pipeline.build_db import DB_PATH

pytestmark = pytest.mark.skipif(not Path(DB_PATH).exists(), reason="database not built")
KOHLI = "ba607b88"


@pytest.fixture(scope="module")
def data():
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        names = ("deliveries", "dismissals", "batter_innings", "bowler_styles",
                 "how", "phase_rates", "bowler_types", "balls_in")
        yield {name: con.execute(f"FROM {name}").df() for name in names}


def result(data, view, key):
    frame = data[view]
    return frame[frame.batter_id == KOHLI].set_index(key)


def full_innings(data):
    """Balls faced and dismissals, without shortened innings."""
    balls = data["deliveries"]
    balls = balls[~balls.is_shortened_innings]
    keys = ["match_id", "innings", "ball_seq"]
    outs = data["dismissals"]
    outs = outs[outs.is_dismissal].merge(balls[keys], on=keys)
    return balls[balls.is_ball_faced], outs


def test_how(data):
    outs = data["dismissals"][data["dismissals"].is_dismissal]
    his, league = outs[outs.player_out_id == KOHLI], outs[outs.player_out_id != KOHLI]
    view = result(data, "how", "kind")
    for kind in ("caught", "bowled", "lbw", "run out", "stumped", "caught and bowled"):
        assert view.share[kind] == pytest.approx(100 * (his.kind == kind).mean())
        assert view.league_share[kind] == pytest.approx(100 * (league.kind == kind).mean())
    assert view.outs.sum() == len(his)


def test_when(data):
    balls, outs = full_innings(data)
    view = result(data, "phase_rates", "phase")
    for phase in ("powerplay", "middle", "death"):
        b, o = balls[balls.phase == phase], outs[outs.phase == phase]
        assert view.rate[phase] == pytest.approx(
            100 * (o.player_out_id == KOHLI).sum() / (b.batter_id == KOHLI).sum())
        assert view.league_rate[phase] == pytest.approx(
            100 * (o.player_out_id != KOHLI).sum() / (b.batter_id != KOHLI).sum())


def test_who_compares_within_the_same_phase(data):
    balls, outs = full_innings(data)
    styles = data["bowler_styles"].set_index("bowler_id").type
    balls = balls.assign(type=balls.bowler_id.map(styles))
    outs = outs.dropna(subset="bowler_id")
    outs = outs.assign(type=outs.bowler_id.map(styles))
    view = result(data, "bowler_types", "type")
    for bowler_type in view.index:
        expected = 0
        for phase in ("powerplay", "middle", "death"):
            b = balls[(balls.type == bowler_type) & (balls.phase == phase)]
            o = outs[(outs.type == bowler_type) & (outs.phase == phase)]
            league_rate = (o.player_out_id != KOHLI).sum() / (b.batter_id != KOHLI).sum()
            expected += (b.batter_id == KOHLI).sum() * league_rate
        assert view.expected_outs[bowler_type] == pytest.approx(expected)
        assert view.outs[bowler_type] == \
            ((outs.type == bowler_type) & (outs.player_out_id == KOHLI)).sum()


def test_how_far_in_counts_not_out_innings(data):
    innings = data["batter_innings"]
    view = result(data, "balls_in", "stage")
    his = innings[innings.batter_id == KOHLI]
    # Every ball and every dismissal lands in exactly one stage.
    assert view.balls.sum() == his.balls_faced.sum()
    assert view.outs.sum() == his.was_out.sum()
    # Second stage by hand, from innings that got past 10 balls, out or not.
    for group, column in ((his, "rate"), (innings[innings.batter_id != KOHLI], "league_rate")):
        reached = group[group.balls_faced > 10]
        balls = (reached.balls_faced.clip(upper=20) - 10).sum()
        outs = (reached.was_out & (reached.balls_faced <= 20)).sum()
        assert view[column]["11-20"] == pytest.approx(100 * outs / balls)
