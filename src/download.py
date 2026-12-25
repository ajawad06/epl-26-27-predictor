"""Step 0: download the raw data into data/raw/.

Run with: python -m src.download
Add --refresh to download this season's files again (they change every week).
"""
import argparse

import requests

from src import config

HEADERS = {"User-Agent": "Mozilla/5.0 (CS245 student project)"}


def fetch(url: str, dest, refresh: bool = False) -> None:
    if dest.exists() and not refresh:
        print(f"  have  {dest.name}")
        return
    resp = requests.get(url, headers=HEADERS, timeout=120)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    print(f"  got   {dest.name}  ({len(resp.content) / 1e6:.1f} MB)")


def main(refresh: bool = False) -> None:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)

    print("football-data.co.uk (match results + odds)")
    for season in range(config.FIRST_SEASON, config.CURRENT_SEASON + 1):
        url = config.FOOTBALL_DATA_URL.format(code=config.fd_code(season))
        dest = config.RAW_DIR / f"E0_{config.fd_code(season)}.csv"
        fetch(url, dest, refresh=refresh and season == config.CURRENT_SEASON)

    print("Transfermarkt open dataset (player market values)")
    for name in config.TRANSFERMARKT_FILES:
        url = config.TRANSFERMARKT_URL.format(name=name)
        fetch(url, config.RAW_DIR / f"tm_{name}.csv.gz", refresh=refresh)

    print("Fixture list for the current season")
    url = config.FIXTURES_URL.format(season=config.CURRENT_SEASON)
    fetch(url, config.RAW_DIR / f"fixtures_{config.CURRENT_SEASON}.json", refresh=refresh)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-download current-season files")
    main(parser.parse_args().refresh)
