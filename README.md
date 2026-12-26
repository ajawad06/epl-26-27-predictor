# Premier League 26/27 Predictor

Machine Learning Project

## Problem

**Question:** what will the final 2026/27 Premier League table look like?

**Task:** match-level **multi-class classification** (Home win / Draw / Away win) on
pre-match features only. A Monte Carlo simulation then plays the rest of the season
10,000 times.

**Output:** a predicted final table with expected points, plus the probability of each
club winning the title, finishing in the top 4 and being relegated
(`results/forecast_2026_27.md`).

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run_all.py            # about 1 minute
.venv\Scripts\python run_all.py --refresh  # re-download this week's results first
```

Then open the website (needs Node.js 20 or newer):

```powershell
cd web
npm install
npm run dev        # http://localhost:5173
npm run build      # static site in web/dist/, can be hosted anywhere
```

To go through the model training step by step, open `notebooks/model_comparison.ipynb`
in VS Code or Jupyter after running the pipeline once. It uses the same model code as
`src/train_models.py` and saves the same results.

## Project layout

```
src/config.py           paths, URLs, season split            (one place to change things)
src/download.py         step 0: fetch raw files into data/raw/
src/team_names.py       team-name harmonisation across sources
src/data_pipeline.py    step 1: load, clean and merge -> data/processed/
src/features.py         step 2: pre-match features (Elo, form, squad value) + time split
src/train_models.py     step 3: 5 models + 2 baselines on the same split -> results/
notebooks/model_comparison.ipynb  step 3 as a notebook, with tables and charts inline
src/simulate_season.py  step 4: Monte Carlo season, backtests, live forecast -> results/
src/export_web.py       step 5: JSON for the website -> web/public/data/
run_all.py              runs steps 0-5 in order
web/                    React website (Vite + TypeScript), reads web/public/data/
```

## Datasets

Availability was checked on 25 Dec 2026:

| Candidate | Public and downloadable by script? | Used |
|---|---|---|
| **football-data.co.uk** | Yes, one CSV per season, no login | **Yes (dataset A)** |
| **Transfermarkt open dataset** (dcaribou/transfermarkt-datasets, also on Kaggle as `davidcariboo/player-scores`) | Yes, CSVs on a public mirror | **Yes (dataset B)** |
| fixturedownload.com fixture feed | Yes, JSON | Yes: only the list of 2026/27 fixtures left to play |
| ClubElo API (`api.clubelo.com`) | Timed out from both a script and a browser | No: we compute our own Elo instead |
| Understat | Sends scripts an error page | No |
| FBref | HTTP 403 (blocked for scripts) | No |
| EA FC / FIFA ratings | Kaggle only (needs a login) | Not checked |

**A. football-data.co.uk**, `https://www.football-data.co.uk/mmz4281/{2425}/E0.csv`,
2005/06 to 2026/27, 8,140 played matches. Columns used:

| Column | Meaning |
|---|---|
| `Date`, `HomeTeam`, `AwayTeam` | fixture |
| `FTHG`, `FTAG`, `FTR` | full-time goals and result H/D/A (**target**) |
| `HS`, `AS`, `HST`, `AST` | shots and shots on target |
| `B365H`, `B365D`, `B365A` | Bet365 odds (benchmark only, never a feature) |

**B. Transfermarkt `player_valuations.csv`**, 656,301 market valuations from 2004 to June 2026:

| Column | Meaning |
|---|---|
| `player_id`, `date` | which player, valued when |
| `market_value_in_eur` | Transfermarkt market value |
| `current_club_name` | the club the player was at **on that date** |

The website also uses two more files from the same Transfermarkt dataset, for display
only: `players.csv` (player names, positions, ages) and `clubs.csv` (stadium and capacity).
Neither is a model feature.

### How they are merged

1. **Team names are harmonised** (`src/team_names.py`): "Man United" (football-data),
   "Manchester United" (Transfermarkt) and "Man Utd" (fixture feed) all become one canonical
   name. An unknown spelling raises an error rather than silently creating a new club.
2. **Monthly squad-value snapshots:** on the 1st of every month we take each player's latest
   valuation (no older than a year), group the players by club, and average the club's 15 most
   valuable players. We use the average, not the sum, so clubs with thin Transfermarkt
   coverage are not penalised. The value is then made **relative to that season's league
   average** (log scale), because transfer prices inflate every year.
