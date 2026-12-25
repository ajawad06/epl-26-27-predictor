"""Step 3: train five models on the same split and compare them.

Run with: python -m src.train_models

For each model we try a few hyperparameter settings on the training
seasons, keep the one with the lowest validation log-loss, then train
it on train + validation and score it once on the test seasons.
"""
import itertools
import json
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, f1_score,
                             log_loss)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from src import config
from src.features import CLASSES, FEATURES, TARGET, time_split

SEED = config.RANDOM_STATE
TRANSFERMARKT_FEATURES = ["home_value", "away_value", "value_diff"]

# Each model: a function that builds it, and the settings to try
MODELS = {
    "Logistic Regression": (
        lambda p: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                LogisticRegression(C=p["C"], max_iter=2000)),
        {"C": [0.01, 0.1, 1.0]}),
    "Decision Tree": (
        lambda p: make_pipeline(SimpleImputer(strategy="median"),
                                DecisionTreeClassifier(max_depth=p["max_depth"],
                                                       min_samples_leaf=p["min_samples_leaf"],
                                                       random_state=SEED)),
        {"max_depth": [3, 5, 8], "min_samples_leaf": [20, 50, 100]}),
    "Random Forest": (
        lambda p: make_pipeline(SimpleImputer(strategy="median"),
                                RandomForestClassifier(n_estimators=500, max_depth=p["max_depth"],
                                                       min_samples_leaf=p["min_samples_leaf"],
                                                       n_jobs=-1, random_state=SEED)),
        {"max_depth": [6, 10, None], "min_samples_leaf": [10, 30]}),
    "XGBoost": (
        lambda p: make_pipeline(SimpleImputer(strategy="median"),
                                XGBClassifier(n_estimators=p["n_estimators"], max_depth=p["max_depth"],
                                              learning_rate=0.03, subsample=0.8, colsample_bytree=0.8,
                                              objective="multi:softprob", random_state=SEED, n_jobs=-1)),
        {"max_depth": [2, 3, 5], "n_estimators": [150, 300]}),
    "LightGBM": (
        lambda p: make_pipeline(SimpleImputer(strategy="median"),
                                LGBMClassifier(n_estimators=p["n_estimators"], num_leaves=p["num_leaves"],
                                               learning_rate=0.03, min_child_samples=40, subsample=0.8,
                                               subsample_freq=1, colsample_bytree=0.8,
                                               random_state=SEED, verbose=-1)),
        {"num_leaves": [4, 8, 16], "n_estimators": [150, 300]}),
}


# Metrics
def rps(y_true, proba):
    """Ranked probability score, a common football metric. Lower is better.
    A draw is treated as closer to a home win than an away win is."""
    onehot = np.eye(3)[y_true]
    cum_diff = np.cumsum(proba, axis=1) - np.cumsum(onehot, axis=1)
    return float(np.mean(np.sum(cum_diff[:, :2] ** 2, axis=1) / 2))


def evaluate(y_true, proba) -> dict:
    pred = proba.argmax(axis=1)
    return {
        "accuracy": accuracy_score(y_true, pred),
        "macro_f1": f1_score(y_true, pred, average="macro"),
        "log_loss": log_loss(y_true, proba, labels=[0, 1, 2]),
        "rps": rps(y_true, proba),
        "draws_predicted": int((pred == 1).sum()),
    }


def encode(y):
    return y.map({c: i for i, c in enumerate(CLASSES)}).to_numpy()


# Training
def tune(build, grid, X_tr, y_tr, X_val, y_val):
    """Try every setting and return the best one and its validation log-loss."""
    best, best_loss = None, np.inf
    keys = list(grid)
    for values in itertools.product(*(grid[k] for k in keys)):
        params = dict(zip(keys, values))
        model = build(params).fit(X_tr, y_tr)
        loss = log_loss(y_val, model.predict_proba(X_val), labels=[0, 1, 2])
        if loss < best_loss:
            best, best_loss = params, loss
    return best, best_loss


def fit_final(name, params, X, y):
    """Build a model with the given settings and train it."""
    return MODELS[name][0](params).fit(X, y)


