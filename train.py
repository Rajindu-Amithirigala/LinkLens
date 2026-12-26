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
EVERYDAY_WEIGHT = 20          # ~1,000 everyday addresses against ~500,000 others
MAX_FALSE_ALARMS = 0.01       # on ordinary dataset addresses
MAX_EVERYDAY_ALARMS = 0.005   # on everyday addresses; the target is 3 in 300


def make_model():
    return XGBClassifier(
        n_estimators=300, learning_rate=0.1, max_depth=6, min_child_weight=5,
        tree_method="hist", random_state=42, n_jobs=8,
    )


def pick_threshold(scores, harmful, everyday):
    """Lowest cut-off that respects both false alarm limits."""
    return float(max(
        np.quantile(scores[~harmful & ~everyday], 1 - MAX_FALSE_ALARMS, method="higher"),
        np.quantile(scores[everyday], 1 - MAX_EVERYDAY_ALARMS, method="higher"),
    ))


def report(name, df, flagged):
    kinds = df["type"].to_numpy()
    harmful = kinds != "benign"
    result = {"harmful_caught": flagged[harmful].mean(), "false_alarms": flagged[~harmful].mean()}
    for kind in ("phishing", "defacement", "malware"):
        result[f"{kind}_caught"] = flagged[kinds == kind].mean()
    result = {k: round(float(v), 4) for k, v in result.items()}
    print(f"{name}: {result}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--test", action="store_true", help="fit, save and score the test sets")
    args = parser.parse_args()

    train, test, everyday_test = load_splits()
    x = feature_matrix(train)
    harmful = (train["type"] != "benign").to_numpy()
    everyday = train["everyday"].to_numpy(dtype=bool)
    weight = np.where(everyday, EVERYDAY_WEIGHT, 1.0)
    fold = train["site"].map(lambda s: bucket("fold" + s, FOLDS)).to_numpy()
    print(f"Training: {len(train)} addresses, {harmful.sum()} harmful, {everyday.sum()} everyday", flush=True)

    scores = np.zeros(len(train))
    for k in range(FOLDS):
        held = fold == k
        model = make_model().fit(x[~held], harmful[~held], sample_weight=weight[~held])
        scores[held] = model.predict_proba(x[held])[:, 1]
    threshold = pick_threshold(scores, harmful, everyday)
    flagged = scores > threshold
    print(f"Cut-off {threshold:.4f}; everyday flagged {flagged[everyday].sum()} of {everyday.sum()}")
    validation = report("Cross-validation", train[~everyday], flagged[~everyday])
    if not args.test:
        return

    model = make_model().fit(x, harmful, sample_weight=weight)
    out = ROOT / "model"
    out.mkdir(exist_ok=True)
    model.save_model(out / "url_model.json")
    test_flagged = model.predict_proba(feature_matrix(test))[:, 1] > threshold
    result = report(f"Unseen websites ({len(test)} addresses)", test, test_flagged)
    alarms = model.predict_proba(feature_matrix(everyday_test))[:, 1] > threshold
    print(f"Everyday test list: {alarms.sum()} of {len(alarms)} flagged")
    for url in everyday_test["url"][alarms]:
        print("  ", url)
    (out / "metadata.json").write_text(json.dumps({
        "threshold": threshold, "features": list(x.columns), "cross_validation": validation,
        "unseen_websites": result,
        "everyday_test": {"flagged": int(alarms.sum()), "total": len(alarms)},
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
