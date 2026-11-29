# Replay Lab

**A real Flagsmith A/B test on real shoppers' recorded clicks, with no users required.**
Built for WeMakeDevs x Flagsmith "Toggle Wars", Track 01 "Test Something Real".

> **Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic.**

Demo video: ⟨link, added after upload⟩

## The 30-second explanation

A/B tests need users, and a hackathon team has none. The usual fix is a script that generates fake visitors, but then the script decides who wins: if you code "version B converts at 40%", Flagsmith will report that B wins.

Replay Lab uses 2.7 million real impressions that ZOZOTOWN (a Japanese fashion app) recorded in November 2019 while it showed recommendations **uniformly at random**. Because the recommendations were random, we can replay each recorded shopper through Flagsmith:

1. Flagsmith assigns the shopper to `control` (random recommender) or `smart` (a learned ranker).
2. That version's recommender picks an item for the slot.
3. If it picks the item the shopper really saw, we accept the row: Flagsmith gets an exposure, and a `rec_click` conversion if the real person clicked.
4. Otherwise we skip the row, because we do not know how they would have reacted.

Each version keeps on average 1 in K rows (K = 80, 34 or 46 items), and the kept rows are an unbiased sample of what that version would have achieved live (Li, Chu, Langford and Wang, WSDM 2011).

```mermaid
flowchart LR
    A["Recorded shopper<br/>(random-log row)"] --> B["Flagsmith assigns<br/>control or smart"]
    B --> C["That version's recommender<br/>picks an item"]
    C --> D{"Same item as the<br/>row really showed?"}
    D -- yes --> E["Accept: send exposure,<br/>then rec_click if the real shopper clicked"]
    D -- no --> F["Skip row"]
    E --> G["Flagsmith computes lift,<br/>95% interval, chance to win"]
```

**Proof that the method works.** The same week, the shop also ran a learning algorithm (Bernoulli Thompson Sampling, "BTS") live on other shoppers, so its real CTR is known. We replay a copy of BTS through Flagsmith and compare its CTR with what really happened (descriptive). Separately, a local IPW estimate of BTS over the random log must land within 10% of the live CTR, with an interval clearly different from random.

## Honesty box (read this before the numbers)

- Offline replay of recorded traffic, not a live test. One shop, one week in 2019.
- Each Flagsmith "identity" is one recorded impression, not a person. "Conversion" means click-through.
- The smart ranker is trained on the BTS log, a separate concurrent traffic split, and evaluated on the randomised arm. It never sees the rows it is tested on.
- Every result number below is produced by the actual run (2026-11-29).

Full list: [LIMITATIONS.md](LIMITATIONS.md).

## How Flagsmith is used

Delete Flagsmith and the experiment does not run. Flagsmith does all of the following:

| Use | What happens | Code |
|---|---|---|
| **Assignment** | Flagsmith's experiment splits every replayed shopper about 50/50; we read the variant via the Python SDK's local evaluation, which honours the experiment's rollout segment | [`FlagsmithAssigner`](replay_lab/replay.py), [`make_fs_client`](replay_lab/replay.py) |
| **Exposures** | `track_exposure_event` for every accepted shopper, sent before the conversion | [`FlagsmithSink`](replay_lab/replay.py) |
| **Conversions** | `track_event("rec_click")` for every real click | [`FlagsmithSink`](replay_lab/replay.py) |
| **Inference** | Flagsmith's own engine computes lift, the 95% interval and chance to win. Our local code reproduces its formula (cross-check only, Flagsmith is the source of truth) | [`stats.flagsmith_inference`](replay_lab/stats.py), [`analysis.py`](replay_lab/analysis.py) |
| **Remote config** | The ranker's parameters live in the `smart_ranker_params` flag; the replay reads them from Flagsmith and verifies the SHA-256 against PREREG at start and end. The experiment flag decides *who* gets the ranker; the remote-config flag decides *what* it is | [`verified_ranker_params`](replay_lab/replay.py), [`flagsmith_setup.py`](replay_lab/flagsmith_setup.py) |
| **Environments** | `experiment`, `validation` and `sandbox`, so real and test data never mix | [`flagsmith_setup.py`](replay_lab/flagsmith_setup.py) |
| **Warehouse** | Flagsmith's managed warehouse stores every event | [`flagsmith_api.py`](replay_lab/flagsmith_api.py) |
| **Rollout** | The experiment is completed through the REST API with a rollout decision, which removes the split | [`complete_experiment`](replay_lab/flagsmith_api.py), [`40_complete_and_ship.py`](scripts/40_complete_and_ship.py) |
| **Eval proof** | `flagsmith eval rec_strategy --identity ...` on 25 shoppers per arm, before Complete (each gets its assigned variant) and after (all get the winner) | [`ship.py`](replay_lab/ship.py), [`41_eval_proof.py`](scripts/41_eval_proof.py) |
| **Setup as code** | CLI plus REST scripts create the project, environments, keyed variants, metrics and experiments, idempotently | [`10_flagsmith_setup.py`](scripts/10_flagsmith_setup.py) |

