"""Load the Kaggle dataset and the everyday lists, repair labels, split by website."""

import hashlib
from pathlib import Path

import pandas as pd

from features import clean_url, extract_features, registered_domain, split_url

ROOT = Path(__file__).parent
KAGGLE_ROWS = 651_191
# One source (apparently PhishStorm) was merged with its two labels swapped.
# These rows are labelled benign but are phishing pages...
SWAPPED_PHISHING = slice(555_186, 603_182)
# ...and these are labelled phishing but are ordinary pages, such as RFCs.
SWAPPED_BENIGN = slice(603_182, KAGGLE_ROWS)


def load_kaggle(path=ROOT / "malicious_phish.csv", repair=True):
    df = pd.read_csv(path)
    if len(df) != KAGGLE_ROWS:
        raise ValueError(f"expected {KAGGLE_ROWS} rows, got {len(df)}; the label repair relies on row order")
    if repair:
        kind = df["type"].to_numpy(copy=True)
        kind[SWAPPED_PHISHING] = "phishing"
        kind[SWAPPED_BENIGN] = "benign"
        df["type"] = kind
    df["url"] = df["url"].astype(str).str.replace("&amp;", "&", regex=False)
    return df


def add_site(df):
    df["clean"] = df["url"].map(clean_url)
    df["site"] = [registered_domain(split_url(u)[0]) for u in df["clean"]]
    return df


def clean_kaggle(df):
    """Drop unreadable rows, duplicates and addresses with conflicting labels."""
    df = add_site(df)
    readable = df["clean"].str.fullmatch(r"[\x21-\x7e]+") & df["site"].str.contains(".", regex=False)
    print(f"Dropped {(~readable).sum()} unreadable rows")
    df = df[readable]
    harmful = df["type"] != "benign"
    conflict = harmful.groupby(df["clean"]).transform("nunique") > 1
    print(f"Dropped {conflict.sum()} rows with conflicting labels")
    return df[~conflict].drop_duplicates("clean")


def bucket(site, buckets):
    return int(hashlib.sha256(site.encode()).hexdigest(), 16) % buckets


def load_splits():
    """Return (train, test, everyday_test). No website is in train and a test set."""
    kaggle = clean_kaggle(load_kaggle())
    everyday_train = add_site(pd.read_csv(ROOT / "data/everyday_train.csv")[["url"]])
    everyday_test = add_site(pd.read_csv(ROOT / "data/everyday_test.csv"))
    kaggle["everyday"], everyday_train["everyday"] = False, True
    everyday_train["type"] = everyday_test["type"] = "benign"

    train_sites, test_sites = set(everyday_train["site"]), set(everyday_test["site"])
    if train_sites & test_sites:
        raise ValueError(f"websites in both everyday lists: {train_sites & test_sites}")
    in_test = kaggle["site"].map(
        lambda s: s in test_sites or (s not in train_sites and bucket(s, 5) == 0)
    )
    train = pd.concat([kaggle[~in_test], everyday_train], ignore_index=True)
    test = kaggle[in_test].reset_index(drop=True)
    assert not set(train["site"]) & (set(test["site"]) | test_sites)
    return train, test, everyday_test


def feature_matrix(df):
    return pd.DataFrame([extract_features(u) for u in df["url"]], index=df.index).astype("float32")
