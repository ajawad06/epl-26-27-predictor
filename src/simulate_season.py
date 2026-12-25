"""Step 4: simulate the rest of the season many times (Monte Carlo).

Run with: python -m src.simulate_season

Games already played keep their real result. For each game left, the
model gives the chance of a home win, draw and away win. We play the
remaining games 10,000 times using those chances and count how often
each team wins the title, makes the top 4 or is relegated.

We also test this on 2024/25 and 2025/26 and compare with the real tables.
"""
import json
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src import config
from src.features import (FEATURES, TARGET, build_feature_table, fixtures_features,
                          load_inputs)
from src.train_models import MODELS, encode, fit_final

HOME_PTS = np.array([3, 1, 0])   # points for a home win, draw, away win
AWAY_PTS = np.array([0, 1, 3])

# Chart colours
INK, INK_2, BLUE, ORANGE = "#191919", "#666666", "#257de0", "#f47230"


# Tables
def league_table(games: pd.DataFrame, teams) -> pd.DataFrame:
    """League table from finished matches."""
    t = pd.DataFrame(0, index=sorted(teams), columns=["played", "points", "gd", "gf"])
    for g in games.itertuples(index=False):
        hp = 3 if g.home_goals > g.away_goals else 1 if g.home_goals == g.away_goals else 0
        ap = 3 if g.away_goals > g.home_goals else 1 if g.home_goals == g.away_goals else 0
        t.loc[g.home] += [1, hp, g.home_goals - g.away_goals, g.home_goals]
        t.loc[g.away] += [1, ap, g.away_goals - g.home_goals, g.away_goals]
    t = t.sort_values(["points", "gd", "gf"], ascending=False)
    t["position"] = np.arange(1, len(t) + 1)
    return t


# Monte Carlo
def monte_carlo(teams, played, to_play, proba, n_sims=config.N_SIMULATIONS, seed=config.RANDOM_STATE):
    """Play the remaining games n_sims times.
    Returns a summary table and the chance of each team finishing in each position."""
    rng = np.random.default_rng(seed)
    teams = sorted(teams)
    idx = {t: i for i, t in enumerate(teams)}
    current = league_table(played, teams).reindex(teams)

    # Pick a result for every game in every simulation using a random number
    u = rng.random((n_sims, len(to_play)))
    cum = np.cumsum(proba, axis=1)
    outcome = (u[:, :, None] > cum[None, :, :2]).sum(axis=2)        # 0 home win, 1 draw, 2 away win

    # Add the points from each game to the right team
    H = np.zeros((len(to_play), len(teams)))
    A = np.zeros((len(to_play), len(teams)))
    H[np.arange(len(to_play)), to_play["home"].map(idx)] = 1
    A[np.arange(len(to_play)), to_play["away"].map(idx)] = 1
    points = current["points"].to_numpy() + HOME_PTS[outcome] @ H + AWAY_PTS[outcome] @ A

    # Rank the teams in each simulation. Ties on points are broken by
    # current goal difference, then at random.
    tiebreak = current["gd"].to_numpy() * 1e-3 + rng.random(points.shape) * 1e-6
    order = np.argsort(-(points + tiebreak), axis=1)
    position = np.empty_like(order)
    position[np.arange(n_sims)[:, None], order] = np.arange(1, len(teams) + 1)

    summary = pd.DataFrame({
        "team": teams,
        "current_points": current["points"].to_numpy(),
        "exp_points": points.mean(axis=0),
        "points_p10": np.percentile(points, 10, axis=0),
        "points_p90": np.percentile(points, 90, axis=0),
        "avg_position": position.mean(axis=0),
        "p_title": (position == 1).mean(axis=0),
        "p_top4": (position <= 4).mean(axis=0),
        "p_relegation": (position >= 18).mean(axis=0),
    }).sort_values(["exp_points", "avg_position"], ascending=[False, True])
    summary.insert(0, "pred_position", np.arange(1, len(teams) + 1))
    pos_matrix = pd.DataFrame([(position == p).mean(axis=0) for p in range(1, len(teams) + 1)],
                              index=range(1, len(teams) + 1), columns=teams).T
    return summary.reset_index(drop=True), pos_matrix.loc[summary["team"]]