3. **As-of join on (club, date):** every match takes the latest snapshot *on or before*
   kick-off, so it can never see a valuation from its future.
4. **Checks:** 100% of matches receive a squad value; every season has exactly 20 clubs; all
   160 played 2026/27 results agree between football-data and the fixture feed.

**What the merge adds:** extra features per match. football-data describes how a team has been
*playing*; Transfermarkt describes how strong the squad *is* on paper. Squad value is known
before a season starts, so it helps most when there is no form to go on yet: newly promoted
clubs and the pre-season forecast.

## Features (20, all known before kick-off)

| Feature | Source |
|---|---|
| Elo rating of each side + difference (K=20, 60-point home advantage, bigger wins move ratings more, 15% pulled back to the mean each summer, promoted clubs start at the average rating of the relegated clubs) | computed from A |
| Last-5 form: points, goals for/against, shots on target for/against | A |
| Venue form: home side's last 5 home games, away side's last 5 away games | A |
| Promoted-club flags | A |
| Relative squad value of each side + difference | B |

`TeamTracker` in `src/features.py` walks through matches in date order. For each match it
**reads the features first and only then learns the result**, so leakage is ruled out by
construction. The same tracker, frozen at a cutoff date, produces the features for fixtures
that have not been played yet.

Bookmaker odds are **not** features: odds for a match months away do not exist yet, so the
season simulation could not use them. They serve as a benchmark instead.

## Time-based split (whole seasons, never shuffled)

| Split | Seasons | Matches | Use |
|---|---|---|---|
| warm-up | 2005/06 to 2009/10 | 1,900 | Elo burn-in only |
| train | 2010/11 to 2021/22 | 4,560 | fit |
| validation | 2022/23 to 2023/24 | 760 | choose hyperparameters and the model |
| test | 2024/25 to 2025/26 | 760 | final, untouched evaluation |
| live | 2026/27 | 160 played + 220 to simulate | forecast |

## Results

### Match-level model comparison (test = 2024/25 + 2025/26)

| Model | Val log-loss | Accuracy | Macro-F1 | Log-loss | RPS |
|---|---|---|---|---|---|
| Baseline: base rates | | 0.417 | 0.196 | 1.0823 | 0.2317 |
| **Logistic Regression (chosen)** | **0.9459** | 0.492 | 0.367 | **1.0104** | **0.2067** |
| Decision Tree | 0.9645 | 0.501 | 0.369 | 1.0369 | 0.2133 |
| Random Forest | 0.9538 | 0.500 | 0.371 | 1.0176 | 0.2085 |
| XGBoost | 0.9538 | 0.496 | 0.369 | 1.0191 | 0.2085 |
| LightGBM | 0.9556 | 0.496 | 0.369 | 1.0203 | 0.2087 |
| Benchmark: Bet365 odds | | 0.514 | 0.385 | 0.9947 | 0.2015 |

RPS (ranked probability score) is the standard football metric. It treats the outcomes as
ordered, so predicting a draw when the home side wins counts as "less wrong" than predicting
an away win.

**Why Logistic Regression:** it has the lowest validation log-loss, the criterion fixed in
advance, and it also has the lowest test log-loss and RPS. The season forecast needs *calibrated
probabilities*, not just the most likely outcome, so log-loss is the right criterion. The tree
models reach slightly higher accuracy, but their probabilities are worse. The two strongest
features, Elo difference and squad-value difference, have a nearly linear effect, which suits
a linear model. All models land within about 2 points of accuracy of the bookmaker, who also
sees team news.

**Draws:** no model ever picks a draw as the single most likely outcome. A draw is rarely the
most probable of the three, so argmax never chooses it. That is why macro-F1 is low. The draw
*probabilities* are still used in the simulation, which is what matters for points.

### What the merge adds (`results/merge_ablation.csv`)

Test log-loss with and without the three Transfermarkt features: slightly better for Random
Forest, XGBoost and LightGBM (about -0.001); slightly worse for Logistic Regression (+0.003)
and the Decision Tree (+0.010). Squad value correlates 0.87 with Elo, so at match level Elo
already captures most of it. The gain shows up at **season level before a ball is kicked**: in
our run the pre-season table forecast improved from Spearman 0.674 to 0.688 (Logistic
Regression) and from 0.665 to 0.688 (LightGBM), because squad value is the only signal for
newly promoted clubs. We report this honestly rather than overclaim.

