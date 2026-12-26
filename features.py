"""URL feature extraction, moved from Malicious_URL_Detection_ML.ipynb.

Behaviour is deliberately identical to the notebook, known bugs included, so
that later fixes can be measured against this baseline.
"""

import os
import re
from difflib import SequenceMatcher
from functools import lru_cache
from urllib.parse import urlparse

import pandas as pd

SUS_EXTENSIONS = [".exe", ".zip", ".rar", ".js", ".php"]
KNOWN_BRANDS = [
    "paypal", "google", "apple", "microsoft", "amazon",
    "facebook", "instagram", "netflix", "ebay", "icloud", "linkedin",
    "dropbox", "yahoo", "outlook", "chase", "wellsfargo",
    "bankofamerica", "whatsapp", "twitter",
]
OFFICIAL_DOMAINS = {brand + ".com" for brand in KNOWN_BRANDS}

LABELS = {"phishing": 0, "benign": 1, "defacement": 2, "malware": 3}
LABEL_NAMES = list(LABELS)


def safe_parse(url):
    """Return (netloc, hostname, path, query). Raises ValueError if unparseable."""
    url = str(url).strip()
    if not url.startswith("http"):
        url = "http://" + url
    parsed = urlparse(url)
    return parsed.netloc or "", parsed.hostname or "", parsed.path or "", parsed.query or ""


@lru_cache(maxsize=None)
def typosquat_score(hostname):
    """Similarity to the closest known brand if it is a near miss, else 0."""
    name = hostname.split(".")[0].lower()
    if name in KNOWN_BRANDS:
        return 0.0
    best = 0.0
    for brand in KNOWN_BRANDS:
        matcher = SequenceMatcher(None, name, brand)
        # The quick ratios are cheap upper bounds, so this skips no real match.
        if matcher.real_quick_ratio() > 0.8 and matcher.quick_ratio() > 0.8:
            best = max(best, matcher.ratio())
    return best if best > 0.8 else 0.0


def extract_features(url):
    """Return the 13 lexical features for one URL."""
    netloc, hostname, path, query = safe_parse(url)
    hostname = hostname.lower()
    _, extension = os.path.splitext(path)
    has_brand = any(brand in hostname for brand in KNOWN_BRANDS)

    return {
        "url_length": len(url),
        "has_ip": 1 if re.search(r"\d+\.\d+\.\d+\.\d+", url) else 0,
        "dot_count": url.count("."),
        "at_count": url.count("@"),
        "hyphen_count": url.count("-"),
        "path_depth": len([p for p in path.split("/") if p]),
        "query_length": len(query),
        "digit_ratio": sum(c.isdigit() for c in netloc) / max(len(netloc), 1),
        "domain_length": len(netloc),
        "subdomain_count": netloc.count(".") - 1,
        "file_extensions": 1 if extension in SUS_EXTENSIONS else 0,
        "brand_copying": 1 if has_brand and hostname not in OFFICIAL_DOMAINS else 0,
        "typosquat_score": typosquat_score(hostname),
    }


def build_feature_table(csv_path):
    """Load a CSV with `url` and `type` columns; return features plus `label`."""
    df = pd.read_csv(csv_path)
    rows, kept_types = [], []
    for url, url_type in zip(df["url"], df["type"]):
        try:
            rows.append(extract_features(url))
        except ValueError:
            continue
        kept_types.append(url_type)
    print(f"Dropped {len(df) - len(rows)} unparseable URLs out of {len(df)}")

    table = pd.DataFrame(rows)
    table["label"] = pd.Series(kept_types).str.lower().str.strip().map(LABELS)
    unlabelled = int(table["label"].isna().sum())
    if unlabelled:
        print(f"Dropped {unlabelled} rows with a missing or unknown label")
        table = table.dropna(subset=["label"])
    table["label"] = table["label"].astype(int)
    return table
