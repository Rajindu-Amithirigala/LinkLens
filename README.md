<p align="center">
  <img src="docs/logo.png" alt="" width="150">
</p>
<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/wordmark-light.png">
    <img src="docs/wordmark-dark.png" alt="LinkLens" width="260">
  </picture>
</h1>

<p align="center">
  A Chrome extension that checks the address of the page you are on,<br>
  shows how suspicious it looks and explains why. Everything runs on your computer.
</p>

<p align="center">
  <img src="docs/demo.gif" width="800" alt="Demo: the popup finds no warning signs on www.hnb.lk, says to be careful on faceb00k.com and marks paypa1-secure.tk as suspicious">
</p>

The demo shows the extension's own popup. The browser around it is drawn, and no real site was loaded.

## Contents

- [What the Results Mean](#what-the-results-mean)
- [Install the Extension](#install-the-extension)
- [Test Results](#test-results)
- [Known Limits](#known-limits)
- [How It Works](#how-it-works)
- [Retrain the Model](#retrain-the-model)
- [Project Structure](#project-structure)
- [Dataset](#dataset)
- [Credits & Citations](#credits--citations)

---

## What the Results Mean

| Result | Meaning |
|---|---|
| Suspicious | The model's score is above the cut-off |
| Be careful | The score is lower, but the address imitates a known brand or is a raw IP address |
| No warning signs found | Neither applies. This does not mean the page is safe |

Each warning gives up to three reasons. Brand imitation and raw IP addresses come first. The others are shown only if putting that part of the address back to a usual value lowers the model's score. If no single part stands out, the popup says so.

The extension can read only the tab you click it on. It sends nothing over the network and stores no history.

---

## Install the Extension

You need Chrome 123 or later, Node.js 22.18 or later, and Git.

```bash
git clone https://github.com/Rajindu-Amithirigala/LinkLens.git
cd LinkLens/extension
npm install
npm run build
```

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and choose the `extension/dist` folder.
3. Open a web page and click the extension's icon.

---

## Test Results

All results are on websites the model never saw in training.

| Harmful links | Marked suspicious |
|---|---|
| Recent phishing: 10,569 links reported by OpenPhish, 1 to 26 December 2026 | 56.8% |
| 2021 dataset: phishing | 51.6% |
| 2021 dataset: defacement | 66.6% |
| 2021 dataset: malware | 71.2% |

| Ordinary addresses | Wrongly marked suspicious |
|---|---|
| Everyday addresses, many from Sri Lanka | 1 of 300 |
| Home pages of popular sites | 0.17% of 8,012 |
| Sites on free hosting | 3 of 336 |
| Login and account pages, made up for real sites | 2.9% of 8,163 |
| 2021 dataset | 0.39% |

These are the model's own results. The trusted sites list described below removes some of the false alarms.

## Known Limits

- It misses about four in ten recent phishing links. No warning does not mean an address is safe.
- It is weaker on scams with their own domain: it catches 36% of those, against 63% on free hosting.
- It sees only the address, not the page. It cannot tell if a trusted or ordinary site has been hacked.
- Recent phishing comes from one source, and two thirds of it uses free hosting. Other scams may look different.
- Scam addresses change quickly, so the model needs retraining from time to time.
- The ordinary addresses come from public lists of popular sites. They were not checked against a blocklist.

---

## How It Works

1. You click the icon, which lets the extension read that one tab's address.
2. It removes `http(s)://` and `www.`, then measures the features below.
3. A small XGBoost model turns them into a risk score. The model is a 0.4 MB file inside the extension.
4. Simple rules add clear warning signs, such as a name one letter away from a known brand.
5. About 1,000 established sites and `.gov.lk` addresses skip the model, because their real login pages contain the same words as fake ones. Hosting and file sharing services are never on that list.
6. The popup shows the result and the reasons.

Python is used only for training. A test checks that the TypeScript in the extension gives the same features and scores as Python on 1,000 addresses.

### Features

`http(s)://` and `www.` are removed first. The 13 main features are listed below. `features.py` adds simple counts, risky domain endings, common words such as `login`, whether the page is on free hosting, and how random the name looks.

| Feature | Description |
|---|---|
| `url_length` | Length of the cleaned address |
| `has_ip` | Whether the hostname is a raw IP address |
| `dot_count` | Number of dots in the full URL |
| `at_count` | Number of `@` symbols (browser redirection trick) |
| `hyphen_count` | Number of hyphens in the address |
| `path_depth` | Number of directory levels in the path |
| `query_length` | Length of the query string |
| `digit_ratio` | Ratio of digits to characters in the hostname |
| `domain_length` | Length of the hostname |
| `subdomain_count` | Number of subdomains |
| `file_extensions` | Whether the path ends in a suspicious extension (`.exe`, `.zip`, `.rar`, `.js`, `.php`) |
| `brand_copying` | Whether a known brand, including Sri Lankan ones, appears in a hostname it does not own |
| `typosquat_score` | How close the registered name is to a known brand — catches typosquatting like `paypa1.com` |

---

## Retrain the Model

### Set up Python

From the project folder, create a virtual environment and install the packages:

```bash
python -m venv env
source env/bin/activate        # macOS / Linux
env\Scripts\activate           # Windows
pip install -r Requirements.txt
```

### Train and test

```bash
python fetch_recent.py   # download recent phishing links and ordinary sites as text
python train.py          # cross-validate on the training data
python train.py --test   # also train, save to model/ and score the test sets
```

After retraining, export the model and check that TypeScript gives the same scores as Python (needs Node.js 22.18 or later):

```bash
python export_model.py
cd extension
npm install
npm run typecheck
npm test
```

The recent data is saved in `data/recent/`, which is not in this repository. Check each source's terms before sharing it. New downloads will differ from the ones used here, so results will change a little.

Choose settings with `python train.py` only. Tuning on the test sets would make the results above meaningless.

### Training steps

1. Repair the dataset labels, then drop duplicates and unreadable rows.
2. Add recent phishing, popular sites, ordinary sites on free hosting, and login pages made up for safe sites.
3. Split by website, so none is in both training and test data. Phishing first reported from 1 December 2026 is only used for testing.
4. Use five-fold cross-validation to set the cut-off, limiting false alarms to 0.5% of everyday addresses, 1% of popular sites and dataset addresses, and 3% of login pages and free hosting.
5. Train on all the training data and score the test sets.

---

## Project Structure

```
├── features.py                        # Address cleaning and features
├── dataset.py                         # Label repair and split by website
├── fetch_recent.py                    # Downloads recent phishing and ordinary sites
├── train.py                           # Training and testing
├── export_model.py                    # Exports the model for the extension
├── extension/                         # Chrome extension and its tests
├── docs/                              # Logo and demo GIF
├── data/                              # Everyday addresses for training and testing
├── model/                             # Trained model, trusted sites and results
├── malicious_phish.csv                # Kaggle dataset
├── Malicious_URL_Detection_ML.ipynb   # Original notebook
└── Requirements.txt
```

---

## Dataset

**Malicious URLs Dataset** by Siddharth Mandloi (sid321axn)

- **Source:** [https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset](https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset)
- **Size:** 651,191 URLs
- **Classes:**
  - Benign: 428,103 URLs
  - Defacement: 96,457 URLs
  - Phishing: 94,111 URLs
  - Malware: 32,520 URLs
- **Swapped labels:** rows 555,186 to 603,181 (counting from 0) are labelled benign but are phishing pages. The 48,009 rows after them are labelled phishing but are ordinary pages. `dataset.py` swaps them back. The counts above are the original ones.
- **Format:** CSV with two columns — `url` (raw URL string) and `type` (class label)

The dataset was curated from five sources:

| Source | Purpose |
|---|---|
| URL dataset (ISCX-URL-2016) | Benign, phishing, malware, and defacement URLs |
| Malware Domain Blacklist | Additional phishing and malware URLs |
| Faizan Git Repo | Additional benign URLs |
| PhishTank | Additional phishing URLs |
| PhishStorm | Additional phishing URLs |

The original project, a four-class ensemble, is kept in `Malicious_URL_Detection_ML.ipynb`. It was trained on the swapped labels, and most of its test rows came from websites it had already seen, so its scores are not reliable.

---

## Credits & Citations

**Dataset**

> Mandloi, S. (2021). *Malicious URLs Dataset*. Kaggle.
> [https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset](https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset)

**Recent data**

- [OpenPhish public feed](https://github.com/openphish/public_feed) — phishing links
- [Tranco](https://tranco-list.eu/) — popular sites
- [developer-portfolios](https://github.com/emmabostian/developer-portfolios) and other public lists, named in `fetch_recent.py` — ordinary sites on free hosting

**Original research and methodology**

> Mandloi, S. (2021). *Detection of Malicious URLs using Lexical Features and Boosted Machine Learning Algorithms*. GitHub.
> [https://github.com/sid321axn/Detection_of_Malicious_URLs](https://github.com/sid321axn/Detection_of_Malicious_URLs)

**Libraries used**

- [scikit-learn](https://scikit-learn.org/) — machine learning models, preprocessing, and evaluation
- [XGBoost](https://xgboost.readthedocs.io/) — gradient boosted classifier
- [pandas](https://pandas.pydata.org/) — data manipulation
- [NumPy](https://numpy.org/) — numerical operations
- [matplotlib](https://matplotlib.org/) & [seaborn](https://seaborn.pydata.org/) — charts, in the notebook only
- [joblib](https://joblib.readthedocs.io/) — model serialisation, in the notebook only
- [esbuild](https://esbuild.github.io/) and [TypeScript](https://www.typescriptlang.org/) — building the extension

---

## License

The code is under the terms in [LICENSE](LICENSE). The dataset has its own license, given on Kaggle by its author.
