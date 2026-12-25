-- One row per match. `format` is always 'IPL' for now; T20I/ODI/Test can be added later.
CREATE TABLE matches (
    match_id        VARCHAR PRIMARY KEY,   -- the Cricsheet file name
    format          VARCHAR NOT NULL,
    date            DATE    NOT NULL,
    season          INTEGER NOT NULL,      -- year of the first day of the match
    venue           VARCHAR,
    team1           VARCHAR NOT NULL,
    team2           VARCHAR NOT NULL,
    winner          VARCHAR,               -- NULL for ties and no results
    result          VARCHAR NOT NULL,      -- 'win', 'tie' or 'no result'
    method          VARCHAR,               -- 'D/L' when the target was recalculated
    is_interrupted  BOOLEAN NOT NULL       -- shortened, recalculated or abandoned
);

CREATE TABLE players (
    player_id  VARCHAR PRIMARY KEY,        -- Cricsheet registry ID
    name       VARCHAR NOT NULL,           -- most recent name used
    all_names  VARCHAR NOT NULL            -- every spelling seen, separated by ' | '
);

CREATE TABLE bowler_styles (
    bowler_id  VARCHAR PRIMARY KEY REFERENCES players (player_id),
    name       VARCHAR NOT NULL,
    arm        VARCHAR NOT NULL CHECK (arm IN ('right', 'left', 'unknown')),
    type       VARCHAR NOT NULL CHECK (type IN (
                   'pace', 'off spin', 'leg spin',
                   'left-arm orthodox', 'left-arm wrist spin', 'unknown')),
    source     VARCHAR
);

-- One row per ball bowled, super overs excluded.
CREATE TABLE deliveries (
    match_id              VARCHAR  NOT NULL REFERENCES matches (match_id),
    innings               INTEGER  NOT NULL,
    ball_seq              INTEGER  NOT NULL,   -- 1, 2, 3... through the innings
    season                INTEGER  NOT NULL,
    over                  INTEGER  NOT NULL,   -- 1-20 (Cricsheet uses 0-19)
    ball_in_over          INTEGER  NOT NULL,   -- counts wides and no-balls too
    phase                 VARCHAR  NOT NULL CHECK (phase IN ('powerplay', 'middle', 'death')),
    is_shortened_innings  BOOLEAN  NOT NULL,
    batter_id             VARCHAR  NOT NULL REFERENCES players (player_id),
    non_striker_id        VARCHAR  NOT NULL REFERENCES players (player_id),
    bowler_id             VARCHAR  NOT NULL REFERENCES players (player_id),
    batter_runs           INTEGER  NOT NULL,
    wides                 INTEGER  NOT NULL,
    noballs               INTEGER  NOT NULL,
    byes                  INTEGER  NOT NULL,
    legbyes               INTEGER  NOT NULL,
    penalty               INTEGER  NOT NULL,
    total_runs            INTEGER  NOT NULL,
    is_ball_faced         BOOLEAN  NOT NULL,   -- false only for wides
    batter_balls_faced    INTEGER  NOT NULL,   -- in this innings, including this ball
    PRIMARY KEY (match_id, innings, ball_seq)
);

-- One row per wicket entry. Retirements are kept but have is_dismissal = false.
CREATE TABLE dismissals (
    match_id       VARCHAR  NOT NULL,
    innings        INTEGER  NOT NULL,
    ball_seq       INTEGER  NOT NULL,
    wicket_no      INTEGER  NOT NULL,          -- 1, or 2+ if one ball has several
    player_out_id  VARCHAR  NOT NULL REFERENCES players (player_id),
    kind           VARCHAR  NOT NULL,
    bowler_id      VARCHAR  REFERENCES players (player_id),  -- NULL if not credited
    phase          VARCHAR  NOT NULL,
    balls_faced    INTEGER  NOT NULL,          -- by the player who is out
    is_dismissal   BOOLEAN  NOT NULL,
    PRIMARY KEY (match_id, innings, ball_seq, wicket_no),
    FOREIGN KEY (match_id, innings, ball_seq)
        REFERENCES deliveries (match_id, innings, ball_seq)
);
