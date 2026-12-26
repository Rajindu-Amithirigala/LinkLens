"""Train and evaluate the URL classifiers, moved from the notebook.

    python train.py                  evaluate the three models separately
    python train.py --model xgboost  evaluate one model
    python train.py --model voting   train the voting ensemble and save it
"""

import argparse
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from features import LABEL_NAMES, build_feature_table


def make_models():
    # The notebook also passed class_weight to XGBoost, which ignores it.
    return {
        "random_forest": RandomForestClassifier(
            class_weight="balanced", n_estimators=100, random_state=42, n_jobs=-1
        ),
        "xgboost": XGBClassifier(
            n_estimators=100, learning_rate=0.1, max_depth=6,
            random_state=42, n_jobs=-1, verbosity=0, eval_metric="mlogloss",
        ),
        "logistic_regression": LogisticRegression(max_iter=1000, random_state=42),
    }


def prepare_data(table):
    """Same random 80/20 split and scaling as the notebook."""
    x, y = table.drop(columns="label"), table["label"]
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, stratify=y, random_state=42
    )
    print(f"Training rows: {len(x_train)}, testing rows: {len(x_test)}")
    scaler = StandardScaler()
    return scaler.fit_transform(x_train), scaler.transform(x_test), y_train, y_test, scaler


def evaluate(name, model, x_test, y_test):
    predicted = model.predict(x_test)
    print(f"\n{name} accuracy: {accuracy_score(y_test, predicted) * 100:.2f}%")
    print(classification_report(y_test, predicted, target_names=LABEL_NAMES))
    print("Confusion matrix (rows actual, columns predicted):")
    print(confusion_matrix(y_test, predicted), flush=True)


def main():
    parser = argparse.ArgumentParser(description="Train the malicious URL classifiers.")
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("malicious_phish.csv"))
    parser.add_argument("--model", choices=["all", *make_models(), "voting"], default="all")
    parser.add_argument("--out", type=Path, default=Path("models"),
                        help="folder for the saved voting model and scaler")
    args = parser.parse_args()
    if not args.csv.is_file():
        parser.error(f"dataset not found: {args.csv}")

    x_train, x_test, y_train, y_test, scaler = prepare_data(build_feature_table(args.csv))
    models = make_models()

    if args.model == "voting":
        model = VotingClassifier(estimators=list(models.items()), voting="soft")
        model.fit(x_train, y_train)
        evaluate("voting", model, x_test, y_test)
        args.out.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, args.out / "voting_clf.pkl")
        joblib.dump(scaler, args.out / "scaler.pkl")
        print(f"\nSaved the model and scaler to {args.out}")
        return

    for name in models if args.model == "all" else [args.model]:
        models[name].fit(x_train, y_train)
        evaluate(name, models[name], x_test, y_test)


if __name__ == "__main__":
    main()
