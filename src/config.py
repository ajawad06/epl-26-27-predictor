"""Settings shared by every step: paths, data sources and the season split."""
from pathlib import Path

# Folders
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RESULTS_DIR = ROOT / "results"

# A season is named by the year it starts, so 2024 means 2024/25
FIRST_SEASON = 2005    # first season we download, used to warm up Elo
CURRENT_SEASON = 2026  # 2026/27, still being played

# Time-based split by whole seasons
TRAIN_START = 2010
TRAIN_SEASONS = list(range(TRAIN_START, 2022))   # 2010/11 to 2021/22
VAL_SEASONS = [2022, 2023]                       # used to pick hyperparameters
TEST_SEASONS = [2024, 2025]                      # final test


def season_label(season: int) -> str:
    """Turn 2024 into '2024/25'."""
    return f"{season}/{str(season + 1)[-2:]}"


def fd_code(season: int) -> str:
    """Folder code used by football-data.co.uk, e.g. 2024 becomes '2425'."""
    return f"{str(season)[-2:]}{str(season + 1)[-2:]}"


# Data sources (all public)
# football-data.co.uk: results, shots and betting odds, one file per season
FOOTBALL_DATA_URL = "https://www.football-data.co.uk/mmz4281/{code}/E0.csv"

# Transfermarkt open dataset (github.com/dcaribou/transfermarkt-datasets)
TRANSFERMARKT_URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/{name}.csv.gz"
TRANSFERMARKT_FILES = ["player_valuations", "clubs", "games", "players"]   # players: names for the website

# Full fixture list for this season, used to find the games still to play
FIXTURES_URL = "https://fixturedownload.com/feed/json/epl-{season}"

RANDOM_STATE = 42
N_SIMULATIONS = 10_000