Features: `rec_strategy` (variants `smart`, control `"control"`), `validation_policy` (`bts_replica`), `aa_check` (`random_b`), `smart_ranker_params` (remote config). Metric event: `rec_click`.

## What makes the result credible

- **Pre-registration, enforced in code.** Hypothesis, metric, windows, decision rule and the ranker's SHA-256 are frozen in `PREREG.md` and tagged `prereg` before any random-log click is read. The code refuses to read them otherwise ([`guards.py`](replay_lab/guards.py)), and the main replay refuses unless the tag's commit time precedes the experiment start. Every stage reads the plan from the tag itself (`git show prereg:PREREG.md`), the tagged plan records a fingerprint of the pipeline code, and `decision.json` records the tag's commit time, Flagsmith's own `started_at`, the remote tag sha and whether the code changed after the tag (any such change is a disclosed deviation).
- **Decision rule decided in advance:** ship `smart` only if Flagsmith's 95% interval for lift is above 0 **and** our time-block bootstrap interval also excludes 0.
- **Validation against reality** (V1 to V3), an **A/A study** (1,000 block-level permutations), a **sample-ratio check**, and **reconciliation** of Flagsmith's counts with the local event mirror.
- **Crash-safe replay:** progress is saved only after Flagsmith accepts the events.

## Results

All values come from `results/decision.json`, `results/validation.json` and `results/aa_study.json` of the live run on 2026-11-29. None are estimates.

| | Value |
|---|---|
| Replayed shoppers per arm (Flagsmith) | 24,791 / 24,719 |
| CTR, control (random) | 0.41% (101 clicks) |
| CTR, smart | 0.70% (172 clicks) |
| Lift, Flagsmith estimate and 95% interval | **+70.8%** [+28.9%, +112.6%] |
| Lift, block-bootstrap 95% interval (cross-check) | [+32.1%, +123.7%] |
| Minimum detectable effect (from `power.json`) | +52.7% |
| Pre-registered decision | **Ship `smart`**, reason: both rules passed (Flagsmith `ci_low` > 0 and the bootstrap interval excludes 0), on counts that reconciled exactly with the local mirror |
| A/A false-positive rate | 2.7% of 1,000 block permutations had `ci_low > 0`; the Flagsmith A/A interval [−107.5%, +75.8%] spans 0 |
| Sample-ratio check | p = 0.84 (block sign-flip; naive chi-squared 0.75) |