def forecast(model, season, cutoff, matches, remaining, squad, season_teams, use_odds=False):
    """Forecast a season using only what was known on the cutoff date."""
    season_games = matches[matches["season"] == season]
    played = season_games[season_games["date"] < cutoff]
    to_play = season_games[season_games["date"] >= cutoff][["season", "date", "home", "away",
                                                            "book_pH", "book_pD", "book_pA"]]
    if season == config.CURRENT_SEASON:
        to_play = pd.concat([to_play, remaining], ignore_index=True)
    if use_odds:   # use the bookmaker's odds instead of our model
        proba = to_play[["book_pH", "book_pD", "book_pA"]].to_numpy()
    else:
        X = fixtures_features(to_play[["season", "date", "home", "away"]], matches,
                              season_teams, squad, cutoff)
        proba = model.predict_proba(X[FEATURES])
    return monte_carlo(season_teams[season], played, to_play.reset_index(drop=True), proba)


# Testing on finished seasons
def season_metrics(pred: pd.DataFrame, actual: pd.DataFrame) -> dict:
    a = actual.reindex(pred["team"])
    top = lambda df, col, n, asc: set(df.sort_values(col, ascending=asc)["team"].head(n))
    actual_df = a.reset_index(names="team")
    return {
        "spearman": spearmanr(pred["pred_position"], a["position"]).statistic,
        "points_mae": float(np.mean(np.abs(pred["exp_points"].to_numpy() - a["points"].to_numpy()))),
        "champion_correct": pred.iloc[0]["team"] == actual_df.sort_values("position").iloc[0]["team"],
        "top4_hits": len(top(pred, "pred_position", 4, True) & top(actual_df, "position", 4, True)),
        "relegation_hits": len(top(pred, "pred_position", 3, False) & top(actual_df, "position", 3, False)),
    }


def last_season_baseline(season, matches, season_teams) -> pd.DataFrame:
    """Simple baseline: every team gets the same points as last season.
    Promoted teams get the average of the relegated teams."""
    prev = league_table(matches[matches["season"] == season - 1], season_teams[season - 1])
    relegated = prev[~prev.index.isin(season_teams[season])]
    rows = [(t, prev["points"].get(t, relegated["points"].mean()), prev["gd"].get(t, relegated["gd"].mean()))
            for t in season_teams[season]]
    pred = (pd.DataFrame(rows, columns=["team", "exp_points", "gd"])
            .sort_values(["exp_points", "gd"], ascending=False).reset_index(drop=True))
    pred.insert(0, "pred_position", np.arange(1, len(pred) + 1))
    return pred


def backtest(matches, remaining, squad, season_teams, chosen):
    """Forecast each test season before it starts and partway through, with every model."""
    models = {name: pickle.load(open(config.RESULTS_DIR / "models" /
                                     f"{name.replace(' ', '_').lower()}.pkl", "rb"))
              for name in MODELS}
    n_played_now = int((matches["season"] == config.CURRENT_SEASON).sum())
    rows, tables = [], {}
    for season in config.TEST_SEASONS:
        games = matches[matches["season"] == season].sort_values("date")
        actual = league_table(games, season_teams[season])
        cutoffs = {"pre-season": games["date"].iloc[0],
                   f"after {n_played_now} matches": games["date"].iloc[n_played_now]}
        for when, cutoff in cutoffs.items():
            label = {"season": config.season_label(season), "forecast made": when}
            if when == "pre-season":
                naive, naive_name = last_season_baseline(season, matches, season_teams), "last season's table"
            else:
                naive, naive_name = _table_so_far(games, cutoff, season_teams[season]), "current table"
            rows.append({**label, "model": f"Baseline: {naive_name}", **season_metrics(naive, actual)})
            for name, model in models.items():
                pred, _ = forecast(model, season, cutoff, matches, remaining, squad, season_teams)
                rows.append({**label, "model": name, **season_metrics(pred, actual)})
                if name == chosen:
                    tables[(season, when)] = pred.merge(
                        actual[["points", "position"]].rename(columns={"points": "actual_points",
                                                                      "position": "actual_position"}),
                        left_on="team", right_index=True)
            pred, _ = forecast(None, season, cutoff, matches, remaining, squad, season_teams, use_odds=True)
            rows.append({**label, "model": "Benchmark: Bet365 match odds", **season_metrics(pred, actual)})
    return pd.DataFrame(rows), tables


def _table_so_far(games, cutoff, teams):
    """Simple baseline: the current table, with points scaled up to 38 games."""
    t = league_table(games[games["date"] < cutoff], teams)
    pred = t.reset_index(names="team")[["team", "points", "played"]]
    pred["exp_points"] = pred["points"] / pred["played"].clip(lower=1) * 38
    pred.insert(0, "pred_position", np.arange(1, len(pred) + 1))
    return pred


