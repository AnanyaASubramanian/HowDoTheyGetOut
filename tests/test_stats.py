"""The shrinkage should behave the way the methodology section says it does."""
import numpy as np
import pytest

from pipeline.headline import NOTHING, league_summary, write_headline
from pipeline.stats import RateModel, ShareModel, is_unusual

rng = np.random.default_rng(0)
TOTAL, SHARE = np.full(150, 100), np.full(150, 0.3)
SIMILAR = ShareModel(rng.binomial(100, 0.3, 150), TOTAL, SHARE)                     # batters alike
VARIED = ShareModel(rng.binomial(100, rng.beta(6, 14, 150)), TOTAL, SHARE)          # batters differ


def test_small_samples_are_pulled_closer_to_average():
    # Both were out this way twice as often as expected (60% against 30%).
    index, low, high = VARIED.estimate([6, 120], [10, 200], [0.3, 0.3])
    assert 1 < index[0] < index[1] < 2
    assert high[0] - low[0] > high[1] - low[1]
    assert not is_unusual(low, high)[0] and is_unusual(low, high)[1]


def test_shrinkage_is_heavier_when_batters_are_alike():
    assert SIMILAR.typical_strength > VARIED.typical_strength
    alike, varied = (m.estimate([45], [100], [0.3])[0][0] for m in (SIMILAR, VARIED))
    assert 1 < alike < varied < 1.5


def test_an_average_record_gives_one():
    index, low, high = VARIED.estimate([30], [100], [0.3])
    assert index[0] == pytest.approx(1) and low[0] < 1 < high[0]
    index, low, high = RateModel(rng.poisson(20, 150), np.full(150, 20)).estimate([20], [20])
    assert index[0] == pytest.approx(1) and low[0] < 1 < high[0]


def test_interval_holds_95_percent():
    """Simulate batters whose true share is known and count how often we capture it."""
    truth = rng.beta(6, 14, 3000)
    outs, total, share = rng.binomial(80, truth), np.full(3000, 80), np.full(3000, 0.3)
    _, low, high = ShareModel(outs, total, share).estimate(outs, total, share)
    assert np.mean((low < truth / 0.3) & (truth / 0.3 < high)) == pytest.approx(0.95, abs=0.015)


def row(category, index, low, high):
    return {"panel": "how", "category": category, "outs": 30, "panel_outs": 100,
            "expected_share": 0.2, "index": index, "low": low, "high": high,
            "unusual": bool(is_unusual(low, high))}


def test_headline_uses_the_strongest_supported_weakness():
    text = write_headline([row("caught", 1.2, 1.05, 1.4), row("bowled", 1.5, 1.1, 2.0),
                           row("stumped", 3.0, 0.9, 6.0)])   # bigger, but not supported
    assert text.startswith("He is bowled more often than usual: 30 of his 100 dismissals")


def test_headline_never_invents_a_weakness():
    assert write_headline([row("caught", 1.3, 0.9, 1.8)]) == NOTHING
    assert write_headline([row("run out", 0.5, 0.3, 0.8)]).startswith(NOTHING)


def phase(category, low, high):
    return {"category": category, "league_low": low, "league_high": high}


@pytest.mark.parametrize("intervals, expected", [
    ([(.5, .9), (.5, .8), (.6, .9)], "he gets out less often in every phase."),
    ([(.5, .9), (.8, 1.2), (1.1, 1.5)],
     "he gets out less often in the powerplay but more often at the death, "
     "with no clear difference in the middle overs."),
    ([(.8, 1.2)] * 3, "his dismissal rate is not clearly different in any phase."),
])
def test_league_summary(intervals, expected):
    rows = [phase(c, *i) for c, i in zip(("powerplay", "middle", "death"), intervals)]
    assert league_summary(rows) == "Against the league average, " + expected
