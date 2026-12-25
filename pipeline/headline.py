"""Write the one-sentence headline from the strongest supported finding."""
NOTHING = "No clear weakness in this data."

# panel, category -> how it reads after "He is ..."
PHRASES = {
    ("how", "caught"): "caught",
    ("how", "bowled"): "bowled",
    ("how", "lbw"): "out lbw",
    ("how", "run out"): "run out",
    ("how", "stumped"): "stumped",
    ("how", "caught and bowled"): "caught and bowled",
    ("when", "powerplay"): "out in the powerplay",
    ("when", "middle"): "out in the middle overs",
    ("when", "death"): "out at the death",
    ("who", "pace"): "out to pace",
    ("who", "off spin"): "out to off spin",
    ("who", "leg spin"): "out to leg spin",
    ("who", "left-arm orthodox"): "out to left-arm orthodox spin",
    ("who", "left-arm wrist spin"): "out to left-arm wrist spin",
    ("far", "1-10"): "out in his first 10 balls",
    ("far", "11-20"): "out between balls 11 and 20",
    ("far", "21-30"): "out between balls 21 and 30",
    ("far", "31+"): "out after his 30th ball",
}


def describe(row):
    direction = "more" if row["index"] > 1 else "less"
    typical = row["panel_outs"] * row["expected_share"]
    credited = " bowler-credited" if row["panel"] == "who" else ""
    return (f"{PHRASES[row['panel'], row['category']]} {direction} often than usual: "
            f"{row['outs']} of his {row['panel_outs']}{credited} dismissals, "
            f"where about {typical:.0f} would be typical.")


def write_headline(rows):
    """`rows` are dicts. The strongest finding is the one whose interval is furthest from 1."""
    unusual = [r for r in rows if r["unusual"]]
    weaknesses = [r for r in unusual if r["index"] > 1]
    if weaknesses:
        return "He is " + describe(max(weaknesses, key=lambda r: r["low"]))
    if unusual:   # only things he does better than usual
        return f"{NOTHING} But he is {describe(min(unusual, key=lambda r: r['high']))}"
    return NOTHING


def league_summary(when_rows):
    """How his dismissal rate compares with the whole league, phase by phase."""
    def places(rows):
        if len(rows) == len(when_rows):
            return "in every phase"
        return " and ".join(PHRASES["when", r["category"]].removeprefix("out ") for r in rows)

    lower = [r for r in when_rows if r["league_high"] < 1]
    higher = [r for r in when_rows if r["league_low"] > 1]
    unclear = [r for r in when_rows if r not in lower and r not in higher]

    start = "Against the league average, "
    if not lower and not higher:
        return start + "his dismissal rate is not clearly different in any phase."
    clauses = [f"{word} often {places(rows)}"
               for word, rows in (("less", lower), ("more", higher)) if rows]
    ending = f", with no clear difference {places(unclear)}" if unclear else ""
    return f"{start}he gets out {' but '.join(clauses)}{ending}."
