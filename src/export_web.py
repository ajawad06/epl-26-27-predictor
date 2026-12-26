"""Step 5: export the results as JSON files for the React website (web/).

Run with: python -m src.export_web

The website has no Python backend. Everything it needs is written here
into web/public/data/, and the browser runs its own Monte Carlo using
the match probabilities from our chosen model.
"""
import json

import pandas as pd

from src import config
from src.features import (FEATURES, TARGET, TeamTracker, build_feature_table,
                          fixtures_features, load_inputs)
from src.simulate_season import forecast, league_table
from src.team_names import harmonize, transfermarkt_names
from src.train_models import encode, fit_final

OUT_DIR = config.ROOT / "web" / "public" / "data"
SEASON = config.CURRENT_SEASON

# Three letter codes shown on small screens and in charts
SHORT = {
    "Arsenal": "ARS", "Aston Villa": "AVL", "Bournemouth": "BOU", "Brentford": "BRE",
    "Brighton": "BHA", "Chelsea": "CHE", "Coventry": "COV", "Crystal Palace": "CRY",
    "Everton": "EVE", "Fulham": "FUL", "Hull": "HUL", "Ipswich": "IPS", "Leeds": "LEE",
    "Liverpool": "LIV", "Man City": "MCI", "Man United": "MUN", "Newcastle": "NEW",
    "Nott'm Forest": "NFO", "Sunderland": "SUN", "Tottenham": "TOT",
}


def r(x, n=4):
    """Round for JSON, turning NaN into None."""
    return None if x is None or pd.isna(x) else round(float(x), n)


def write(name, data):
    path = OUT_DIR / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  wrote {path.relative_to(config.ROOT)}  ({path.stat().st_size / 1e3:.0f} KB)")


# Fixture list details (matchweek, kick-off, stadium)
def fixture_details():
    raw = json.loads((config.RAW_DIR / f"fixtures_{SEASON}.json").read_text(encoding="utf-8"))
    return {(harmonize(f["HomeTeam"]), harmonize(f["AwayTeam"])):
            {"round": f["RoundNumber"], "kickoff": f["DateUtc"], "stadium": f["Location"]}
            for f in raw}


