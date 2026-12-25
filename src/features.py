"""Step 2: build pre-match features and split the data by season.

Run with: python -m src.features

We go through the matches in date order. For each match we first read
the features, then update the ratings with the result. This way a match
never uses information from its own result or later games.
"""
from collections import deque

import numpy as np
import pandas as pd

from src import config
from src.data_pipeline import attach_squad_values

# Elo settings
ELO_START = 1500        # rating every team starts with
ELO_K = 20              # how fast ratings change
ELO_HOME_ADV = 60       # extra Elo points for playing at home
ELO_CARRY_OVER = 0.85   # each summer ratings move 15% back towards 1500
FORM_WINDOW = 5         # form is measured over the last 5 games

FEATURES = [
    "home_elo", "away_elo", "elo_diff",
    "home_value", "away_value", "value_diff",   # squad value from Transfermarkt
    "home_form_pts", "away_form_pts",           # points per game
    "home_form_gf", "away_form_gf",             # goals scored
    "home_form_ga", "away_form_ga",             # goals conceded
    "home_form_sot", "away_form_sot",           # shots on target
    "home_form_sota", "away_form_sota",         # shots on target conceded
    "home_venue_pts", "away_venue_pts",         # points in last 5 home (or away) games
    "home_promoted", "away_promoted",           # 1 if the team was just promoted
]
TARGET = "result"
CLASSES = ["H", "D", "A"]


class TeamTracker:
    """Keeps each team's Elo rating and recent form up to date."""

    def __init__(self):
        self.elo = {}
        self.form = {}          # last 5 games per team: (pts, gf, ga, sot, sot against)
        self.venue_pts = {}     # last 5 home or away points per team
        self.promoted = set()
        self.season_teams = set()

    # New season
    def start_season(self, teams):
        teams = set(teams)
        if not self.season_teams:                 # first season: everyone starts at 1500
            self.elo = {t: ELO_START for t in teams}
        leaving = self.season_teams - teams
        arriving = teams - self.season_teams if self.season_teams else set()

        # Promoted teams get the average rating of the relegated teams
        if leaving:
            entry_elo = np.mean([self.elo[t] for t in leaving])
            for t in arriving:
                self.elo[t] = entry_elo
        # Move all ratings a little back towards the average
        for t in teams:
            self.elo[t] = ELO_START + ELO_CARRY_OVER * (self.elo[t] - ELO_START)

        # Promoted teams start with no form
        for t in arriving:
            self.form[t] = deque(maxlen=FORM_WINDOW)
            self.venue_pts[(t, "home")] = deque(maxlen=FORM_WINDOW)
            self.venue_pts[(t, "away")] = deque(maxlen=FORM_WINDOW)
        self.promoted = arriving
        self.season_teams = teams

    # Read features
    def _form(self, team):
        games = self.form.get(team)
        if not games:
            return [np.nan] * 5       # no games yet
        return list(np.mean(games, axis=0))

    def _venue(self, team, venue):
        pts = self.venue_pts.get((team, venue))
        return float(np.mean(pts)) if pts else np.nan

    def features(self, home, away) -> dict:
        h_pts, h_gf, h_ga, h_sot, h_sota = self._form(home)
        a_pts, a_gf, a_ga, a_sot, a_sota = self._form(away)
        return {
            "home_elo": self.elo[home], "away_elo": self.elo[away],
            "elo_diff": self.elo[home] - self.elo[away],
            "home_form_pts": h_pts, "away_form_pts": a_pts,
            "home_form_gf": h_gf, "away_form_gf": a_gf,
            "home_form_ga": h_ga, "away_form_ga": a_ga,
            "home_form_sot": h_sot, "away_form_sot": a_sot,
            "home_form_sota": h_sota, "away_form_sota": a_sota,
            "home_venue_pts": self._venue(home, "home"),
            "away_venue_pts": self._venue(away, "away"),
            "home_promoted": int(home in self.promoted),
            "away_promoted": int(away in self.promoted),
        }

    # Update after a match
    def update(self, m):
        """Update ratings and form with the result of one match."""
        home, away, hg, ag = m.home, m.away, m.home_goals, m.away_goals

        # Elo: compare the expected result with the real one.
        # Bigger wins move the ratings more.
        expected_home = 1 / (1 + 10 ** ((self.elo[away] - self.elo[home] - ELO_HOME_ADV) / 400))
        actual_home = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
        margin = abs(hg - ag)
        mult = 1 if margin <= 1 else 1.5 if margin == 2 else (11 + margin) / 8
        change = ELO_K * mult * (actual_home - expected_home)
        self.elo[home] += change
        self.elo[away] -= change

        # Form
        h_pts = 3 if hg > ag else 1 if hg == ag else 0
        a_pts = 3 if ag > hg else 1 if hg == ag else 0
        for team, pts, gf, ga, sf, sa in ((home, h_pts, hg, ag, m.home_sot, m.away_sot),
                                          (away, a_pts, ag, hg, m.away_sot, m.home_sot)):
            self.form.setdefault(team, deque(maxlen=FORM_WINDOW)).append((pts, gf, ga, sf, sa))
        self.venue_pts.setdefault((home, "home"), deque(maxlen=FORM_WINDOW)).append(h_pts)
        self.venue_pts.setdefault((away, "away"), deque(maxlen=FORM_WINDOW)).append(a_pts)


