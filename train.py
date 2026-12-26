"""Train the small XGBoost model that the extension will use.

    python train.py          cross-validate on the training data only
    python train.py --test   also fit, save to model/ and score the test sets

Settings and the cut-off come from cross-validation. Do not tune on --test.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from xgboost import XGBClassifier

from dataset import ROOT, bucket, feature_matrix, load_splits

FOLDS = 5
VALIDATE_FROM = "2026-11-20"
# Small but important sources count for more, as the 2021 dataset has ~480,000 rows.
WEIGHTS = {"kaggle": 1, "everyday": 20, "recent": 5, "top_sites": 2, "hosted": 20, "account_pages": 5}
# Highest share of ordinary addresses that may be flagged, by source.
MAX_FALSE_ALARMS = {"kaggle": 0.01, "everyday": 0.005, "top_sites": 0.01, "hosted": 0.03, "account_pages": 0.03}


def make_model():
    return XGBClassifier(
        n_estimators=300, learning_rate=0.1, max_depth=6, min_child_weight=5,
        tree_method="hist", random_state=42, n_jobs=8,
    )


def pick_threshold(scores, harmful, source):
    """Lowest cut-off that respects every false alarm limit."""
    return float(max(
        np.quantile(scores[~harmful & (source == name)], 1 - limit, method="higher")
        for name, limit in MAX_FALSE_ALARMS.items()
    ))


def report(name, df, flagged):
    """Share flagged for each kind of address in a table."""
    result = {
        kind: {"flagged": round(float(flagged[rows].mean()), 4), "total": len(rows)}
        for kind, rows in df.reset_index(drop=True).groupby("type").groups.items()
    }
    print(f"{name}: " + ", ".join(f"{k} {v['flagged']:.2%} of {v['total']}" for k, v in result.items()), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--test", action="store_true", help="fit, save and score the test sets")
    args = parser.parse_args()

    train, tests = load_splits()
    x = feature_matrix(train)
    harmful = (train["type"] != "benign").to_numpy()
    source = train["source"].to_numpy(dtype=str)
    weight = train["source"].map(WEIGHTS).to_numpy(dtype=float)
    fold = train["site"].map(lambda s: bucket("fold" + s, FOLDS)).to_numpy()
    print(f"Training: {len(train)} addresses, {harmful.sum()} harmful", flush=True)

    scores = np.zeros(len(train))
    for k in range(FOLDS):
        held = fold == k
        model = make_model().fit(x[~held], harmful[~held], sample_weight=weight[~held])
        scores[held] = model.predict_proba(x[held])[:, 1]
    threshold = pick_threshold(scores, harmful, source)
    print(f"Cut-off {threshold:.4f}")
    validation = {
        name: report(f"  cross-validation, {name}", train[source == name], scores[source == name] > threshold)
        for name in WEIGHTS
    }

    # Scam styles change, so also check on phishing newer than the training data.
    late = (train["date"] >= VALIDATE_FROM).to_numpy()
    earlier_sites = set(train["site"][~late])
    late_new = late & ~train["site"].isin(earlier_sites).to_numpy()
    model = make_model().fit(x[~late], harmful[~late], sample_weight=weight[~late])
    late_flagged = model.predict_proba(x[late_new])[:, 1] > threshold
    validation["later_phishing"] = report(f"  phishing from {VALIDATE_FROM}, trained on earlier", train[late_new], late_flagged)
    if not args.test:
        return

    model = make_model().fit(x, harmful, sample_weight=weight)
    out = ROOT / "model"
    model.save_model(out / "url_model.json")
    results = {}
    for name, table in tests.items():
        flagged = model.predict_proba(feature_matrix(table))[:, 1] > threshold
        results[name] = report(f"  test, {name}", table, flagged)
        if name == "everyday":
            print("\n".join("    " + url for url in table["url"][flagged]))
    (out / "metadata.json").write_text(json.dumps({
        "threshold": threshold, "features": list(x.columns),
        "validation": validation, "test": results,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