# Forecast for this season
def live_forecast(matches, remaining, squad, season_teams, chosen, params):
    """Train the chosen model on all finished games, then simulate the rest of the season."""
    table = build_feature_table(matches, season_teams)
    train = table[table["season"] >= config.TRAIN_START]
    model = fit_final(chosen, params, train[FEATURES], encode(train[TARGET]))
    current = matches[matches["season"] == config.CURRENT_SEASON]
    cutoff = current["date"].max() + pd.Timedelta(days=1)
    summary, pos = forecast(model, config.CURRENT_SEASON, cutoff, matches, remaining, squad, season_teams)
    return summary, pos, cutoff, len(current)


# Output
def forecast_markdown(summary, title):
    lines = [f"# {title}", "",
             "| # | Team | Pts now | Exp. pts | 80% range | Avg pos | Title | Top 4 | Relegation |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in summary.itertuples(index=False):
        lines.append(f"| {r.pred_position} | {r.team} | {r.current_points} | {r.exp_points:.1f} | "
                     f"{r.points_p10:.0f}-{r.points_p90:.0f} | {r.avg_position:.1f} | "
                     f"{r.p_title:.1%} | {r.p_top4:.1%} | {r.p_relegation:.1%} |")
    return "\n".join(lines) + "\n"


def plot_probabilities(summary, title, path):
    """Bar charts of title, top 4 and relegation chances."""
    teams = summary["team"][::-1]
    panels = [("p_title", "Win the title", BLUE), ("p_top4", "Finish top 4", BLUE),
              ("p_relegation", "Get relegated", ORANGE)]
    fig, axes = plt.subplots(1, 3, figsize=(12, 7), sharey=True)
    for ax, (col, label, colour) in zip(axes, panels):
        vals = summary[col][::-1].to_numpy() * 100
        ax.barh(teams, vals, color=colour, height=0.7)
        for y, v in enumerate(vals):
            if v >= 1:
                ax.text(v + 1.5, y, f"{v:.0f}%", va="center", fontsize=8, color=INK)
        ax.set_xlim(0, 115)
        ax.set_title(label, fontsize=11, color=INK, loc="left")
        ax.tick_params(colors=INK_2, labelsize=9, length=0)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.grid(axis="x", color="#e6e6e6", linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].tick_params(axis="y", colors=INK, labelsize=10)
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.01, f"Probability (%) over {config.N_SIMULATIONS:,} simulated seasons",
             fontsize=9, color=INK_2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_positions(pos, title, path):
    """Heatmap of each team's chance of finishing in each position."""
    fig, ax = plt.subplots(figsize=(10, 7))
    im = ax.imshow(pos.to_numpy() * 100, cmap="Blues", aspect="auto", vmin=0)
    ax.set_xticks(range(20), range(1, 21))
    ax.set_yticks(range(len(pos)), pos.index)
    ax.tick_params(colors=INK, labelsize=9, length=0)
    ax.set_xlabel("Final position", color=INK_2)
    for s in ax.spines.values():
        s.set_visible(False)
    cbar = fig.colorbar(im, ax=ax, fraction=0.03)
    cbar.set_label("Probability (%)", color=INK_2)
    cbar.outline.set_visible(False)
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    out = config.RESULTS_DIR
    matches, remaining, squad, season_teams = load_inputs()
    best = json.load(open(out / "best_params.json"))
    chosen = best["chosen_model"]

    print("Backtesting on completed seasons ...")
    results, tables = backtest(matches, remaining, squad, season_teams, chosen)
    results.round(3).to_csv(out / "backtest_season_metrics.csv", index=False)
    summary = (results.groupby(["forecast made", "model"], sort=False)
               [["spearman", "points_mae", "top4_hits", "relegation_hits", "champion_correct"]]
               .mean().round(3))
    print(summary.to_string())
    for (season, when), tab in tables.items():
        tab.round(3).to_csv(out / f"backtest_{season}_{when.replace(' ', '_')}.csv", index=False)

    print("\nLive forecast ...")
    live, pos, cutoff, n_played = live_forecast(matches, remaining, squad, season_teams,
                                                chosen, best["params"][chosen])
    label = config.season_label(config.CURRENT_SEASON)
    title = (f"Premier League {label} forecast ({chosen}), "
             f"after {n_played} of 380 matches ({(cutoff - pd.Timedelta(days=1)):%d %b %Y})")
    stem = f"forecast_{label.replace('/', '_')}"
    live.round(4).to_csv(out / f"{stem}.csv", index=False)
    (out / f"{stem}.md").write_text(forecast_markdown(live, title), encoding="utf-8")
    plot_probabilities(live, title, out / f"{stem}_probabilities.png")
    plot_positions(pos, f"Where each club finishes: {label}", out / f"{stem}_positions.png")
    print(forecast_markdown(live, title))


if __name__ == "__main__":
    main()
