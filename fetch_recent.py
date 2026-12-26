"""Download recent phishing links and ordinary modern sites into data/recent/.

    python fetch_recent.py

Only text lists are downloaded; no listed site is opened. The folder is not
committed: check each source's terms before sharing its data. Needs git.
"""

import io
import json
import re
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from dataset import RECENT, ROOT, TEST_FROM, is_test_site
from features import HOSTING, OFFICIAL_DOMAINS, SHARED_HOSTS, clean_url, registered_domain, split_url

PHISHING_REPO = "https://github.com/openphish/public_feed"
START, END = "2026-10-27", "2026-12-27"
TRANCO = "https://tranco-list.eu/top-1m.csv.zip"
TRANCO_SAMPLE = 40_000
# Sites the extension trusts by owner, because real login and search pages look
# like fake ones to the model: the most visited sites, plus these.
TRUSTED_TOP = 1_000
ALSO_TRUSTED = [
    "combank.lk", "combankdigital.com", "hnb.lk", "sampath.lk", "boc.lk", "peoplesbank.lk",
    "seylan.lk", "ndbbank.com", "nationstrust.com", "dfcc.lk", "nsb.lk", "dialog.lk",
    "sltmobitel.lk", "slt.lk", "hutch.lk", "airtel.lk", "daraz.lk", "ikman.lk", "kapruka.com",
    "pickme.lk", "srilankan.com", "google.lk", "google.github.io",
]
# Link shorteners hide where they lead, so they are never trusted.
# Services that host strangers' files or pages under one domain.
UPLOAD_HOSTS = {
    "googleapis.com", "googleusercontent.com", "azure.com", "windows.net", "b-cdn.net", "linktr.ee",
    "squarespace.com", "yandexcloud.net", "oraclecloud.com", "myqcloud.com", "ovh.net", "mediafire.com",
    "digitaloceanspaces.com", "myhuaweicloud.com", "aliyuncs.com", "backblazeb2.com", "dropboxusercontent.com",
    "wix.com", "hubspot.com", "fastly.net", "akamaized.net", "sharepoint.com", "forms.gle", "cloudflare-ipfs.com",
}
SHORTENERS = {"bit.ly", "t.co", "tinyurl.com", "is.gd", "goo.gl", "ow.ly", "cutt.ly", "rebrand.ly", "t.ly", "lnkd.in"}
# Public lists that link to many ordinary sites on free hosting.
LISTS = [
    "emmabostian/developer-portfolios", "public-apis/public-apis", "enaqx/awesome-react",
    "vuejs/awesome-vue", "vinta/awesome-python", "avelino/awesome-go",
    "rust-unofficial/awesome-rust", "unicodeveloper/awesome-nextjs", "TheComputerM/awesome-svelte",
    "birobirobiro/awesome-shadcn-ui", "awesome-selfhosted/awesome-selfhosted",
    "aniftyco/awesome-tailwindcss", "ripienaar/free-for-dev", "josephmisiti/awesome-machine-learning",
    "fffaraz/awesome-cpp", "leereilly/games", "academic/awesome-datascience", "brillout/awesome-react-components",
    "goabstract/Awesome-Design-Tools",
]
SEARCH_HOSTS = ["pages.dev", "vercel.app", "netlify.app", "github.io", "web.app", "workers.dev", "onrender.com", "gitbook.io"]


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()


def fetch_phishing():
    """Every address in the feed's history, with the date it first appeared."""
    first_seen = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        def git(*args):
            return subprocess.run(["git", "-C", folder, *args], check=True, capture_output=True).stdout.decode("utf-8", "replace")
        subprocess.run(["git", "clone", "-q", "--bare", f"--shallow-since={START}", PHISHING_REPO, folder], check=True)
        for line in git("log", "--reverse", f"--until={END}", "--format=%H %cs").splitlines():
            commit, date = line.split()
            for url in git("show", f"{commit}:feed.txt").split():
                first_seen.setdefault(url, date)
    return pd.DataFrame({"url": first_seen.keys(), "date": first_seen.values()})


