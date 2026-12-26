"""Run every step of the project in order.

Run with: python run_all.py
Add --refresh to download this week's results first.
"""
import argparse
import time

from src import data_pipeline, download, export_web, features, simulate_season, train_models

STEPS = [
    ("0. Download raw data", None),
    ("1. Load, clean, harmonise team names, merge", data_pipeline.main),
    ("2. Pre-match features and time-based split", features.main),
    ("3. Train and compare models", train_models.main),
    ("4. Monte Carlo season simulation", simulate_season.main),
    ("5. Export JSON for the website", export_web.main),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-download current-season data")
    refresh = parser.parse_args().refresh

    for title, step in STEPS:
        print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")
        start = time.time()
        if step is None:
            download.main(refresh=refresh)
        else:
            step()
        print(f"({time.time() - start:.0f}s)")
