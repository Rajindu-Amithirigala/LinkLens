"""URL cleaning and the lexical features: the original 13 plus simple text checks.

The extension must reproduce these exactly in TypeScript, so this file sticks
to plain string operations and avoids urllib and difflib.
"""

import json
import math
import re
from functools import lru_cache
from pathlib import Path

SUS_EXTENSIONS = (".exe", ".zip", ".rar", ".js", ".php")

# Distinctive names: suspicious anywhere in a hostname that is not their own.
BRANDS = [
    "paypal", "google", "microsoft", "facebook", "instagram", "netflix",
    "icloud", "linkedin", "dropbox", "wellsfargo", "bankofamerica", "whatsapp",
    "roblox", "shopee", "spotify", "metamask", "coinbase", "uniswap", "trezor",
    "couriersplease",
    # Sri Lanka
    "combank", "sampathbank", "peoplesbank", "seylan", "ndbbank",
    "nationstrust", "sltmobitel", "mobitel", "slpost", "daraz", "kapruka",
    "ikman", "pickme", "koombiyo", "keells", "cargills",
]
# Short or everyday words: must be a whole word between dots or hyphens, so
# that "purchase" does not match "chase".
WORD_BRANDS = [
    "apple", "amazon", "ebay", "yahoo", "outlook", "chase", "twitter", "dhl", "fedex",
    "usps", "dpd", "ledger", "adobe",
    # Sri Lanka
    "hnb", "boc", "nsb", "dfcc", "sampath", "dialog", "hutch", "domex",
]
ALL_BRANDS = BRANDS + WORD_BRANDS
# Ordinary words that are one letter away from a brand.
ORDINARY_WORDS = {"cloud", "twister", "tresor"}
# Distinctive brands that really use many country endings. Any other distinctive
# brand on a country ending, such as roblox.ly, counts as a copy. Word brands are
# too common as names for that rule.
COUNTRY_BRANDS = ["google", "microsoft", "shopee", "ikman"]
# Real domains of these brands that are not simply "<brand>.com" or "<brand>.lk".
OFFICIAL_DOMAINS = {
    "googleapis.com", "googleusercontent.com", "googleblog.com", "withgoogle.com",
    "paypal.me", "whatsapp.net", "facebook.net", "metamask.io", "trezor.io",
    "uniswap.org", "couriersplease.com.au", "netflix.net", "linkedin.cn",
    "microsoftonline.com", "paypalobjects.com", "facebookmail.com",
    "koombiyodelivery.lk", "keellssuper.com", "johnkeells.com",
    "cargillsbank.com", "cargillsonline.com", "cargillsceylon.com",
}
FREE_TLDS = {"tk", "ml", "ga", "cf", "gq"}
# Second-level names that act as part of the suffix, as in example.com.lk.
SECOND_LEVEL = {"com", "co", "gov", "ac", "edu", "org", "net", "sch", "ne", "or", "go", "gob", "gouv"}
# Endings that are cheap or free to register. Country endings are left out on
# purpose, so the model cannot learn that every .lk address is safe.
RISKY_TLDS = FREE_TLDS | {
    "xyz", "top", "online", "site", "club", "stream", "review", "win", "bid",
    "date", "download", "icu", "buzz", "live", "info", "biz", "click", "cfd",
    "sbs", "lol", "shop", "vip", "lat", "cyou", "help", "bond", "rest",
}
# Text looked for anywhere in the address, in lower case.
WORDS = [
    "login", "signin", "verif", "account", "secur", "update", "confirm", "bank",
    "webscr", "cmd", "wp-", "admin", "includes", "component", "option=com",
    "itemid", "index.php", "index.htm", "view=", "id=", "images", "redirect",
    "user", "password", "support", "free", "download", "blog", "article",
    "news", ".html", "plugins", "themes", "tmpl", "lang", "mail", "pay",
    "invoice", "doc", ".asp", "bin", "appeal", "profile", "help", "form",
    "submit", "contact", "center", "request", "track", "auth", "business",
    "clone", "reward", "gift", "wallet", "claim", "community", "game",
]
PROGRAM_EXTENSIONS = (".exe", ".zip", ".rar", ".apk", ".bin", ".scr")
# Free hosting where every customer gets a name in front, as in shop.pages.dev.
HOSTING = {
    "pages.dev", "workers.dev", "r2.dev", "vercel.app", "netlify.app", "github.io", "gitlab.io",
    "web.app", "firebaseapp.com", "blogspot.com", "weebly.com", "weeblysite.com", "wixsite.com",
    "wixstudio.com", "wordpress.com", "webflow.io", "framer.app", "framer.website", "framer.ai",
    "gitbook.io", "typedream.app", "square.site", "godaddysites.com", "jimdofree.com",
    "jimdosite.com", "webador.com", "mystrikingly.com", "carrd.co", "canva.site", "notion.site",
    "myshopify.com", "000webhostapp.com", "onrender.com", "herokuapp.com", "fly.dev", "surge.sh",
    "glitch.me", "replit.app", "repl.co", "lovable.app", "bolt.host", "wasmer.app", "edgeone.dev",
    "edgeone.app", "bubbleapps.io", "craftum.io", "azurewebsites.net", "azurefd.net",
    "azurestaticapps.net", "cloudfront.net", "duckdns.org", "trycloudflare.com", "ngrok.io",
    "ngrok-free.app", "cprapid.com", "contaboserver.net", "hostingersite.com", "webcindario.com",
    "yolasite.com", "tripod.com", "altervista.org", "byethost.com", "sharemyhtml.com",
}
# Services where anyone can publish a page under the service's own address.
SHARED_HOSTS = {"sites.google.com", "docs.google.com", "forms.gle", "drive.google.com"}
LETTER_PAIRS = json.loads((Path(__file__).parent / "model/letter_pairs.json").read_text(encoding="utf-8")) if (
    Path(__file__).parent / "model/letter_pairs.json").exists() else {}
