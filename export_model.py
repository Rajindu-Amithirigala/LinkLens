"""Export the trained model and test addresses for the TypeScript extension.

    python export_model.py

Writes extension/src/model.json (trees, cut-off and the lists features.py uses)
and extension/test/parity.json (addresses with the Python features and scores).
"""

import argparse
import json
from pathlib import Path

import pandas as pd
from xgboost import XGBClassifier

import features
from dataset import ROOT, load_kaggle

EDGE_CASES = [
    "https://www.google.com/", "https://mail.google.com/mail/u/0/#inbox", "http://paypa1.com/",
    "http://paypa1-secure.tk/login/verify", "https://faceb00k.com/", "https://gooogle.com",
    "https://combank-lk.xyz/login", "http://hnb.lk.account-update.info/signin.php",
    "https://www.hnb.lk/", "https://www.cmb.ac.lk/a?b=c#d", "http://45.12.33.9:8080/bin.exe",
    "http://192.168.1.1/", "http://localhost:3000/test", "https://google.com@evil.tk/x",
    "HTTPS://WWW.Example.COM/Path/File.PHP?ID=1&x=%20y", "https://example.com/a//b///",
    "https://example.com?next=http://www.other.com/", "https://xn--80ak6aa92e.com/",
    "https://roblox.com/home", "https://www.roblox.ly/users/1/profile", "https://roblox.pages.dev/",
    "https://a.b.pages.dev/", "https://pages.dev/", "https://sites.google.com/view/abc", "https://xkqz7-9vtr.vercel.app/",
    "https://user:pass@example.com:8443/~me/?a==b&&c", "https://example.com./index.html",
]


def compact_trees(booster_json):
    """Keep only what scoring needs. A left child of -1 marks a leaf, whose value is in `value`."""
    return [
        {
            "feature": tree["split_indices"],
            "value": tree["split_conditions"],
            "left": tree["left_children"],
            "right": tree["right_children"],
        }
        for tree in booster_json["learner"]["gradient_booster"]["model"]["trees"]
    ]


def sample_urls(count):
    """Edge cases, every everyday test address, then an even mix of dataset types.

    Recent links are left out because the file is committed.
    """
    everyday = pd.read_csv(ROOT / "data/everyday_test.csv")["url"].tolist()
    kaggle = load_kaggle()
    kaggle = kaggle[kaggle["url"].str.fullmatch(r"[\x21-\x7e]+")]
    kaggle = kaggle.drop_duplicates("url")
    urls = list(dict.fromkeys(EDGE_CASES + everyday))
    per_type = (count - len(urls)) // 4 + 1
    for _, group in kaggle.groupby("type"):
        urls += group["url"].sample(per_type, random_state=42).tolist()
    return list(dict.fromkeys(urls))[:count]


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({path.stat().st_size / 1e6:.2f} MB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=1000, help="number of test addresses")
    parser.add_argument("--parity-out", type=Path, default=ROOT / "extension/test/parity.json")
    args = parser.parse_args()

    booster_json = json.loads((ROOT / "model/url_model.json").read_text(encoding="utf-8"))
    metadata = json.loads((ROOT / "model/metadata.json").read_text(encoding="utf-8"))
    names = booster_json["learner"]["feature_names"]
    if names != list(features.extract_features("example.com")):
        raise ValueError("features.py no longer matches the saved model; run train.py --test")

    write_json(ROOT / "extension/src/model.json", {
        "threshold": metadata["threshold"],
        "baseScore": float(booster_json["learner"]["learner_model_param"]["base_score"].strip("[]")),
        "features": names,
        "lists": {
            "susExtensions": list(features.SUS_EXTENSIONS),
            "programExtensions": list(features.PROGRAM_EXTENSIONS),
            "brands": features.BRANDS,
            "wordBrands": features.WORD_BRANDS,
            "officialDomains": sorted(features.OFFICIAL_DOMAINS),
            "freeTlds": sorted(features.FREE_TLDS),
            "riskyTlds": sorted(features.RISKY_TLDS),
            "secondLevel": sorted(features.SECOND_LEVEL),
            "words": features.WORDS,
            "countryBrands": features.COUNTRY_BRANDS,
            "ordinaryWords": sorted(features.ORDINARY_WORDS),
            "hosting": sorted(features.HOSTING),
            "sharedHosts": sorted(features.SHARED_HOSTS),
        },
        "trustedSites": json.loads((ROOT / "model/trusted_sites.json").read_text(encoding="utf-8")),
        "letterPairs": features.LETTER_PAIRS,
        "trees": compact_trees(booster_json),
    })

    urls = sample_urls(args.count)
    rows = [features.extract_features(u) for u in urls]
    model = XGBClassifier()
    model.load_model(ROOT / "model/url_model.json")
    scores = model.predict_proba(pd.DataFrame(rows).astype("float32"))[:, 1]
    write_json(args.parity_out, [
        {"url": u, "features": list(r.values()), "score": float(s)}
        for u, r, s in zip(urls, rows, scores)
    ])
    print(f"{len(urls)} addresses, {(scores > metadata['threshold']).sum()} flagged")


if __name__ == "__main__":
    main()