# Elo through the current season
def elo_history(matches, season_teams):
    """Each team's Elo before the season and after every game this season."""
    tracker, season = TeamTracker(), None
    history = {}
    for m in matches.itertuples(index=False):
        if m.season != season:
            season = m.season
            tracker.start_season(season_teams[season])
            if season == SEASON:
                start = (m.date - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                history = {t: [[start, r(tracker.elo[t], 1)]] for t in season_teams[SEASON]}
        tracker.update(m)
        if season == SEASON:
            for t in (m.home, m.away):
                history[t].append([m.date.strftime("%Y-%m-%d"), r(tracker.elo[t], 1)])
    return history, tracker


# Names engraved on the trophy on the home page
def past_champions(matches, season_teams, n=14):
    """Winner of each of the last n finished seasons, worked out from the results."""
    out = []
    for season in range(SEASON - n, SEASON):
        table = league_table(matches[matches["season"] == season], season_teams[season])
        out.append({"season": config.season_label(season), "team": table.index[0]})
    return out


# Numbers behind the about page
def about(matches, teams, model_name, trained_on):
    """Match counts, test scores, and who played in every game of every season."""
    # Two letters per game, home then away: "a" is the first club in teams, "." is a club not in the league now
    letter = {t: chr(ord("a") + i) for i, t in enumerate(teams)}
    rows = []
    for season, games in matches.sort_values("date").groupby("season", sort=True):
        rows.append({"season": config.season_label(season),
                     "games": "".join(letter.get(h, ".") + letter.get(a, ".")
                                      for h, a in zip(games["home"], games["away"]))})

    scores = pd.read_csv(config.RESULTS_DIR / "model_comparison.csv").set_index("model")["accuracy"]
    tests = pd.read_csv(config.RESULTS_DIR / "backtest_season_metrics.csv")
    late = tests[tests["model"].eq(model_name) & tests["forecast made"].ne("pre-season")]
    return {
        "seasons": rows,
        "matches": len(matches), "trained_on": trained_on, "features": len(FEATURES),
        "test_matches": int(matches["season"].isin(config.TEST_SEASONS).sum()),
        "test_seasons": [config.season_label(s) for s in config.TEST_SEASONS],
        # Always guessing the most common result, which is a home win
        "accuracy": {"guess": r(scores["Baseline: base rates"]), "model": r(scores[model_name]),
                     "bookmaker": r(scores["Benchmark: Bet365 odds"])},
        "season_test": {"seasons": len(late), "champions": int(late["champion_correct"].astype(bool).sum()),
                        "top4": int(late["top4_hits"].sum()),
                        "relegated": int(late["relegation_hits"].sum())},
    }


# Players for the squads page
def squad_players(cutoff):
    """Latest market value of every player at each club, as of the cutoff."""
    pv = pd.read_csv(config.RAW_DIR / "tm_player_valuations.csv.gz", parse_dates=["date"])
    pv = pv[(pv["date"] <= cutoff) & (pv["date"] > cutoff - pd.Timedelta(days=365))]
    latest = pv.sort_values("date").drop_duplicates("player_id", keep="last")
    names = transfermarkt_names()
    latest = latest[latest["current_club_name"].isin(names)]
    latest = latest.assign(team=latest["current_club_name"].map(names))
    latest = latest[latest["team"].isin(SHORT)]

    players = pd.read_csv(config.RAW_DIR / "tm_players.csv.gz",
                          usecols=["player_id", "name", "position", "sub_position",
                                   "date_of_birth", "country_of_citizenship"],
                          parse_dates=["date_of_birth"])
    latest = latest.merge(players, on="player_id", how="left")
    latest["age"] = ((cutoff - latest["date_of_birth"]).dt.days / 365.25).astype("float")

    out = {}
    for team, grp in latest.groupby("team"):
        grp = grp.sort_values("market_value_in_eur", ascending=False)
        out[team] = [{
            "name": p.name, "position": p.position, "role": p.sub_position,
            "nation": p.country_of_citizenship, "age": None if pd.isna(p.age) else int(p.age),
            "value": r(p.market_value_in_eur / 1e6, 1), "valued_on": p.date.strftime("%Y-%m-%d"),
        } for p in grp.head(25).itertuples(index=False)]
    return out


def club_info():
    """Stadium and capacity from the Transfermarkt clubs file."""
    clubs = pd.read_csv(config.RAW_DIR / "tm_clubs.csv.gz")
    names = transfermarkt_names()
    clubs = clubs[clubs["name"].isin(names)].assign(team=lambda d: d["name"].map(names))
    clubs = clubs.sort_values("last_season").drop_duplicates("team", keep="last")
    return {c.team: {"stadium": c.stadium_name, "seats": None if pd.isna(c.stadium_seats) else int(c.stadium_seats)}
            for c in clubs.itertuples(index=False) if c.team in SHORT}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    matches, remaining, squad, season_teams = load_inputs()
    best = json.load(open(config.RESULTS_DIR / "best_params.json"))
    chosen = best["chosen_model"]
    teams = season_teams[SEASON]

    # Train the chosen model on every finished game, the same way as step 4
    print(f"Training {chosen} on all games since {config.season_label(config.TRAIN_START)} ...")
    table = build_feature_table(matches, season_teams)
    train = table[table["season"] >= config.TRAIN_START]
    model = fit_final(chosen, best["params"][chosen], train[FEATURES], encode(train[TARGET]))

    current = matches[matches["season"] == SEASON].sort_values("date")
    cutoff = current["date"].max() + pd.Timedelta(days=1)
    details = fixture_details()

    # 1. Forecast (same Monte Carlo as step 4)
    print("Simulating the rest of the season ...")
    summary, pos = forecast(model, SEASON, cutoff, matches, remaining, squad, season_teams)
    now = league_table(current, teams)

    # 2. Remaining fixtures with model probabilities
    X = fixtures_features(remaining, matches, season_teams, squad, cutoff)
    proba = model.predict_proba(X[FEATURES])
    fixtures = [{
        "home": f.home, "away": f.away, "date": f.date.strftime("%Y-%m-%d"),
        **details.get((f.home, f.away), {}),
        "p": [r(p[0]), r(p[1]), r(p[2])],
    } for f, p in zip(remaining.itertuples(index=False), proba)]

    played = [{
        "home": m.home, "away": m.away, "date": m.date.strftime("%Y-%m-%d"),
        "round": details.get((m.home, m.away), {}).get("round"),
        "hg": int(m.home_goals), "ag": int(m.away_goals),
    } for m in current.itertuples(index=False)]

    # 3. Team ratings right now
    history, tracker = elo_history(matches, season_teams)
    sv = squad[(squad["season"] == SEASON) & (squad["snapshot"] <= cutoff)]
    sv_now = sv.sort_values("snapshot").groupby("team").last()

    team_rows = []
    for t in teams:
        row = now.loc[t]
        form = list(tracker.form.get(t, []))
        team_rows.append({
            "name": t, "short": SHORT[t],
            "played": int(row["played"]), "points": int(row["points"]),
            "gd": int(row["gd"]), "gf": int(row["gf"]),
            "elo": r(tracker.elo[t], 1),
            "squad_value": r(sv_now.loc[t, "squad_value_eur"] / 1e6, 1),
            "rel_value": r(sv_now.loc[t, "rel_value"], 3),
            "promoted": t in tracker.promoted,
            "form": [int(g[0]) for g in form],          # points in each of the last 5 games
        })

    pos_rows = {t: [r(v) for v in pos.loc[t].to_numpy()] for t in pos.index}
    forecast_rows = [{
        "team": s.team, "pred_position": int(s.pred_position),
        "exp_points": r(s.exp_points, 2), "p10": int(s.points_p10), "p90": int(s.points_p90),
        "avg_position": r(s.avg_position, 2), "p_title": r(s.p_title),
        "p_top4": r(s.p_top4), "p_relegation": r(s.p_relegation),
        "positions": pos_rows[s.team],
    } for s in summary.itertuples(index=False)]

    write("season", {
        "season": config.season_label(SEASON),
        "data_up_to": (cutoff - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        "played_count": len(current), "remaining_count": len(remaining),
        "matchweek": int(max(p["round"] or 0 for p in played)),
        "model": chosen, "n_sims": config.N_SIMULATIONS,
        "teams": team_rows, "forecast": forecast_rows,
        "played": played, "fixtures": fixtures, "elo_history": history,
        "champions": past_champions(matches, season_teams),
        "about": about(matches, teams, chosen, len(train)),
    })

    # 4. Predictor: every possible home and away pairing
    print("Predicting every pairing for the predictor page ...")
    pairs = pd.DataFrame([(SEASON, cutoff, h, a) for h in teams for a in teams if h != a],
                         columns=["season", "date", "home", "away"])
    Xp = fixtures_features(pairs, matches, season_teams, squad, cutoff)
    pp = model.predict_proba(Xp[FEATURES])
    shown = ["elo", "value", "form_pts", "form_gf", "form_ga", "form_sot", "form_sota", "venue_pts"]
    matrix = {}
    for (i, x), p in zip(Xp.iterrows(), pp):
        matrix[f"{x.home}|{x.away}"] = {
            "p": [r(p[0]), r(p[1]), r(p[2])],
            "home": {k: r(x[f"home_{k}"], 3) for k in shown},
            "away": {k: r(x[f"away_{k}"], 3) for k in shown},
        }
    write("predictor", {"classes": ["H", "D", "A"], "pairs": matrix})

    # 5. Squads
    print("Building squad pages ...")
    players = squad_players(cutoff)
    info = club_info()
    value_history = {}
    for t in teams:
        part = squad[(squad["team"] == t) & (squad["snapshot"].dt.month == 9)]
        value_history[t] = [[int(s), r(v / 1e6, 1), r(rv, 3)] for s, v, rv in
                            zip(part["season"], part["squad_value_eur"], part["rel_value"])]
    write("squads", {
        "as_of": (cutoff - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        "core_squad": 15,
        "clubs": {t: {"players": players.get(t, []), "info": info.get(t, {}),
                      "value_history": value_history[t]} for t in teams},
    })


if __name__ == "__main__":
    main()