LOOKALIKES = str.maketrans("01358", "olesb")


def clean_url(url):
    """Drop surrounding junk, http(s)://, www. and trailing slashes."""
    url = str(url).strip().strip("'\"")
    url = re.sub(r"^https?://", "", url, flags=re.IGNORECASE)
    url = re.sub(r"^www\.", "", url, flags=re.IGNORECASE)
    return url.split("#")[0].rstrip("/")


def split_url(cleaned):
    """Split a cleaned URL into (hostname, path, query)."""
    rest, _, query = cleaned.partition("?")
    authority, _, path = rest.partition("/")
    host = authority.rsplit("@", 1)[-1].split(":")[0].lower().strip(".")
    return host, path, query


def is_ip(host):
    return re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,3}){3}", host) is not None


def registered_domain(host):
    """mail.google.com -> google.com, www.cmb.ac.lk -> cmb.ac.lk, a.b.pages.dev -> b.pages.dev."""
    if is_ip(host):
        return host
    parts = host.split(".")
    if len(parts) > 2 and ".".join(parts[-2:]) in HOSTING:
        return ".".join(parts[-3:])
    has_second_level = len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in SECOND_LEVEL
    return ".".join(parts[-3:] if has_second_level else parts[-2:])


def is_official(domain):
    if domain in OFFICIAL_DOMAINS:
        return True
    name, _, suffix = domain.partition(".")
    if name not in ALL_BRANDS or suffix in HOSTING:
        return False
    tld = suffix.split(".")[-1]
    any_country = name in COUNTRY_BRANDS or name in WORD_BRANDS
    return suffix in ("com", "lk") or (any_country and len(tld) == 2 and tld not in FREE_TLDS)


@lru_cache(maxsize=None)
def brand_copying(host):
    """1 if a brand name is used in a hostname that the brand does not own."""
    if is_official(registered_domain(host)):
        return 0
    words = re.split(r"[.-]", host)
    return int(any(b in host for b in BRANDS) or any(b in words for b in WORD_BRANDS))


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (ca != cb))
    return row[-1]


