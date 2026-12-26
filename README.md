# Malicious URL Detection

A small machine learning model that scores how suspicious a web address looks, using only the text of the address. It runs inside a Chrome extension that checks the current page when you click it.

The original project, a four-class ensemble, is kept in `Malicious_URL_Detection_ML.ipynb`. Its scores are not reliable, for the reasons under [Dataset](#dataset).

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [How It Works](#how-it-works)
- [Dataset](#dataset)
- [Credits & Citations](#credits--citations)

---

## Overview

One XGBoost model (1.3 MB) returns a risk score for harmful (phishing, defacement or malware) against ordinary addresses. There are no lookups or DNS queries.

Results on websites that were not in the training data:

| Test | Result |
|---|---|
| Everyday addresses wrongly flagged | 0 of 300 |
| Ordinary dataset addresses wrongly flagged | 0.26% |
| Harmful links caught | 60.3% |
| Phishing links caught | 50.6% |
| Defacement links caught | 62.8% |
| Malware links caught | 74.8% |

**Known limits**

- It misses about four in ten harmful links and half of phishing links. No warning does not mean an address is safe.
- It sees only the address, not the page.
- The dataset was published in 2021, so results on current scams are unknown.
- The everyday addresses were chosen by hand as well-known sites. They were not checked against a blocklist.

---

## Features

`http(s)://` and `www.` are removed first. The 13 main features are listed below. `features.py` adds simple counts, risky domain endings and common words such as `login`.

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

## Project Structure

```
├── features.py                        # Address cleaning and features
├── dataset.py                         # Label repair and split by website
├── train.py                           # Training and testing
├── export_model.py                    # Exports the model for the extension
├── extension/                         # Chrome extension and its tests
├── data/                              # Everyday addresses for training and testing
├── model/                             # Trained model, cut-off and results
├── malicious_phish.csv                # Kaggle dataset
├── Malicious_URL_Detection_ML.ipynb   # Original notebook
└── Requirements.txt
```

---

## Installation

**1. Clone the repository**
```bash
git clone https://github.com/Rajindu-Amithirigala/Malicious_URL_Detection_Model.git
cd Malicious_URL_Detection_Model
```

**2. Create a virtual environment (recommended)**
```bash
python -m venv env
source env/bin/activate        # macOS / Linux
env\Scripts\activate           # Windows
```

**3. Install dependencies**
```bash
pip install -r Requirements.txt
```

## Chrome Extension

Needs Chrome 123 or later and Node.js 22.18 or later.

```bash
cd extension
npm install
npm run build
```

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and choose the `extension/dist` folder.
3. Open a web page and click the extension's icon.

| Result | Meaning |
|---|---|
| Suspicious | The model's score is above the cut-off |
| Be careful | The score is lower, but the address imitates a known brand or is a raw IP address |
| No warning signs found | Neither applies. This does not mean the page is safe |

Each warning gives up to three reasons. Brand imitation and raw IP addresses come first. The others are shown only if putting that part of the address back to a usual value lowers the model's score. If no single part stands out, the popup says so.

The extension can read only the tab you click it on. It sends nothing over the network and stores no history.

---

## Usage

```bash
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

Choose settings with the first command only. Tuning on the test sets would make the results above meaningless.

---

## How It Works

1. Repair the dataset labels, then drop duplicates and unreadable rows.
2. Split by registered domain, so no website is in both training and test data.
3. Use five-fold cross-validation to set the cut-off, limiting false alarms to 1% of ordinary addresses and 0.5% of everyday ones.
4. Train on all the training data and score the test sets.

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

---

## Credits & Citations

**Dataset**

> Mandloi, S. (2021). *Malicious URLs Dataset*. Kaggle.
> [https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset](https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset)

**Original research and methodology**

> Mandloi, S. (2021). *Detection of Malicious URLs using Lexical Features and Boosted Machine Learning Algorithms*. GitHub.
> [https://github.com/sid321axn/Detection_of_Malicious_URLs](https://github.com/sid321axn/Detection_of_Malicious_URLs)

**Libraries used**

- [scikit-learn](https://scikit-learn.org/) — machine learning models, preprocessing, and evaluation
- [XGBoost](https://xgboost.readthedocs.io/) — gradient boosted classifier
- [pandas](https://pandas.pydata.org/) — data manipulation
- [NumPy](https://numpy.org/) — numerical operations
- [matplotlib](https://matplotlib.org/) & [seaborn](https://seaborn.pydata.org/) — visualisation
- [joblib](https://joblib.readthedocs.io/) — model serialisation

---

## License

This project is for educational purposes. The dataset is subject to its own license as specified on Kaggle by the original author.