def main():
    out = config.RESULTS_DIR
    (out / "models").mkdir(parents=True, exist_ok=True)

    table = pd.read_csv(config.PROCESSED_DIR / "features.csv", parse_dates=["date"])
    train, val, test = time_split(table)
    X_tr, y_tr = train[FEATURES], encode(train[TARGET])
    X_val, y_val = val[FEATURES], encode(val[TARGET])
    X_trval = pd.concat([X_tr, X_val])
    y_trval = np.concatenate([y_tr, y_val])
    X_te, y_te = test[FEATURES], encode(test[TARGET])

    rows, best_params, test_proba = [], {}, {}

    # Baseline: always predict how often each result happened in training
    freq = np.bincount(y_trval, minlength=3) / len(y_trval)
    rows.append({"model": "Baseline: base rates", **evaluate(y_te, np.tile(freq, (len(y_te), 1)))})

    for name, (build, grid) in MODELS.items():
        n_settings = int(np.prod([len(v) for v in grid.values()]))
        print(f"  tuning {name} ({n_settings} settings) ...", flush=True)
        params, val_loss = tune(build, grid, X_tr, y_tr, X_val, y_val)
        model = build(params).fit(X_trval, y_trval)
        proba = model.predict_proba(X_te)
        rows.append({"model": name, "val_log_loss": val_loss, **evaluate(y_te, proba)})
        best_params[name], test_proba[name] = params, proba
        with open(out / "models" / f"{name.replace(' ', '_').lower()}.pkl", "wb") as f:
            pickle.dump(model, f)
        print(f"  {name:20s} best {params}  val log-loss {val_loss:.4f}")

    # Benchmark: the bookmaker's odds (our models do not get to see these)
    book = test[["book_pH", "book_pD", "book_pA"]].to_numpy()
    rows.append({"model": "Benchmark: Bet365 odds", **evaluate(y_te, book)})

    results = pd.DataFrame(rows).set_index("model")
    # Pick the model with the lowest validation log-loss
    chosen = results["val_log_loss"].idxmin()

    results.round(4).to_csv(out / "model_comparison.csv")
    (out / "model_comparison.md").write_text(_markdown(results, chosen), encoding="utf-8")
    json.dump({"chosen_model": chosen, "params": best_params},
              open(out / "best_params.json", "w"), indent=2)

    ablation = merge_ablation(best_params, train, val, test)
    ablation.round(4).to_csv(out / "merge_ablation.csv")

    _plots(test, y_te, test_proba[chosen], chosen, out)
    print()
    print(results.drop(columns="draws_predicted").round(4).to_string())
    print(f"\nChosen model (lowest validation log-loss): {chosen}")
    print("\nWhat the merge adds (a negative change means Transfermarkt helped):")
    print(ablation.round(4).to_string())


def merge_ablation(best_params, train, val, test):
    """Train each model with and without the Transfermarkt features,
    to see what the second dataset adds."""
    football_data_only = [f for f in FEATURES if f not in TRANSFERMARKT_FEATURES]
    trval = pd.concat([train, val])
    rows = []
    for name, params in best_params.items():
        row = {"model": name}
        for label, cols in (("football-data only", football_data_only), ("+ Transfermarkt", FEATURES)):
            model = fit_final(name, params, trval[cols], encode(trval[TARGET]))
            row[f"test log-loss, {label}"] = log_loss(encode(test[TARGET]),
                                                      model.predict_proba(test[cols]), labels=[0, 1, 2])
        row["change"] = row["test log-loss, + Transfermarkt"] - row["test log-loss, football-data only"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("model")


# Reporting
def _markdown(results, chosen):
    test_label = " + ".join(config.season_label(s) for s in config.TEST_SEASONS)
    lines = [f"# Match-outcome model comparison (test = {test_label}, "
             f"{len(config.TEST_SEASONS) * 380} matches)", "",
             "| Model | Val log-loss | Accuracy | Macro-F1 | Log-loss | RPS | Draws predicted |",
             "|---|---|---|---|---|---|---|"]
    for name, r in results.iterrows():
        val = "" if pd.isna(r["val_log_loss"]) else f"{r['val_log_loss']:.4f}"
        mark = " **(chosen)**" if name == chosen else ""
        lines.append(f"| {name}{mark} | {val} | {r['accuracy']:.3f} | {r['macro_f1']:.3f} | "
                     f"{r['log_loss']:.4f} | {r['rps']:.4f} | {int(r['draws_predicted'])} |")
    lines += ["", "Lower is better for log-loss and RPS; higher for accuracy and macro-F1.",
              "The model is chosen on validation log-loss, because the season simulation",
              "needs well-calibrated probabilities, not just the most likely outcome."]
    return "\n".join(lines) + "\n"


def _plots(test, y_te, proba, chosen, out):
    fig, ax = plt.subplots(figsize=(4.5, 4))
    ConfusionMatrixDisplay.from_predictions(y_te, proba.argmax(axis=1), display_labels=CLASSES,
                                            ax=ax, colorbar=False, cmap="Blues")
    ax.set_title(f"{chosen}: test confusion matrix")
    fig.tight_layout()
    fig.savefig(out / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # Feature importance from XGBoost
    params = json.load(open(out / "best_params.json"))["params"]["XGBoost"]
    table = pd.read_csv(config.PROCESSED_DIR / "features.csv")
    train, val, _ = time_split(table)
    trval = pd.concat([train, val])
    xgb = fit_final("XGBoost", params, trval[FEATURES], encode(trval[TARGET]))[-1]
    imp = pd.Series(xgb.feature_importances_, index=FEATURES).sort_values()
    from_tm = imp.index.isin(TRANSFERMARKT_FEATURES)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.barh(imp.index, imp.where(~from_tm, 0), color="#257de0", height=0.7, label="football-data.co.uk")
    ax.barh(imp.index, imp.where(from_tm, 0), color="#f47230", height=0.7, label="Transfermarkt")
    ax.set_title("Which features the model relies on (XGBoost gain)", loc="left", fontsize=11, color="#191919")
    ax.legend(frameon=False, loc="lower right", title="Feature comes from", fontsize=9, title_fontsize=9)
    ax.tick_params(colors="#666666", length=0, labelsize=9)
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "feature_importance.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
