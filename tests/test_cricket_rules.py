"""One test per cricket rule, using tiny made-up matches."""
import pytest

from pipeline.parse import is_shortened, parse_match, phase_of

NAMES = ["Asha", "Bela", "Cara", "Bowler"]


def ball(batter="Asha", non_striker="Bela", runs=0, extras=None, out=None):
    """`out` is a list of (player, kind) pairs."""
    extras = extras or {}
    extra_runs = sum(extras.values())
    data = {
        "batter": batter, "non_striker": non_striker, "bowler": "Bowler",
        "runs": {"batter": runs, "extras": extra_runs, "total": runs + extra_runs},
    }
    if extras:
        data["extras"] = extras
    if out:
        data["wickets"] = [{"player_out": p, "kind": k} for p, k in out]
    return data


def parse(*balls, over=0, extra_innings=(), outcome=None):
    innings = {"team": "A", "overs": [{"over": over, "deliveries": list(balls)}]}
    return parse_match("test", {
        "info": {
            "dates": ["2020-04-01"], "teams": ["A", "B"],
            "players": {"A": NAMES[:3], "B": NAMES[3:]},
            "registry": {"people": {n: n.lower() for n in NAMES}},
            "outcome": outcome or {"winner": "A"},
        },
        "innings": [innings, *extra_innings],
    })


# --- Balls faced -----------------------------------------------------------

def test_wide_is_not_a_ball_faced_but_no_ball_is():
    rows = parse(ball(), ball(extras={"wides": 1}), ball(extras={"noballs": 1}))["deliveries"]
    assert [r["is_ball_faced"] for r in rows] == [True, False, True]
    assert [r["batter_balls_faced"] for r in rows] == [1, 1, 2]


def test_byes_and_legbyes_count_as_balls_faced():
    rows = parse(ball(extras={"byes": 1}), ball(extras={"legbyes": 1}))["deliveries"]
    assert rows[-1]["batter_balls_faced"] == 2


def test_each_batter_has_a_separate_count():
    rows = parse(ball(), ball("Bela", "Asha"), ball())["deliveries"]
    assert [r["batter_balls_faced"] for r in rows] == [1, 1, 2]


# --- Who is out, and how many balls they had faced -------------------------

def test_non_striker_can_be_run_out_without_facing():
    [wicket] = parse(ball(out=[("Bela", "run out")]))["dismissals"]
    assert wicket["player_out_id"] == "bela"
    assert wicket["balls_faced"] == 0


@pytest.mark.parametrize("kind", ["stumped", "run out"])
def test_batter_can_be_out_off_a_wide(kind):
    [wicket] = parse(ball(), ball(extras={"wides": 1}, out=[("Asha", kind)]))["dismissals"]
    assert wicket["is_dismissal"]
    assert wicket["balls_faced"] == 1   # the wide does not add a ball


def test_one_delivery_can_hold_two_wickets():
    wickets = parse(ball(out=[("Asha", "caught"), ("Bela", "run out")]))["dismissals"]
    assert [(w["wicket_no"], w["player_out_id"]) for w in wickets] == [(1, "asha"), (2, "bela")]


# --- Bowler credit and retirements -----------------------------------------

@pytest.mark.parametrize("kind", [
    "caught", "bowled", "lbw", "stumped", "caught and bowled", "hit wicket"])
def test_bowler_is_credited(kind):
    [wicket] = parse(ball(out=[("Asha", kind)]))["dismissals"]
    assert wicket["bowler_id"] == "bowler" and wicket["is_dismissal"]


@pytest.mark.parametrize("kind", ["run out", "obstructing the field"])
def test_bowler_is_not_credited(kind):
    [wicket] = parse(ball(out=[("Asha", kind)]))["dismissals"]
    assert wicket["bowler_id"] is None and wicket["is_dismissal"]


@pytest.mark.parametrize("kind", ["retired hurt", "retired not out", "retired out"])
def test_retirements_are_not_dismissals(kind):
    [wicket] = parse(ball(out=[("Asha", kind)]))["dismissals"]
    assert not wicket["is_dismissal"] and wicket["bowler_id"] is None


# --- Overs, phases, super overs, shortened innings -------------------------

@pytest.mark.parametrize("over, phase", [
    (1, "powerplay"), (6, "powerplay"), (7, "middle"),
    (15, "middle"), (16, "death"), (20, "death")])
def test_phase_boundaries(over, phase):
    assert phase_of(over) == phase


@pytest.mark.parametrize("raw_over, over, phase", [
    (0, 1, "powerplay"), (5, 6, "powerplay"), (6, 7, "middle"), (15, 16, "death")])
def test_cricsheet_overs_start_at_zero(raw_over, over, phase):
    [row] = parse(ball(), over=raw_over)["deliveries"]
    assert (row["over"], row["phase"]) == (over, phase)


def test_super_overs_are_excluded():
    super_over = {"team": "A", "super_over": True, "overs": [
        {"over": 0, "deliveries": [ball(runs=6), ball(out=[("Asha", "bowled")])]}]}
    parsed = parse(ball(), extra_innings=[super_over])
    assert len(parsed["deliveries"]) == 1 and parsed["dismissals"] == []


@pytest.mark.parametrize("innings, expected", [
    ({"powerplays": [{"to": 5.6}]}, False),
    ({"powerplays": [{"to": 5.8}]}, False),                           # wides in over 6
    ({"powerplays": [{"to": 4.6}]}, True),                            # 5-over powerplay
    ({"powerplays": [{"to": 5.6}], "target": {"overs": 13}}, True),   # shortened chase
    ({"powerplays": [{"to": 5.6}], "target": {"overs": 20}}, False),
])
def test_shortened_innings(innings, expected):
    assert is_shortened(innings) is expected


@pytest.mark.parametrize("outcome, expected", [
    ({"winner": "A"}, False), ({"winner": "A", "method": "D/L"}, True),
    ({"result": "no result"}, True)])
def test_interrupted_match(outcome, expected):
    assert parse(ball(), outcome=outcome)["match"]["is_interrupted"] is expected