**Validation** (local IPW estimate of BTS from the random log vs BTS's real live CTR): predicted **0.608%** vs live **0.571%**, **6.5% off** (target: within 10%), and clearly above random (0.418%): V2 and V3 pass. The Flagsmith `bts_replica` replay measured 0.425% (95% Wilson interval 0.309% to 0.586%, n = 8,698), which contains BTS's live CTR on the ALL campaign (0.495%): V1 (descriptive) passes.

**What the interval rules out:** the lower end, +28.9%, means a lift smaller than about +29% is unlikely given this data. The point estimate (+70.8%) is uncertain; the plausible range is roughly +29% to +113%.

![Replay predicted the live algorithm within 6.5%](results/validation_hero.png)

(Chart: `uv run python tools/hero_chart.py`, from `results/validation.json`. The analysis's own chart is `results/validation_chart.png`.)

## Reproduce

Requires `uv` and Python 3.11.

```bash
uv sync
uv run pytest                      # unit tests, all Flagsmith calls mocked
make all-dry                       # whole pipeline on synthetic data, offline, no keys (about 80 s)
```

`make all-dry` generates OBD-shaped synthetic CSVs, then runs build Parquet, Day-0 checks, fit, and dry-run replays (sandbox, aa, validation, main). Random-log replays are guarded by the `prereg` tag, so the pipeline runs in a **temporary copy of the repo with its own throwaway git repo and tag**: the real repository never gets a `prereg` tag. The numbers are meaningless (synthetic clicks); it only proves the plumbing runs. See [`scripts/all_dry.py`](scripts/all_dry.py).

With the real data and Flagsmith (full order and cautions in [docs/RUNBOOK.md](docs/RUNBOOK.md)):

| Stage | Command |
|---|---|
| Download data (413 MB, asks first) | `uv run python scripts/00_download_data.py` |
| Build Parquet | `uv run python scripts/01_build_parquet.py` |
| Day-0 checks | `uv run python scripts/02_day0_checks.py` |
| Fit ranker and BTS replica | `uv run python scripts/03_fit_smart.py` |
| Power analysis, fill PREREG | `uv run python scripts/04_power_and_prereg.py` |
| Flagsmith setup | `uv run python scripts/10_flagsmith_setup.py` |
| Start an experiment | `uv run python scripts/11_start_experiment.py <sandbox\|aa\|validation\|main>` |
| Replay | `uv run python scripts/20_replay.py --experiment <run> [--dry-run]` |
| Refresh Flagsmith results | `uv run python scripts/30_refresh_results.py <run>` |
| Analyse | `uv run python scripts/31_analyse.py <main\|validation\|aa\|aa-study>` |
| Eval proof | `uv run python scripts/41_eval_proof.py --phase <before\|after>` |
| Complete and ship | `uv run python scripts/40_complete_and_ship.py` |
| Explorer app | `uv run streamlit run app/Home.py` |

Keys live only in `.env` (gitignored; template in `.env.example`).

## Pre-registration

The analysis plan is in `PREREG.md` (template: [PREREG.template.md](PREREG.template.md)) and is frozen by the git tag `prereg` before any random-log click is read. After the tag nothing about the hypothesis, metric, windows or decision rule changes. Tag commit: [`986abf0`](https://github.com/YajatGupta07/replay-lab-flagsmith/commit/986abf0245b49e2c86936b1ece0306c23e6de15b).

## Limitations

See [LIMITATIONS.md](LIMITATIONS.md): offline replay, impressions rather than people, 1-in-K sample size, one shop and week, the click-model assumption, and the approximations used.

## Mapping to the judging criteria

| Criterion | Where to look |
|---|---|
| **Use of Flagsmith** | [How Flagsmith is used](#how-flagsmith-is-used): assignment, exposures, conversions, inference, remote config, environments, warehouse, rollout, CLI eval proof |
| **Impact** | Any team with randomised logs can pre-test a change on recorded users before risking live ones; the replay engine is reusable |
| **Creativity** | Real recorded behaviour instead of simulated users, validated against a live run |
| **Demo video** | ⟨link, added after upload⟩ |

## Dataset licence and citation

Data: Open Bandit Dataset, ZOZO, Inc., licensed CC BY 4.0. The raw dataset is **not redistributed** here; download it from the [official source](https://research.zozo.com/data.html). The committed `results/mirror_*.csv` files hold only a derived per-accepted-row record (hashed shopper id, row id, timestamp, position, item, variant, click), which CC BY 4.0 permits with attribution. Code in this repo: MIT ([LICENSE](LICENSE)). Citations: [CITATION.md](CITATION.md).

## Built with

Flagsmith (Experimentation, Python SDK with local evaluation, REST API, CLI), Python 3.11, DuckDB and Parquet, pandas, NumPy, SciPy, Streamlit, Altair, built with [uv](https://docs.astral.sh/uv/).