### Season backtest (`results/backtest_season_metrics.csv`, mean of 2024/25 and 2025/26)

| Forecast made | Model | Spearman ρ | Points MAE | Top-4 hits | Relegation hits |
|---|---|---|---|---|---|
| pre-season | Baseline: last season's table | 0.626 | 11.1 | 2.5 / 4 | 2.0 / 3 |
| pre-season | **Logistic Regression** | **0.688** | 9.8 | 3.0 / 4 | 2.0 / 3 |
| pre-season | Bet365 match odds (uses match-day info) | 0.812 | 6.7 | 3.0 / 4 | 2.5 / 3 |
| after 160 matches | Baseline: current table, scaled to 38 games | 0.820 | 7.3 | 3.0 / 4 | 2.5 / 3 |
| after 160 matches | **Logistic Regression** | 0.802 | **6.4** | 3.5 / 4 | 3.0 / 3 |

### Live forecast, 2026/27 after 160 matches (`results/forecast_2026_27.md`)

Arsenal 83% for the title; Arsenal, Man City, Brighton and Liverpool most likely top 4;
Ipswich, Coventry and Crystal Palace most likely relegated. See
`forecast_2026_27_probabilities.png` and `forecast_2026_27_positions.png`.

## Website (`web/`)

A React site that shows the results. It has no Python backend: `src/export_web.py` writes
three JSON files and the browser does the rest.

| Page | What it shows |
|---|---|
| Home | a poster with a turning 3D model of the Premier League trophy (the names on its base come from our match data), then the season as a race: real places for the matchweeks played, the rest played out from the model's chances, and the winner's colours on the trophy's ribbons. Below it are the next round's games as bands of club colour, where a wider band means a likelier win. Clicking a game opens it in the Predictor |
| Dashboard | the predicted final table, with points won so far and points expected (hover a club for its points range and its title, top 4 and relegation chances), then a grid with each club's chance of finishing in every place, Elo through the season and the latest results |
| Predictor | pick any home and away club to get the model's chances and the features behind them |
| Squads | every club's squad value in a list. Pick a club to see its most valuable player in each position on a pitch, and its squad value by season |
| About | how it works. Pick two clubs and follow their game from past results to the final table, and how well the model did on seasons it had not learned from |

Every number on the site comes from the chosen model and `src/simulate_season.py`. The race on
Home (`web/src/components/Race.tsx`) draws each remaining result from the same match probabilities.

The trophy is modelled in Blender 4.5 by `blender/trophy.py`, from measurements taken from
photos. The finished model is saved in `web/src/models/trophy.glb`, so Blender is only
needed to change it:

```
blender --background --python blender/trophy.py
```

Blender exports a 2.2 MB file. The one in the repository was then compressed with
[glTF Transform](https://gltf-transform.dev) (meshopt) so it loads faster. The website can read
both versions. `trophy.avif` beside it is a picture of the 3D trophy, which the page shows until the
model has loaded.

The club logos in `web/src/logos/` and the lion icon come from the Premier League website. The
logos belong to the clubs, and the lion, the trophy's design and the Premier League name belong to
the Premier League.
We use them here for a class project only.

## Limitations

- The Transfermarkt mirror was last updated in June 2026, so 2026/27 squad values miss the
  summer 2026 transfer window.
- Promoted clubs have thin Transfermarkt coverage (the December 2026 snapshot has prices for
  only 11 Hull players), which can undervalue them.
- Features for future fixtures are frozen at the cutoff date. Ratings do not update inside a
  simulated season.
- We simulate results, not scores, so ties on points are broken by current goal difference.

## References

- football-data.co.uk, *England Football Results and Betting Odds*, https://www.football-data.co.uk/englandm.php
- D. Cariboo, *transfermarkt-datasets*, https://github.com/dcaribou/transfermarkt-datasets (data from transfermarkt.com)
- fixturedownload.com, *Premier League 2026/27 fixtures*, https://fixturedownload.com/
- Trophy facts: Premier League, https://www.premierleague.com/en/news/1608983. Photos used as reference: Wikimedia Commons, *Trophy of FA Premier League in Singapore, 2023* and *GoldInvinciblesTrophy*
- Elo formula with goal-difference multiplier as used by eloratings.net (World Football Elo Ratings)