def run_tracker(matches, season_teams, cutoff=None):
    """Go through the matches in date order, stopping at `cutoff` if given.

    Returns the features of every match seen, and the tracker as it is at the end.
    """
    tracker, rows, season = TeamTracker(), [], None
    for m in matches.itertuples(index=False):
        if cutoff is not None and m.date >= cutoff:
            break
        if m.season != season:
            season = m.season
            tracker.start_season(season_teams[season])
        rows.append(tracker.features(m.home, m.away))   # read features first
        tracker.update(m)                               # then learn the result
    if cutoff is not None:
        # If the cutoff is in the summer, start the new season
        target_season = season_of(cutoff)
        if target_season != season:
            tracker.start_season(season_teams[target_season])
    return pd.DataFrame(rows, index=matches.index[:len(rows)]), tracker


def season_of(date):
    """Season a date belongs to (seasons run from July to June)."""
    return date.year if date.month >= 7 else date.year - 1


def add_diffs(df):
    df["value_diff"] = df["home_value"] - df["away_value"]
    return df


def build_feature_table(matches, season_teams):
    """Features for every played match."""
    feats, _ = run_tracker(matches, season_teams)
    table = pd.concat([matches, feats], axis=1)
    return add_diffs(table)


def fixtures_features(fixtures, matches, season_teams, squad, cutoff):
    """Features for games not played yet, using what was known at `cutoff`."""
    _, tracker = run_tracker(matches, season_teams, cutoff=cutoff)
    feats = pd.DataFrame([tracker.features(h, a) for h, a in zip(fixtures["home"], fixtures["away"])],
                         index=fixtures.index)
    fx = attach_squad_values(fixtures, squad, as_of=pd.Series(cutoff, index=fixtures.index))
    return add_diffs(pd.concat([fx, feats], axis=1))


def time_split(table):
    """Split by whole seasons: older seasons train, newer seasons test."""
    train = table[table["season"].isin(config.TRAIN_SEASONS)]
    val = table[table["season"].isin(config.VAL_SEASONS)]
    test = table[table["season"].isin(config.TEST_SEASONS)]
    return train, val, test


def load_inputs():
    """Load the files made by step 1."""
    p = config.PROCESSED_DIR
    matches = pd.read_csv(p / "matches_merged.csv", parse_dates=["date"])
    remaining = pd.read_csv(p / "fixtures_remaining.csv", parse_dates=["date"])
    squad = pd.read_csv(p / "squad_values.csv", parse_dates=["snapshot"])
    allgames = pd.concat([matches, remaining])
    season_teams = {s: sorted(set(g["home"])) for s, g in allgames.groupby("season")}
    return matches, remaining, squad, season_teams


def main():
    matches, _, _, season_teams = load_inputs()
    table = build_feature_table(matches, season_teams)
    table.to_csv(config.PROCESSED_DIR / "features.csv", index=False)

    train, val, test = time_split(table)
    for name, part in (("train", train), ("val", val), ("test", test)):
        seasons = sorted(part["season"].unique())
        print(f"{name:5s} {len(part):5d} matches  "
              f"{config.season_label(seasons[0])} .. {config.season_label(seasons[-1])}  "
              f"H/D/A = {part[TARGET].value_counts(normalize=True).reindex(CLASSES).round(2).tolist()}")
    print(f"{len(FEATURES)} features: {', '.join(FEATURES)}")


if __name__ == "__main__":
    main()
