"""Check the exported files for every batter.  Run python -m pipeline.export first."""
import json
from pathlib import Path

import pytest

FILES = sorted(Path("docs/data/batters").glob("*.json"))
pytestmark = pytest.mark.skipif(not FILES, reason="nothing exported")


@pytest.fixture(scope="module")
def batters():
    return [json.loads(f.read_text()) for f in FILES]


def test_only_batters_with_30_dismissals_have_a_page(batters):
    players = json.loads(Path("docs/data/players.json").read_text())
    expected = {p["id"] for p in players if p["dismissals"] >= 30}
    assert {b["id"] for b in batters} == expected == {p["id"] for p in players if p["has_page"]}


def test_every_batters_kinds_and_stages_add_up(batters):
    for b in batters:
        for panel in ("how", "far"):
            assert sum(r["outs"] for r in b["panels"][panel]) == b["dismissals"], b["name"]


def test_estimates_are_consistent(batters):
    for b in batters:
        for rows in b["panels"].values():
            for r in rows:
                assert r["low"] <= r["index"] <= r["high"]
                assert r["league_low"] <= r["league_index"] <= r["league_high"]
                if r["unusual"]:
                    assert r["low"] >= 1 or r["high"] <= 1


def test_headline_only_claims_a_weakness_when_one_is_supported(batters):
    for b in batters:
        weak = any(r["unusual"] and r["index"] > 1 for p in b["panels"].values() for r in p)
        assert b["headline"].startswith("No clear weakness") != weak, b["name"]
