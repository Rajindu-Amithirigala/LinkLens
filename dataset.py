"""Load the Kaggle dataset and the everyday lists, repair labels, split by website."""

import hashlib
from pathlib import Path

import pandas as pd
from joblib import Parallel, delayed

from features import clean_url, extract_features, registered_domain, split_url

ROOT = Path(__file__).parent
RECENT = ROOT / "data/recent"
# Phishing first reported from this date on is only ever used for testing.
TEST_FROM = "2026-12-01"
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


def is_test_site(site):
    """One website in five is held out, whichever list it comes from."""
    return bucket(site, 5) == 0


# Ordinary sites have login, search and account pages too, but the collected
# lists hold few of them. These patterns are added to safe sites. The test uses
# different patterns, so it does not just check that these were memorised.
TRAIN_PAGES = [
    "/login", "/login/index.php", "/login.php", "/wp-login.php", "/my-account/", "/account/login",
    "/accounts/login/", "/customer/account/login/", "/signin", "/users/sign_in", "/auth/login", "/user/login",
    "/admin/login", "/search?q=account+login", "/checkout", "/index.php?route=account/login", "/login?next=%2F",
    "/wp-login.php?redirect_to=https%3A%2F%2F{site}%2Fwp-admin%2F", "/password/reset", "/contact", "/profile",
]
TEST_PAGES = [
    "/member/login", "/employer/login.jsp", "/login.aspx", "/session/new", "/secure/login", "/portal/login",
    "/account/signin?returnUrl=%2F", "/support/contact", "/en/login.html", "/search?query=bank+account",
    "/login/?redirect=https%3A%2F%2F{site}%2Faccount",
]
SUBDOMAINS = ["", "", "", "", "my.", "lms.", "login.", "webmail.", "account.", "online."]


def account_pages(sites, patterns, per_site):
    rows = []
    for site in sorted(set(sites)):
        for i in range(per_site):
            start = SUBDOMAINS[bucket(f"sub{i}{site}", len(SUBDOMAINS))] + site
            page = patterns[bucket(f"page{i}{site}", len(patterns))].format(site=site)
            rows.append("https://" + start + page)
    return add_site(pd.DataFrame({"url": rows})).assign(source="account_pages", type="benign")


def load_splits():
    """Return (train, tests). No website is in both.

    `source` says where a row came from: kaggle (2021), everyday, recent
    (phishing by date), top_sites, hosted (ordinary sites on free hosting) or
    account_pages (login and similar pages made up for safe sites).
    """
    if not RECENT.is_dir():
        raise FileNotFoundError("data/recent is missing; run fetch_recent.py")
    kaggle = clean_kaggle(load_kaggle()).assign(source="kaggle")

    def read(path, source, kind):
        return add_site(pd.read_csv(ROOT / path)).assign(source=source, type=kind).drop_duplicates("clean")

    everyday_train = read("data/everyday_train.csv", "everyday", "benign")
    everyday_test = read("data/everyday_test.csv", "everyday", "benign")
    recent = read("data/recent/phishing.csv", "recent", "phishing")
    top_sites = read("data/recent/top_sites.csv", "top_sites", "benign")
    hosted = read("data/recent/hosted.csv", "hosted", "benign")

    keep_in_train, keep_in_test = set(everyday_train["site"]), set(everyday_test["site"])
    if keep_in_train & keep_in_test:
        raise ValueError(f"websites in both everyday lists: {keep_in_train & keep_in_test}")
    # Harmless pages on a reported website are possible, but the label is unsure.
    pool = pd.concat([kaggle, top_sites, hosted], ignore_index=True)
    in_test = pool["site"].isin(keep_in_test) | (
        ~pool["site"].isin(keep_in_train) & pool["site"].map(is_test_site)
    )
    is_late = recent["date"] >= TEST_FROM
    old_recent = recent[~is_late & ~recent["site"].isin(keep_in_test | set(pool["site"][in_test]))]
    top_train = pool["site"][~in_test & (pool["source"] == "top_sites")]
    accounts = pd.concat([
        account_pages(top_train.iloc[::4], TRAIN_PAGES, 1), account_pages(everyday_train["site"], TRAIN_PAGES, 3),
    ])
    train = pd.concat([pool[~in_test], everyday_train, accounts, old_recent], ignore_index=True)
    train = train[["url", "clean", "site", "type", "source", "date"]]

    seen = set(train["site"])
    held = pool[in_test]
    tests = {source: held[held["source"] == source] for source in ("kaggle", "top_sites", "hosted")}
    tests["everyday"] = everyday_test
    tests["account_pages"] = account_pages([*tests["top_sites"]["site"], *everyday_test["site"]], TEST_PAGES, 1)
    tests["recent"] = recent[is_late & ~recent["site"].isin(seen)]
    for name, table in tests.items():
        assert not seen & set(table["site"]), name
    return train, {name: table.reset_index(drop=True) for name, table in tests.items()}


def feature_matrix(df, jobs=4):
    urls = df["url"].tolist()
    size = max(len(urls) // jobs + 1, 1)
    parts = Parallel(jobs if len(urls) > 20_000 else 1)(
        delayed(feature_rows)(urls[i:i + size]) for i in range(0, len(urls), size)
    )
    return pd.concat(parts, ignore_index=True).set_axis(df.index)


def feature_rows(urls):
    return pd.DataFrame([extract_features(u) for u in urls]).astype("float32")