@lru_cache(maxsize=None)
def typosquat_score(domain):
    """How close the registered name is to a brand it is not, or 0.

    paypa1.com scores 1 (a look-alike digit); gooogle.com scores 1 - 1/7.
    """
    name = domain.split(".")[0]
    if name in ALL_BRANDS or is_official(domain):
        return 0.0
    best = 0.0
    for word in {name, *name.split("-")}:
        plain = word.translate(LOOKALIKES)
        for brand in ALL_BRANDS:
            if len(brand) < 5 or word == brand or word in ORDINARY_WORDS:
                continue
            if plain == brand:
                return 1.0
            if len(brand) < 6:  # one edit turns "chase" into "phase"
                continue
            allowed = 2 if len(brand) >= 9 else 1
            if abs(len(plain) - len(brand)) <= allowed:
                distance = edit_distance(plain, brand)
                if distance <= allowed:
                    best = max(best, 1 - distance / max(len(plain), len(brand)))
    return best


def letter_commonness(name):
    """How common the letter pairs in a name are. Random letters score low."""
    total = pairs = 0
    for word in re.findall(r"[a-z]+", name):
        for a, b in zip("^" + word, word + "$"):
            total += LETTER_PAIRS[a + b]
            pairs += 1
    return math.floor(total / max(pairs, 1) * 1000) / 1000


def extract_features(url):
    """Return the features for one URL, given as typed or as in a browser."""
    url = clean_url(url)
    host, path, query = split_url(url)
    domain = registered_domain(host)
    subdomains = 0 if is_ip(host) else host.count(".") - domain.count(".")
    lower = url.lower()
    rest = lower[len(host):]
    path_lower = path.lower()
    last_part = path_lower.split("/")[-1]
    name = domain.split(".")[0]
    tld = "" if is_ip(host) else host.split(".")[-1]

    features = {
        "url_length": len(url),
        "has_ip": int(is_ip(host)),
        "dot_count": url.count("."),
        "at_count": url.count("@"),
        "hyphen_count": url.count("-"),
        "path_depth": sum(1 for part in path.split("/") if part),
        "query_length": len(query),
        "digit_ratio": len(re.findall(r"[0-9]", host)) / max(len(host), 1),
        "domain_length": len(host),
        "subdomain_count": subdomains,
        "file_extensions": int(path.lower().endswith(SUS_EXTENSIONS)),
        "brand_copying": brand_copying(host),
        "typosquat_score": typosquat_score(domain),
    }
    features.update({
        "host_hyphens": host.count("-"),
        "name_length": len(name),
        "percent_count": url.count("%"),
        "equals_count": url.count("="),
        "ampersand_count": url.count("&"),
        "underscore_count": url.count("_"),
        "tilde_count": url.count("~"),
        "rest_digits": len(re.findall(r"[0-9]", rest)),
        "path_length": len(path),
        "last_part_length": len(last_part),
        "has_port": int(re.match(r"[^/?]*:[0-9]", url) is not None),
        "upper_count": len(re.findall(r"[A-Z]", url)),
        "longest_word": max(len(part) for part in re.split(r"[./?=&_-]", lower)),
        "vowel_ratio": len(re.findall(r"[aeiou]", name)) / max(len(name), 1),
        "domain_inside": int(".com" in host[:-4] or ".com" in rest or "www." in rest),
        "program_file": int(path_lower.endswith(PROGRAM_EXTENSIONS)),
        "php_file": int(path_lower.endswith(".php")),
        "has_extension": int("." in last_part),
        "tld_length": len(tld),
        "risky_tld": int(tld in RISKY_TLDS),
        "free_hosting": int(domain.partition(".")[2] in HOSTING or host in SHARED_HOSTS),
        "name_hyphens": name.count("-"),
        "name_digits": len(re.findall(r"[0-9]", name)),
        "mixed_words": sum(1 for w in name.split("-") if re.search(r"[0-9]", w) and re.search(r"[a-z]", w)),
        "longest_consonants": max(len(run) for run in re.split(r"[^b-df-hj-np-tv-z]", name)),
        "letter_commonness": letter_commonness(name),
    })
    features.update({"word:" + word: int(word in lower) for word in WORDS})
    return features
