"""Turn one Cricsheet match (already loaded from JSON) into flat rows.

Every cricket rule lives in this file, so it can be tested without a database.
"""
from collections import Counter

FULL_INNINGS_OVERS = 20
FULL_POWERPLAY_OVERS = 6
EXTRAS = ("wides", "noballs", "byes", "legbyes", "penalty")

# A list of what IS credited, so an unfamiliar kind is never credited by accident.
CREDITED_TO_BOWLER = {
    "caught", "bowled", "lbw", "stumped", "caught and bowled", "hit wicket",
}
NOT_DISMISSALS = {"retired hurt", "retired not out", "retired out"}


def phase_of(over):
    """Phase for an over numbered 1-20."""
    if over <= 6:
        return "powerplay"
    if over <= 15:
        return "middle"
    return "death"


def is_shortened(innings):
    """True if the innings was cut below 20 overs or its powerplay below 6.

    Cricsheet's match-level `overs` field says 20 even for a 5-over game, so we use
    the chasing side's target overs and the powerplay length instead.
    """
    target_overs = innings.get("target", {}).get("overs", FULL_INNINGS_OVERS)
    if target_overs < FULL_INNINGS_OVERS:
        return True
    # A powerplay ending at 5.6 ends in the over numbered 5, i.e. the sixth over.
    return any(int(p["to"]) + 1 < FULL_POWERPLAY_OVERS
               for p in innings.get("powerplays", []))


def parse_match(match_id, data, match_format="IPL"):
    """Return {"match": row, "players": {id: name}, "deliveries": [...], "dismissals": [...]}."""
    info = data["info"]
    ids = info["registry"]["people"]
    season = int(info["dates"][0][:4])
    # Super overs are a tie-breaker, not part of the match's batting figures.
    innings_list = [i for i in data["innings"] if not i.get("super_over")]

    deliveries, dismissals = [], []
    for number, innings in enumerate(innings_list, start=1):
        balls, wickets = parse_innings(match_id, season, number, innings, ids)
        deliveries += balls
        dismissals += wickets

    outcome = info["outcome"]
    names = {name for squad in info["players"].values() for name in squad}
    match = {
        "match_id": match_id,
        "format": match_format,
        "date": info["dates"][0],
        "season": season,
        "venue": info.get("venue"),
        "team1": info["teams"][0],
        "team2": info["teams"][1],
        "winner": outcome.get("winner"),
        "result": outcome.get("result", "win"),
        "method": outcome.get("method"),
        "is_interrupted": (
            "method" in outcome
            or outcome.get("result") == "no result"
            or any(is_shortened(i) for i in innings_list)
        ),
    }
    return {
        "match": match,
        "players": {ids[name]: name for name in names},
        "deliveries": deliveries,
        "dismissals": dismissals,
    }


def parse_innings(match_id, season, number, innings, ids):
    deliveries, dismissals = [], []
    balls_faced = Counter()   # player ID -> balls faced so far in this innings
    shortened = is_shortened(innings)
    ball_seq = 0

    for over_data in innings.get("overs", []):
        over = over_data["over"] + 1   # Cricsheet counts overs from 0
        for ball_in_over, ball in enumerate(over_data["deliveries"], start=1):
            ball_seq += 1
            extras = ball.get("extras", {})
            batter = ids[ball["batter"]]
            bowler = ids[ball["bowler"]]

            # A wide is not a ball faced. A no-ball is.
            is_ball_faced = "wides" not in extras
            balls_faced[batter] += is_ball_faced

            key = {"match_id": match_id, "innings": number, "ball_seq": ball_seq}
            deliveries.append({
                **key,
                "season": season,
                "over": over,
                "ball_in_over": ball_in_over,
                "phase": phase_of(over),
                "is_shortened_innings": shortened,
                "batter_id": batter,
                "non_striker_id": ids[ball["non_striker"]],
                "bowler_id": bowler,
                "batter_runs": ball["runs"]["batter"],
                **{kind: extras.get(kind, 0) for kind in EXTRAS},
                "total_runs": ball["runs"]["total"],
                "is_ball_faced": is_ball_faced,
                "batter_balls_faced": balls_faced[batter],
            })

            for wicket_no, wicket in enumerate(ball.get("wickets", []), start=1):
                # player_out, not the striker: a non-striker can be run out.
                player_out = ids[wicket["player_out"]]
                kind = wicket["kind"]
                dismissals.append({
                    **key,
                    "wicket_no": wicket_no,
                    "player_out_id": player_out,
                    "kind": kind,
                    "bowler_id": bowler if kind in CREDITED_TO_BOWLER else None,
                    "phase": phase_of(over),
                    "balls_faced": balls_faced[player_out],
                    "is_dismissal": kind not in NOT_DISMISSALS,
                })
    return deliveries, dismissals
