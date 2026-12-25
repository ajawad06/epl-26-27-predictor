"""Step 1: load, clean and merge the two datasets.

Run with: python -m src.data_pipeline

football-data.co.uk gives one row per match (results, shots, odds).
Transfermarkt gives player market values, which we turn into a squad
value for each club. Each match gets the squad values that were known
on or before its kick-off date.
"""
import json

import numpy as np
import pandas as pd

from src import config
from src.team_names import harmonize, transfermarkt_names

CORE_SQUAD = 15           # squad value = average of the 15 most valuable players
VALUE_MAX_AGE_DAYS = 365  # skip valuations older than a year


# Dataset A: football-data.co.uk
def load_football_data() -> pd.DataFrame:
    frames = []
    for season in range(config.FIRST_SEASON, config.CURRENT_SEASON + 1):
        path = config.RAW_DIR / f"E0_{config.fd_code(season)}.csv"
        df = pd.read_csv(path, encoding="latin-1", on_bad_lines="skip")
        df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])  # drop empty rows

        # If Bet365 odds are missing, use the market average instead
        for side in "HDA":
            for alt in (f"Avg{side}", f"BbAv{side}", f"BW{side}"):
                if alt in df:
                    df[f"B365{side}"] = df[f"B365{side}"].fillna(df[alt])

        frames.append(pd.DataFrame({
            "season": season,
            "date": pd.to_datetime(df["Date"], dayfirst=True, format="mixed"),
            "home": df["HomeTeam"].map(harmonize),
            "away": df["AwayTeam"].map(harmonize),
            "home_goals": df["FTHG"].astype(int),
            "away_goals": df["FTAG"].astype(int),
            "result": df["FTR"],                            # H, D or A (the target)
            "home_shots": df["HS"], "away_shots": df["AS"],
            "home_sot": df["HST"], "away_sot": df["AST"],   # shots on target
            "odds_home": df["B365H"], "odds_draw": df["B365D"], "odds_away": df["B365A"],
        }))
    matches = pd.concat(frames, ignore_index=True)

    # Turn odds into probabilities. These are only a benchmark, not a feature,
    # because odds for games months away do not exist yet.
    inv = 1 / matches[["odds_home", "odds_draw", "odds_away"]]
    probs = inv.div(inv.sum(axis=1), axis=0)
    matches[["book_pH", "book_pD", "book_pA"]] = probs.to_numpy()

    return matches.sort_values(["date", "home"]).reset_index(drop=True)


# Dataset B: Transfermarkt squad values
def build_squad_values() -> pd.DataFrame:
    """Squad value of every club on the 1st of every month."""
    pv = pd.read_csv(config.RAW_DIR / "tm_player_valuations.csv.gz", parse_dates=["date"])
    pv = pv.sort_values("date")
    tm_to_canonical = transfermarkt_names()

    snapshots = pd.date_range(f"{config.FIRST_SEASON}-07-01",
                              f"{config.CURRENT_SEASON + 1}-06-01", freq="MS")
    rows = []
    for snap in snapshots:
        # Latest valuation of each player up to this date, with the club
        # he was at on that date
        recent = pv[(pv["date"] <= snap) &
                    (pv["date"] > snap - pd.Timedelta(days=VALUE_MAX_AGE_DAYS))]
        latest = recent.drop_duplicates("player_id", keep="last")
        latest = latest[latest["current_club_name"].isin(tm_to_canonical)]
        latest = latest.assign(team=latest["current_club_name"].map(tm_to_canonical))

        for team, grp in latest.groupby("team"):
            top = grp["market_value_in_eur"].nlargest(CORE_SQUAD)
            rows.append({"snapshot": snap, "team": team,
                         "squad_value_eur": top.mean(), "n_players": len(grp)})
    return pd.DataFrame(rows)


