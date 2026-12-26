# Phishing Checker

A Chrome extension that checks the address of the page you are on, shows how suspicious it looks and explains why. Everything runs on your computer.

![Demo: the popup finds no warning signs on www.hnb.lk, says to be careful on faceb00k.com and marks paypa1-secure.tk as suspicious](docs/demo.gif)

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
git clone https://github.com/Rajindu-Amithirigala/Malicious_URL_Detection_Model.git
cd Malicious_URL_Detection_Model/extension
npm install
npm run build
```

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and choose the `extension/dist` folder.
3. Open a web page and click the extension's icon.

---

## Test Results

**It misses most recent phishing.** On 29,319 links reported by OpenPhish from 28 October to 26 December 2026, the model marked 12.9% as suspicious. With the "Be careful" rules, 14.0% got a warning.

On websites from the 2021 dataset that were not in the training data, it does better:

| Test | Result |
|---|---|
| Everyday addresses wrongly flagged | 0 of 300 |
| Ordinary dataset addresses wrongly flagged | 0.26% |
| Harmful links caught | 60.3% |
| Phishing links caught | 50.6% |
| Defacement links caught | 62.8% |
| Malware links caught | 74.8% |

## Known Limits

- It misses about seven in eight recent phishing links. No warning does not mean an address is safe.
- It sees only the address, not the page.
- The training data was published in 2021. Many scams now use short addresses on free hosting such as `pages.dev`, which the model does not recognise.
- The everyday addresses were chosen by hand as well-known sites. They were not checked against a blocklist.

---

## How It Works

1. You click the icon, which lets the extension read that one tab's address.
2. It removes `http(s)://` and `www.`, then measures the features below.
3. A small XGBoost model turns them into a risk score. The model is a 0.4 MB file inside the extension.
4. Simple rules add clear warning signs, such as a name one letter away from a known brand.
5. The popup shows the result and the reasons.

Python is used only for training. A test checks that the TypeScript in the extension gives the same features and scores as Python on 1,000 addresses.

### Features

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

### Training steps

1. Repair the dataset labels, then drop duplicates and unreadable rows.
2. Split by registered domain, so no website is in both training and test data.
3. Use five-fold cross-validation to set the cut-off, limiting false alarms to 1% of ordinary addresses and 0.5% of everyday ones.
4. Train on all the training data and score the test sets.

---

## Project Structure

```
├── features.py                        # Address cleaning and features
├── dataset.py                         # Label repair and split by website
├── train.py                           # Training and testing
├── export_model.py                    # Exports the model for the extension
├── extension/                         # Chrome extension and its tests
├── docs/                              # Demo GIF
├── data/                              # Everyday addresses for training and testing
├── model/                             # Trained model, cut-off and results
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
