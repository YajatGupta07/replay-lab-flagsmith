# Open Bandit Dataset (OBD): build notes for Replay Lab

Researched 2026-11-28. Every fact has a source. Tags used below:
- **[VERIFIED-SAMPLE]**: I computed it myself from the 10k-row GitHub sample CSVs.
- **[VERIFIED-PREFIX]**: I computed it myself from the first 400 KB (a byte-range read) of the full CSVs on Hugging Face. That is about 790 rows each, covering the first 5.5 minutes of `random/all` and the first 35 seconds of `bts/all`. The full zip was **not** downloaded.
- **[UNVERIFIED]**: not checked against the full data.

Primary sources:
- Paper v5, the current version and the NeurIPS 2021 D&B camera-ready (26 Oct 2021): https://arxiv.org/abs/2008.07146 (PDF https://arxiv.org/pdf/2008.07146v5)
- Earlier versions, which used a different evaluation protocol: v1 (17 Aug 2020), v2 (15 Nov 2020), v3 (6 Feb 2021), v4 (27 Sep 2021). Same URL with `v1`..`v4`.
- NeurIPS proceedings page: https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/33e75ff09dd601bbe69f351039152189-Abstract-round2.html (OpenReview: https://openreview.net/forum?id=tyn3MYS_uDT)
- Repo: https://github.com/st-tech/zr-obp (master HEAD `8cbd5fa4`, last commit 2022-11-05)
- Dataset page: https://research.zozo.com/data.html
- Official HF mirror of the full data: https://huggingface.co/datasets/zozonext/open-bandit (org `zozonext`, created 2026-06-14, rev `90a1283a`)

---

## 1. Paper: dataset statistics and evaluation protocol

### 1.1 Table 1 (identical in v1, v3 and v5)
Source: v5 p.4, Table 1 "Statistics of Open Bandit Dataset".

| Campaign | Policy | #Data | #Items | #Dim | CTR V(π) ±95% CI | Relative-CTR |
|---|---|---|---|---|---|---|
| ALL | Random | 1,374,327 | 80 | 84 | 0.35% ±0.010 | 1.00 |
| ALL | Bernoulli TS | 12,168,084 | 80 | 84 | 0.50% ±0.004 | 1.43 |
| Men's | Random | 452,949 | 34 | 38 | 0.51% ±0.021 | 1.48 |
| Men's | Bernoulli TS | 4,077,727 | 34 | 38 | 0.67% ±0.008 | 1.94 |
| Women's | Random | 864,585 | 46 | 50 | 0.48% ±0.014 | 1.39 |
| Women's | Bernoulli TS | 7,765,497 | 46 | 50 | 0.64% ±0.056 | 1.84 |

- Total #Data = 26,703,169. The README says "about 26M rows".
- The table note says Relative-CTR is CTR **relative to Random/ALL**, not to the same campaign's Random.
- **BTS over Random within each campaign** (my arithmetic from the table): ALL 0.50/0.35 = **1.43×** (+43%), Men 0.67/0.51 = **1.31×**, Women 0.64/0.48 = **1.33×**.
- The table note defines "#Data" as the "total number of user impressions". The README defines each row as an impression, but each **row is one (impression, position)**; see section 2. So #Data counts rows, and the number of slates (displays of 3 items) is about #Data/3.
- "#Dim" = raw context dimensions = n_items + 4: the 4 user features plus one user-item affinity column per item.
- The 95% CI for Women/BTS, "±0.056", is inconsistent with the other rows. ~±0.006 would be expected for n = 7.7M at p = 0.64%. It is probably a typo, carried through every version.
- v1–v3 also report an "Average Age" column: ALL 37.93, Men 37.68, Women 37.99.
- **Collection dates:** the paper says only "a 7-day experiment in late November 2019" (v5 p.4). The CSV timestamps give the exact window **2019-11-24 00:00 → 2019-11-30 23:59 UTC** (timestamps carry `+00:00`). [VERIFIED-SAMPLE for all 6 files; the prefix confirms the start is 2019-11-24 00:00:00.007 UTC.]
- Footnote 4 (v5): logged propensities were "computed … by Monte Carlo simulations based on the policy parameters (e.g., parameters of the beta distribution used by Bernoulli TS) used during the data collection process."
- v2/v3 footnote: "we pre-trained Bernoulli TS for over a month before the data collection process, and the policy well converges to a fixed one." v5 removed this sentence (see section 5).
- **Row-count discrepancy [UNVERIFIED]:** a third party (zr-obp issue #208 comment, 2026-11-10) reports **12,357,200** rows for full `bts/all`, against 12,168,084 in the paper. My own file-size estimate supports this. HF file bytes ÷ sample bytes-per-row gives ~1.005× the paper count for the five other files, but **1.022×** for bts/all (≈12.43M). Count the rows after download.

### 1.2 Evaluation protocol in v5 (NeurIPS camera-ready), section 5 + Algorithm 1 (App. C)
1. Treat one policy's log as D^(b) and the other's as D^(e). Estimate V(π_e) from D^(b) with an OPE estimator V̂.
2. "Ground truth" = on-policy Monte-Carlo estimate V_on(π_e) = (1/n^(e)) Σ r_i^(e), the mean click over **all rows** of π_e's own log.
3. SE = (V̂(π_e; D^(b)) − V_on(π_e))². Repeat T = 200 times on bootstrap resamples of D^(b) of size n (with replacement). Report RMSE. Significance uses a Wilcoxon rank-sum test (p < 0.05).
- Sample sizes: n = 300,000 (main) and n = 10,000 (small sample).
- Estimators: DM, IPW, SNIPW, DR, SNDR, Switch-DR, DRos. The Switch-DR/DRos hyperparameters are tuned with Su et al.'s data-driven method (δ = 0.05).
- Logged true π_b(a|x) is used for every estimator except DM.
- q̂ = `HistGradientBoostingClassifier(learning_rate=0.01, max_iter=100, max_depth=5, min_samples_leaf=10, random_state=12345)` with cross-fitting (footnote 14).
- For our validation, "Random → Bernoulli TS" means: data from Random, target BTS.

Table 9 (v5 App. C), RMSE ×10³, **Random → BTS**, n = 300k (parentheses = relative to best):

| Estimator | ALL | Men's | Women's |
|---|---|---|---|
| IPW | 0.474 (1.012) | 1.298 (1.145) | 1.645 (2.817) |
| SNIPW | 0.468 (1.000) | 1.133 (1.000) | 1.585 (2.713) |
| DM | 1.499 (3.201) | 1.758 (1.551) | 0.584 (1.000) |
| DR | 0.501 | 1.169 | 1.539 |
| SNDR | 0.500 | 1.151 | 1.524 |
| Switch-DR | 0.501 | 1.169 | 1.539 (2.036 as printed; probably a typo for 2.636) |
| DRos | 0.508 | 1.171 | 1.524 |

Table 10 (Random → BTS, small n = 10k vs large n = 300k), RMSE ×10³: ALL IPW 1.104 / 0.474, SNIPW 1.100 / 0.468, DM 1.128 / 1.499. Men IPW 3.156 / 1.298. Women IPW 6.789 / 1.645, DM 2.986 / 0.584.
Rough scale: on ALL, RMSE 0.47e-3 against V_on(BTS) = 0.50e-2 is about **9–10% relative error** at n = 300k.

Table 4 (BTS → Random, n = 300k), RMSE ×10³: ALL IPW 0.493, SNIPW 0.507, DM 1.026, DR/SNDR/Switch-DR 0.482, DRos 0.316. Men 0.789 / 0.644 / 0.773 / 0.613 / 0.659 / 0.613 / 0.459. Women 0.776 / 0.804 / 0.816 / 0.803 / 0.791 / 0.803 / 0.561.
Table 5 covers DRos λ sensitivity. Table 6 is small vs large n for BTS → Random. Table 7 lists runtimes (n = 300k ALL: 750 min with T = 200 on a MacBook Pro i9). Table 8 gives q̂ RCE: GB 0.2954 vs LR 0.1091 for Random → BTS on ALL. Table 11 shows GB beats LR as q̂ by 64–85%.

### 1.3 Relative-estimation-error (relative-EE) protocol in v2/v3 (Feb 2021)
Source: v3 section 5.1, Tables 4/7/8, App. C.2.
- relative-EE = |V̂(π_e; D_ev) − V_on(π_e)| / V_on(π_e). In obp, `OffPolicyEvaluation.evaluate_performance_of_estimators(metric="relative-ee")` applies `np.abs` (meta.py L768–771).
- In-sample: D_ev = full D^(b), D_te = full D^(e). Out-sample: time split, D_ev = first part of D^(b), D_te = later part of D^(e) (`test_size=0.3`, `is_timeseries_split=True`).
- 30 bootstrap iterations drawn from the empirical CDF of D_ev. Reported as mean ± unbiased std. q̂ = logistic regression trained on 30% of D_ev.
- **Random → BTS, ALL (v3 Table 4)**, in-sample / out-sample: DM 0.234 / 0.257, **IPW 0.0515 / 0.0917**, SNIPW 0.0514 / 0.0890, DR 0.0527 / 0.0906, SNDR 0.0527 / 0.0901, MRDR 0.0546 / 0.0923. Std ≈ ±0.034.
- **Men (Table 7)**: IPW 0.1106 / 0.1952, SNIPW 0.0934 / 0.1750, DM 0.243 / 0.291.
- **Women (Table 8)**: IPW 0.0283 / 0.0396, SNIPW 0.0283 / 0.0422, DM 0.217 / 0.254.
- Practical takeaway for our validation step: IPW from Random logs predicts BTS's on-policy CTR to within **~3–11% in-sample** and **~4–20% out-of-time**. Treat a gap under ~10% as "consistent with the paper".
- v1 (Aug 2020) used a 70/30 random split, K = 15 bootstrap/bagging, and LightGBM for q̂. Its Table 2 relative-EE for predicting BTS from Random: All DM 0.642, IPW 0.0456, DR 0.0451; Men 0.426 / 0.0935 / 0.0841; Women 0.625 / 0.0647 / 0.0654. (The column header is "Bernoulli TS (prediction target)".)
- **Paper's own code snippet (v5 App. E, Code Snippet 1):** IPW(BTS from Random, ALL, **small sample**) / Random's mean CTR printed `1.198126…`. That is the paper's demo of the "relative improvement" on 10k rows. Compare it with the true on-policy 1.43× on full data.

---

## 2. Data schema (from obd/README.md and the CSVs themselves)
README: https://github.com/st-tech/zr-obp/blob/master/obd/README.md. The sample CSVs are under `obd/{random,bts}/{all,men,women}/` (also duplicated in `obp/dataset/obd/`).

### 2.1 Columns of `{policy}/{campaign}.csv` (exact header) [VERIFIED-SAMPLE, and the same header in the full prefix]
```
<unnamed index>,timestamp,item_id,position,click,propensity_score,user_feature_0,user_feature_1,user_feature_2,user_feature_3,user-item_affinity_0,...,user-item_affinity_{n_items-1}
```
- Column counts: all.csv 90 (1 + 5 + 4 + 80), men.csv 44 (34 affinity), women.csv 56 (46 affinity).
- `""` (unnamed): a row index, 0..N-1, contiguous. obp reads it with `index_col=0`.
- `timestamp`: string like `2019-11-24 00:00:34.762830+00:00` (UTC, microseconds). Rows are **sorted by timestamp** in every file.
- `item_id`: int. 0–79 (all), 0–33 (men), 0–45 (women). The README text says "0-80"/"0-46" in places, but the data shows 80/34/46 items.
- `position`: int 1/2/3 = left/center/right. obp remaps it to 0/1/2 with `rankdata(..., 'dense') - 1`.
- `click`: int 0/1.
- `propensity_score`: float. **The README and paper call it `action_prob`, but the actual column is `propensity_score`.** This is P(item shown at **this position**).
- `user_feature_0..3`: **4** categorical features, each a 32-hex-char hash string (MD5-like) so they are anonymized. The sample shows 3 / 5 / 8–9 / 7–9 distinct values. The research.zozo.com page says "user feature 0-4", but there are only four (0–3). The paper says they encode things like age, gender and membership length.
- `user-item_affinity_<k>`: float, past click counts per user-item pair. Very sparse: 0.06% of cells are nonzero in all/random, values 1.0, 2.0, … up to 15.
- **Random-policy propensities: constant per campaign.** 0.0125 = 1/80 (all), 0.029411764705882353 = 1/34 (men), 0.021739130434782608 = 1/46 (women). This is the per-position marginal 1/n_items, **not** the slate probability 1/(n(n−1)(n−2)). [VERIFIED-SAMPLE: a single distinct value in each file.]
- **BTS propensities** vary: 7.8k distinct values per 10k rows; all: min 4.5e-05, max 0.954, mean 0.109, median 0.064.

### 2.2 `item_context.csv`
- Columns: `""`, `item_id`, `item_feature_0..3`. Rows: 80 / 34 / 46.
- `item_feature_0` is a numeric float (standardized; the paper mentions price).
- `item_feature_1..3` are hashed categoricals: 12/21/7 distinct values for all.
- **Gotcha [VERIFIED-SAMPLE and HF]:** the hash strings for item_feature_1..3 **differ between the random/ and bts/ folders**, and also between the GitHub sample and the HF full release. Within a pair the mapping is bijective (item_feature_0 is identical). obp's `pre_process` LabelEncodes them per folder, so **the integer codes differ between random and bts datasets**. Never join on these hashes across folders; join on `item_id`.

### 2.3 Row = (impression, position); slate structure
[VERIFIED-PREFIX for full data; VERIFIED-SAMPLE where noted]
- One displayed slate = 3 consecutive rows with **identical user features**, positions {1,2,3} once each, 3 distinct items (252/252 slates in the random/all prefix).
- **The 3 rows do NOT share an exact timestamp.** They differ by microseconds to milliseconds: median within-slate span 0.9 ms, p95 ≈ 11 ms, max ≈ 42 ms. Within the slate, rows are not always in position order: 123 is most common, then 132, 213, …
- To rebuild slates, group consecutive rows with the same 4 user features, a gap under ~50 ms, and no repeated position. In the prefix this gave 252 full slates plus a few 1–2-row fragments.
- The GitHub **sample is a random row subsample**, so slates are broken up: only 3–11 pairs of rows per file share a timestamp. Exact-equal timestamps between slate-mates do occur occasionally. [VERIFIED-SAMPLE]
- Clicks: no slate in either prefix had more than one click (tiny n).

### 2.4 Statistics computed from the 10k-row samples [VERIFIED-SAMPLE]

| file | rows | clicks | CTR | distinct items | propensity |
|---|---|---|---|---|---|
| random/all | 10,000 | 38 | 0.380% | 80 | const 0.0125 |
| random/men | 10,000 | 46 | 0.460% | 34 | const 1/34 |
| random/women | 10,000 | 46 | 0.460% | 46 | const 1/46 |
| bts/all | 10,000 | 42 | 0.420% | 80 | 4.5e-5 .. 0.954 (mean 0.109) |
| bts/men | 10,000 | 69 | 0.690% | 34 | 1.65e-4 .. 0.725 (mean 0.164) |
| bts/women | 10,000 | 46 | 0.460% | 46 | 1e-6 .. 0.963 (mean 0.136) |

- Timestamp range in every sample: 2019-11-24 00:0x UTC → 2019-11-30 23:5x UTC. That is 7 days, with roughly 1.1k–1.8k rows per day.
- No exact duplicate rows (excluding the index column) in any sample.
- Positions are balanced: about 3.3k rows per position.
- Do not trust the sample CTRs: with ~40 clicks the 95% CI is about ±0.12 percentage points.

---

## 3. obp (Open Bandit Pipeline) library

### 3.1 `obp.dataset.OpenBanditDataset` (obp/dataset/real.py)
- Dataclass fields: `behavior_policy` ('random' | 'bts'), `campaign` ('all' | 'men' | 'women'), `data_path=None` (None means the bundled 10k sample), `dataset_name='obd'`.
- `data_path` must point at the folder that **contains** `random/` and `bts/`. The class appends `/{behavior_policy}/{campaign}/` and reads `{campaign}.csv` and `item_context.csv`.
- `load_raw_data()`: `pd.read_csv(..., index_col=0)`, sorts by timestamp, then sets:
  - `action = item_id`
  - `position = dense rank - 1` (0..2)
  - `reward = click`
  - `pscore = propensity_score`
- `pre_process()` (override it for custom features):
  - `context = pd.get_dummies(user_feature_* columns, drop_first=True).values`. **This uses only the 4 user features (one-hot). The affinity columns are NOT included**, even though the docstring says otherwise. With pandas 2.x the dummies come out as bool.
  - `action_context = [LabelEncoded item_feature_1..3, item_feature_0]`.
- Properties:
  - `n_rounds` = number of rows
  - `n_actions = action.max() + 1`
  - `len_list = position.max() + 1` = 3
  - `dim_context`
- `obtain_batch_bandit_feedback(test_size=0.3, is_timeseries_split=False)` returns a dict with keys `n_rounds, n_actions, action, position, reward, pscore, context, action_context`. With `is_timeseries_split=True` it returns a (train, test) tuple split by time order.
- `sample_bootstrap_bandit_feedback(sample_size=None, test_size=0.3, is_timeseries_split=False, random_state=None)`: a row-level bootstrap with replacement (uses only the train part when split).
- `calc_on_policy_policy_value_estimate(behavior_policy, campaign, data_path=None, test_size=0.3, is_timeseries_split=False)` (classmethod) returns `reward.mean()` over all rows, or over the test split.
- Memory: the full bts/all CSV is 6.32 GB uncompressed (HF), about 12.4M rows × 90 columns. Plain `pd.read_csv` will need tens of GB of RAM. Use usecols, dtypes or polars, or start with random/* only.

### 3.2 `obp.policy.BernoulliTS` (obp/policy/contextfree.py)
- Parameters: `n_actions, len_list=1, batch_size=1, random_state=None, alpha=None, beta=None, is_zozotown_prior=False, campaign=None, policy_name='bts'`.
- `is_zozotown_prior=True` loads alpha/beta from `obp/policy/conf/prior_bts.yaml` and requires `campaign`.
- Prior summary (my parse of the YAML):
  - all: Σα = 6,758, Σβ = 1,586,310 (prior mean CTR 0.42%); top items by mean are 61, 79, 63, 7, 59.
  - men: Σα = 1,557, Σβ = 408,523; top item 13.
  - women: Σα = 5,662, Σβ = 1,251,005; top item 36.
- `select_action()`: draws Beta(reward_counts + α, (action_counts − reward_counts) + β) per item and returns the top-`len_list` by sampled value. Position 1 gets the highest draw.
- `compute_batch_action_dist(n_rounds=1, n_sim=100000)` estimates P(item at position) by Monte Carlo over `n_sim` draws. It returns shape (n_rounds, n_actions, len_list), tiled identically across rounds (no context).
- **How ZOZO's code reproduces BTS** (paper App. E Code Snippet 1; examples/obd/evaluate_off_policy_estimators.py; benchmark/ope/benchmark_ope_estimators.py):
  ```python
  BernoulliTS(n_actions=dataset.n_actions, len_list=dataset.len_list,
              is_zozotown_prior=True, campaign="all", random_state=12345)
  .compute_batch_action_dist(n_sim=100000 /* example uses 1e6 */, n_rounds=...)
  ```
  The benchmark calls `compute_batch_action_dist(n_rounds=1000000)`, which builds a (1e6, 80, 3) float64 array of about 1.9 GB. Tile it yourself instead.
- **Caveat:** this is a **frozen** prior, with no updates during the evaluation. The logged BTS propensities move a lot during the week (see section 5), so "frozen-prior BTS" ≠ "the BTS that produced bts/*.csv".

### 3.3 `obp.ope.ReplayMethod` (obp/ope/estimators.py L42–227)
- Li et al. 2011 replay: V̂ = E_n[1{π_e(x_t) = a_t} r_t] / E_n[1{π_e(x_t) = a_t}].
- Implementation: `action_match = action_dist[i, a_i, pos_i] == 1`. So it **requires a deterministic action_dist (one-hot)**. A stochastic BTS action_dist gives zero matches, and the estimate silently comes out as 0.
- It ignores `pscore`. It assumes the logging policy is **uniform random** and independent of context, which holds for random/*.csv. It also assumes i.i.d. rounds.
- Each row (position) is treated independently, so a slate-level replay needs your own code.
- `estimate_interval` uses a bootstrap over rows (n_bootstrap_samples = 100 by default).
- For a stochastic policy, either sample a concrete action per row and convert it to one-hot (rejection-sampling replay), or use IPW: `action_dist[i, a_i, pos_i] / pscore_i × r_i`, which is unbiased on the random log because pscore is known (0.0125).

### 3.4 Versions and Python compatibility
- PyPI latest is **obp 0.5.7 (2023-04-14)**, sdist only, `requires_python` unset. Classifiers: 3.8, 3.9, 3.10. https://pypi.org/project/obp/
- Release history: 0.5.5 2022-06-15, 0.5.6 and 0.5.7 both 2023-04-14.
- GitHub master `obp/version.py` still says 0.5.5. Its classifiers say 3.7–3.9, and `pyproject.toml` has `python = ">=3.7.1,<3.10"`.
- Repo is inactive: last commit 2022-11-05. Open PRs #184 (3.10 support, 2022), #204 (3.11, 2024) and #205 (CI 3.10–3.12, 2025) are unmerged.
- `setup.py` install_requires uses **lower bounds only**:
  - matplotlib>=3.4.3, mypy-extensions>=0.4.3, numpy>=1.21.2, pandas>=1.3.2, pyyaml>=5.1, seaborn>=0.10.1, scikit-learn>=1.0.2, scipy>=1.7.3, torch>=1.9.0, tqdm>=4.62.2, pyieoe>=0.1.1, pingouin>=0.4.0.

  So `pip install obp` on 3.11/3.12 will resolve current numpy, pandas, sklearn and torch. The poetry pins (`scikit-learn = "1.0.2"`, `scipy = "1.7.3"`, `Pillow = "9.1.1"`) only matter for `poetry install` from the repo, and those old pins have no wheels for 3.11+. [The wheel availability is from memory, UNVERIFIED.]
- **`import obp` pulls in torch**: `obp/__init__.py` imports all submodules, and `obp/utils.py` and `obp/policy/offline.py` do `import torch`. So torch is a heavy, mandatory install, even for BernoulliTS.
- Known code-level breakages:
  1. Invalid escape sequences in docstrings (`\m`, `\c`) in real.py (L231, L320), estimators.py (L1788, L1970), estimators_continuous.py and policy/offline.py. These raise a SyntaxWarning on Python ≥3.12. They become errors only if warnings are escalated (issue #192 reports an error under pytest on 3.10).
  2. `CalibratedClassifierCV(base_estimator=...)` in ope/classification_model.py L88/L443 uses a parameter removed in recent scikit-learn (I believe removed in 1.4, **UNVERIFIED**). It is only hit by ImportanceWeightEstimator/PropensityScoreEstimator with calibration_cv > 1 (default 2), not by IPW/DM/DR/RegressionModel.
  3. NumPy 2 / pandas 2 compatibility: no obvious removed APIs found by grep (no np.float, np.int, np.NaN, applymap), but **not tested**.
- Recommendation: use a Python 3.10 or 3.11 venv if you need obp. Or vendor the ~30 lines you need (IPW/replay plus a BTS Monte Carlo sampler): the logic in sections 3.2–3.3 is tiny, and this avoids torch.
- **I did not pip-install obp.** All of the above comes from reading source and metadata.

---

## 4. Download and license

### 4.1 Download
- URL: https://research.zozo.com/data_release/open_bandit_dataset.zip
- HEAD (2026-11-27 23:46 UTC):
  - `200`, `content-type: application/zip`
  - `content-length: 412931917` (≈ **413 MB / 393.8 MiB**)
  - `last-modified: Thu, 20 Aug 2020 07:57:35 GMT`
  - ETag `"4937f713a664ceba17894da22ec0b6c0-25"` (S3 multipart; this is **not** an MD5 of the file)
  - Served from S3/CloudFront.
- Official HF mirror (uncompressed CSVs, total ≈ 11.75 GB), https://huggingface.co/datasets/zozonext/open-bandit, `VERSION` file "08/18/2020 Open Bandit Dataset 1.0":

  | file | size |
  |---|---|
  | random/all.csv | 695,501,426 B |
  | random/men.csv | 151,946,449 |
  | random/women.csv | 331,703,218 |
  | bts/all.csv | 6,321,017,454 |
  | bts/men.csv | 1,332,891,122 |
  | bts/women.csv | 2,913,666,740 |

  Files are not gated. HF supports byte-range reads, so you can fetch **only random/** (≈1.18 GB) or single files. Needs the user's permission.
- The repo's 10k-row samples (≈3–5 MB each) are bundled with obp and on raw.githubusercontent.com.

### 4.2 License and terms: mixed signals
1. **Paper v5 footnote 5 (p.4):** "The dataset is licensed under CC BY 4.0."
2. **Paper v5 App. D:** "Open Bandit Dataset is published under CC BY 4.0. license, which means everyone can use this dataset for non-commercial research purposes." This sentence is **self-contradictory**: CC BY 4.0 itself permits commercial use with attribution.
3. **HF dataset card** (official org zozonext, 2026-06): front matter `license: cc-by-4.0`. Its text says the data "can be used for research on bandit algorithms and off-policy evaluation".
4. **research.zozo.com/data.html** shows **no license statement** for OBD. The Japanese intro line translates to: "We release data obtained from ZOZOTOWN, WEAR, etc. so that public research institutions and researchers, such as universities, can use it for research purposes." It asks you to cite the paper (bibtex `saito2020large`, "Large-scale Open Dataset, Pipeline, and Benchmark for Bandit Algorithms"), with contact zozo-research@zozo.com. (The sibling SHIFT15M dataset on HF is CC BY-NC-SA 4.0, so ZOZO does use NC licenses when it means NC.)
5. The NeurIPS proceedings page states no license.
6. **Code** (zr-obp, obp) is Apache-2.0.

**Bottom line (not legal advice):**
- The formal license tag everywhere is **CC BY 4.0**, which on its face allows any use, including commercial, with attribution.
- The authors' prose says "non-commercial research purposes", and the ZOZO site frames the release as for research use.
- A **public, non-commercial hackathon project** (demo, open-source, research-style replay) is comfortably within both readings, **with attribution and citation**.
- Commercial use (selling it, or using it in a paid product) is a grey area because of the authors' stated intent. Ask zozo-research@zozo.com before doing that.
- Attribution to include: "Open Bandit Dataset, ZOZO, Inc., CC BY 4.0" plus the citation of Saito et al. (arXiv:2008.07146, NeurIPS 2021 D&B).

---

## 5. Caveats that matter for a Random-log → Flagsmith A/B replay

1. **"Random" is not re-drawn per impression** [VERIFIED-PREFIX, a striking finding]:
   - In the first 5.5 minutes of random/all there were 252 slates but only **45 distinct slates**.
   - The same (item@pos1, pos2, pos3) triplet is shown to **many different users** over roughly 10–200 s. Example: slate 39-21-66 appeared 10 times across 7 distinct user-feature bundles.
   - Typically 2–3 slates are "live" at once, interleaved. This looks like per-server caching of a randomly drawn slate (mechanism UNVERIFIED).
   - 84 of 251 consecutive slate pairs were identical. Issue #208's commenter reports 30–37% across the full files.

   Consequences:
   - The marginal per-position propensity 1/n is still correct, and the slate is still independent of the user's features. So IPW/replay stay unbiased.
   - But rows/impressions are **clustered in time**. Row-level bootstrap CIs are too narrow: the third party found block-bootstrap SD **1.31–1.47×** the row-level SD.
   - For our A/B test, bootstrap by **time blocks** (e.g., 10-minute blocks) or by slate-cluster, not by row.
2. **BTS was non-stationary during the week:**
   - [VERIFIED-SAMPLE] Logged BTS propensities for the same item at position 1 swing by day. Item 39 in bts/all: daily mean p 0.23 → 0.03 → 0.06 → 0.14 → **0.50** → 0.37 → 0.25. Item 7: 0.07 → **0.55** → 0.08 ….
   - Issue #208 (2026-10-11, third party, unanswered by the maintainers) reports that the fresh frozen prior gives p ≈ 0.198 for item 61 at slot 1, but the first logged row shows 0.104925. Overlapping propensities appear at nearby times. Some BTS rows have exactly 1/80.
   - The commenter (2026-11-10, preregistered, https://github.com/sHyanorn/ope-checks) measured TV distance 0.53 between the frozen-prior distribution and the hourly empirical BTS distribution, against a noise floor of ≈0.12–0.14.
   - The ZOZO tech blog (2020-11-06, https://techblog.zozo.com/entry/zozoresearch-bandit-overviews) says delivery parameters are periodically regenerated from BigQuery aggregates, versioned on GCS and reloaded by the servers. Impressions and clicks are joined with a 10-minute session gap (~98% matched, so CTR may be slightly underestimated).
   - **So the frozen `is_zozotown_prior` BTS ≠ the logged BTS.** The paper's Random → BTS comparison nonetheless lands within ~5% in-sample (v3) and has small RMSE (v5). The third party's block-bootstrap IPS/on-policy ratios: All 0.948 (0.867–1.033), Women 1.004 (0.917–1.099), Men 0.891 (0.790–1.005) [UNVERIFIED].
   - Expect roughly ±10% agreement, not exact.
3. **User-feature encoding differs between the random and bts files for one value** [VERIFIED-PREFIX for all-campaign]:
   - In the random/all prefix, ~38% of rows carry the bundle `574464…/a05b66…/3a845d…/397559…`.
   - In the bts/all prefix, ~38% carry `8ca3f3…/e07fc4…/1e58eb…/fe6447…`, which never appears in the random file.
   - The other values (e.g., `81ce123c…`, `03a5648a…`) are shared. This is probably the same "unknown/new user" category hashed differently.
   - Issue #208 reports this on all campaigns: 29% of rows on Men, 35% on All, 23% on Women.
   - Merge these bundles before comparing segments across the two logs. Note that the GitHub 10k sample does **not** show this; its user-feature hashes match across folders.
4. **Item feature hashes differ across folders** (section 2.2). Join on item_id.
5. **Position bias:**
   - The paper doesn't quantify it. It assumes reward depends on item and position only, and lists independence from co-displayed items as a limitation.
   - Pooled random sample CTR by position: pos1 0.382% (38/9,935), pos2 0.501% (51/10,174), pos3 0.415% (41/9,891). Too few clicks to conclude anything [VERIFIED-SAMPLE, noisy].
   - The random log gives an unbiased per-position CTR (items are uniform per position). Compute it on the full random/* (≈690k slates).
6. **Timestamp ordering:** every file is sorted ascending. The 3 rows of a slate differ by microseconds to milliseconds and are not always in position order. Slates are interleaved with other slates only at the ms scale. Exact-duplicate full rows: 0 in the samples; in the prefixes, consecutive identical slates are separate impressions (different users and times), not duplicate rows.
7. **Traffic split:** BTS ≈ 90% and Random ≈ 10% of rows per campaign (from Table 1).
8. **CTR is tiny (0.35–0.67%)**, so the per-arm sample size needs to be large. For an A/B difference of 0.35% vs 0.50% you need on the order of 10⁵ impressions per arm; use a power calculation.
9. The Women/BTS CI typo and the BTS/all row-count discrepancy are discussed in section 1.1.

---

## Local artifacts (scratchpad, may be cleared)
- Samples: `/private/tmp/claude-501/-Users-yajatgupta-Library-Application-Support-Claude-scratch-workspaces-0cd6c4d0-ec00-41b7-82ad-8f633fa7d80e-f4356d51-d84d-4d56-a1bc-1ca936b3bdcc-scratch-2026-11-26-ff8c26/5476da7a-deb2-4a98-8800-c11aec072acc/scratchpad/obd/data/`
- Full-data 400 KB prefixes: `.../scratchpad/hfprefix/`
- Paper PDFs and text v1–v5: `.../scratchpad/paper/`
- Analysis scripts: `.../scratchpad/scripts/` (analyze.py, prefix.py, rep.py, life.py, ns.py, uf.py, ic.py)