def add_relative_value(squad: pd.DataFrame, season_teams: dict) -> pd.DataFrame:
    """Compare each squad with the league average of the same season.

    Prices rise every year, so we use log(value) minus the league average.
    0 means an average squad, positive means richer than average.
    """
    squad = squad.copy()
    squad["log_value"] = np.log(squad["squad_value_eur"])
    out = []
    for season, teams in season_teams.items():
        in_window = squad["snapshot"].between(pd.Timestamp(f"{season}-07-01"),
                                              pd.Timestamp(f"{season + 1}-06-01"))
        part = squad[in_window & squad["team"].isin(teams)].copy()
        league_mean = part.groupby("snapshot")["log_value"].transform("mean")
        part["rel_value"] = part["log_value"] - league_mean
        part["season"] = season
        out.append(part)
    return pd.concat(out, ignore_index=True)


# Games of the current season still to play
def load_remaining_fixtures(played: pd.DataFrame) -> pd.DataFrame:
    """Fixtures of this season that have no result yet."""
    path = config.RAW_DIR / f"fixtures_{config.CURRENT_SEASON}.json"
    fx = pd.DataFrame(json.loads(path.read_text(encoding="utf-8")))
    fx = pd.DataFrame({
        "season": config.CURRENT_SEASON,
        "date": pd.to_datetime(fx["DateUtc"]).dt.tz_localize(None).dt.normalize(),
        "home": fx["HomeTeam"].map(harmonize),
        "away": fx["AwayTeam"].map(harmonize),
    })
    done = set(zip(played["home"], played["away"]))
    remaining = fx[[(h, a) not in done for h, a in zip(fx["home"], fx["away"])]]
    assert len(fx) == 380, "a full season has 380 fixtures"
    return remaining.sort_values("date").reset_index(drop=True)


# Merge
def attach_squad_values(games: pd.DataFrame, squad: pd.DataFrame,
                        as_of: pd.Series | None = None) -> pd.DataFrame:
    """Give each game the home and away squad value from the latest
    snapshot on or before its date (or on or before `as_of` if given)."""
    games = games.copy()
    games["_asof"] = games["date"] if as_of is None else as_of
    games["_row"] = np.arange(len(games))
    sv = squad[["snapshot", "team", "season", "rel_value"]].sort_values("snapshot")
    for side in ("home", "away"):
        left = games[["_row", "_asof", "season", side]].sort_values("_asof")
        merged = pd.merge_asof(left, sv, left_on="_asof", right_on="snapshot",
                               left_by=["season", side], right_by=["season", "team"],
                               direction="backward")
        games[f"{side}_value"] = merged.set_index("_row")["rel_value"].reindex(games["_row"]).to_numpy()
    return games.drop(columns=["_asof", "_row"])


def season_team_lists(matches: pd.DataFrame, remaining: pd.DataFrame) -> dict:
    """The 20 clubs in each season."""
    allgames = pd.concat([matches, remaining])
    return {s: sorted(set(g["home"])) for s, g in allgames.groupby("season")}


def main() -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading football-data.co.uk ...")
    matches = load_football_data()
    current = matches[matches["season"] == config.CURRENT_SEASON]
    remaining = load_remaining_fixtures(current)
    teams = season_team_lists(matches, remaining)
    assert all(len(t) == 20 for t in teams.values()), "every season has 20 clubs"
    print(f"  {len(matches)} played matches, {len(remaining)} fixtures still to play")

    print("Building Transfermarkt squad values (monthly snapshots) ...")
    squad = add_relative_value(build_squad_values(), teams)
    squad.to_csv(config.PROCESSED_DIR / "squad_values.csv", index=False)

    print("Merging ...")
    matches = attach_squad_values(matches, squad)
    matches.to_csv(config.PROCESSED_DIR / "matches_merged.csv", index=False)
    remaining.to_csv(config.PROCESSED_DIR / "fixtures_remaining.csv", index=False)

    # Check how many matches got a squad value
    has_value = matches[["home_value", "away_value"]].notna().all(axis=1)
    report = has_value.groupby(matches["season"]).mean().rename("share_with_squad_value")
    print(report.map("{:.0%}".format).to_string())
    print(f"Saved to {config.PROCESSED_DIR}")


if __name__ == "__main__":
    main()