def fetch_top_sites():
    with zipfile.ZipFile(io.BytesIO(download(TRANCO))) as archive:
        top = pd.read_csv(archive.open(archive.namelist()[0]), names=["rank", "url"])
    sample = top.head(500_000).sample(TRANCO_SAMPLE, random_state=42).sort_values("rank")[["url"]]
    return sample, top["url"].head(TRUSTED_TOP).tolist()


def trusted_sites(most_visited, phishing):
    """Leave out hosting, shorteners and sites with repeated phishing reports before TEST_FROM."""
    reports = Counter()
    for url in phishing["url"][phishing["date"] < TEST_FROM]:
        host = split_url(clean_url(url))[0]
        if host not in SHARED_HOSTS:
            reports[registered_domain(host)] += 1
    risky = {site for site, count in reports.items() if count >= 2}
    chosen = {s for s in most_visited if s not in risky} | OFFICIAL_DOMAINS | set(ALSO_TRUSTED)
    return sorted(chosen - HOSTING - SHORTENERS - UPLOAD_HOSTS)


def fetch_hosted():
    """Ordinary sites on free hosting: links in public lists and popular projects' home pages."""
    def read(source):
        try:
            return download(source).decode("utf-8", "replace")
        except OSError as error:
            print(f"  skipped {source}: {error}")
            return ""

    with ThreadPoolExecutor(6) as pool:
        texts = list(pool.map(read, [f"https://raw.githubusercontent.com/{name}/HEAD/README.md" for name in LISTS]))
    links = [u for text in texts for u in re.findall(r"https?://[^\s)\"'<>\]|`]+", text)]
    for host in SEARCH_HOSTS:
        found = read("https://api.github.com/search/repositories?per_page=100&sort=stars"
                     f"&q=%22{host}%22+in:readme,description+stars:%3E30")
        links += [repo["homepage"] for repo in json.loads(found or "{}").get("items", []) if repo["homepage"]]
        time.sleep(7)  # stay under GitHub's limit of 10 searches a minute
    links = [u.rstrip(".,;") for u in links if registered_domain(split_url(clean_url(u))[0]).partition(".")[2] in HOSTING]
    return pd.DataFrame({"url": sorted(set(links))})


def letter_pairs(domains):
    """How common each letter pair is in ordinary site names, to spot random-looking ones."""
    counts = Counter()
    for domain in domains:
        for word in re.findall(r"[a-z]+", domain.split(".")[0]):
            counts.update(a + b for a, b in zip("^" + word, word + "$"))
    letters = "abcdefghijklmnopqrstuvwxyz"
    table = {}
    for a in "^" + letters:
        total = sum(counts[a + b] + 1 for b in letters + "$")
        table.update({a + b: round((counts[a + b] + 1) / total, 5) for b in letters + "$"})
    return table


def main():
    RECENT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(f) for f in (fetch_phishing, fetch_top_sites, fetch_hosted)]
        phishing, (top, most_visited), hosted = [job.result() for job in jobs]

    def site(url):
        return registered_domain(split_url(clean_url(url))[0])

    reported = set(phishing["url"].map(site))
    top = top[~top["url"].map(site).isin(reported)]
    hosted = hosted[~hosted["url"].map(site).isin(reported)]
    for name, table in (("phishing", phishing), ("top_sites", top), ("hosted", hosted)):
        table.to_csv(RECENT / f"{name}.csv", index=False)
        print(f"{name}: {len(table)} addresses, {table['url'].map(site).nunique()} websites")
    trusted = trusted_sites(most_visited, phishing)
    (ROOT / "model/trusted_sites.json").write_text(json.dumps(trusted, indent=0) + "\n", encoding="utf-8")
    pairs = letter_pairs(d for d in top["url"] if not is_test_site(site(d)))
    (ROOT / "model/letter_pairs.json").write_text(json.dumps(pairs) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
