# Replay Lab: spec amendment 1 (binding; overrides the design, build spec and plan where they conflict)

**Date:** 2026-11-28
**Source:** the whole-project review (`.superpowers/reviews/project-review.md`) and the additions research (`.superpowers/reviews/additions-research.md`)
**Approved by Yajat:**
- train on the BTS log and replay the full week;
- add the ranker parameters as a Flagsmith remote-config flag.

The remaining items are technical fixes ruled by the controller.

## A. Main experiment redesign (power)

**Problem.** The design claimed MDE ≈ +50%. Correct values:
- +66% at one-sided α = 0.05;
- **+79% under the stated decision rule**, because `ci_low > 0` means two-sided z > 1.96, which makes `chance_to_win ≥ 0.95` redundant;
- the variance factor must be the *squared* SD ratio (≈ 1.7–2.2), not 1.3–1.5.

### A1. Windows (replaces spec §4 and design §6.2)
- **`smart` training data:** the **BTS log only**, all three campaigns, full week `[2019-11-24, 2019-12-01)`. BTS chose items without using user features, so per-item click rates are not confounded by users.
- **Main replay:** the **random log, full week, all three campaigns**, `[2019-11-24, 2019-12-01)`.
- **Config constants:**
  - `TRAIN_START = "2019-11-24"`, `TRAIN_END = "2019-12-01"` (BTS log);
  - `REPLAY_START = "2019-11-24"`, `REPLAY_END = "2019-12-01"` (random log);
  - `VAL_START`, `VAL_END` unchanged;
  - `FIT_INNER_END = "2019-11-30"` (out-of-sample estimate: fit on BTS Nov 24–29, evaluate on BTS Nov 30).
- **Honest framing for the README:** "a ranker trained on a separate concurrent traffic split (the BTS arm), evaluated on the randomised arm". This is like a live system with a holdout. It is not a time-split forecast.

### A2. Prereg guard (replaces spec §0.3 and §5.3)
- Before tag `prereg`, nothing may read `click` from **any random-policy row** (the whole random log is now replay data). BTS-log clicks are allowed, because they are training data.
- `allow_replay_clicks=True` is removed from all non-test code paths. Only the post-prereg analysis may pass it, and only after `require_prereg()`.
- Disclose in `PREREG.md`: "the 10k-row public samples and a ~790-row prefix of the full random/all and bts/all files were inspected during design (schema and propensities only, plus their sample CTRs)."

### A3. Fitting changes (replaces spec §6.3 steps 1, 2, 4 and the out-of-sample estimate)
1. **Position multipliers from the BTS log, within item:**
   `pos_mult[p] = Σ_i clicks_{i,p} / Σ_i imps_{i,p} · ctr_i`, where `ctr_i = Σ_p clicks_{i,p} / Σ_p imps_{i,p}`.
   Comparing positions within each item removes BTS's item-by-position selection. Normalise so that the impression-weighted mean of `pos_mult` is 1.
2. **Item scores** from BTS rows only (effective impressions use `pos_mult`), then Beta empirical-Bayes shrinkage, as before.
3. **Affinity multiplier from the BTS log:** `m_aff = CTR(aff_shown > 0) / CTR(aff_shown = 0)`, shrunk with `n_aff` = the number of BTS rows where the *shown* item's affinity is > 0 (pseudo-count 2000).
   - D6 leakage check: the daily rate of `aff_shown > 0` **and** daily CTR given affinity, both over the BTS log. Drop the boost if either rises steadily (Spearman ρ > 0.8 over 7 days **and** a > 20% rise).
4. **Out-of-sample estimate:**
   - fit on BTS Nov 24–29;
   - evaluate on BTS Nov 30 with **self-normalised IPW** using the logged `propensity`, clipped below at 1e-4;
   - compute it for `smart` and for `random` (π = 1/K);
   - report it as *indicative only*, because BTS propensities are noisy.
   It feeds `prob_decisive`, together with the published BTS/random ratios (1.31–1.43) as a reference effect.

### A4. Decision rule and power (replaces design §7.3 and spec §7.1)
- **Rule** (both conditions required):
  1. Flagsmith `ci_low > 0` for `smart`. This is two-sided 95% and implies chance_to_win ≥ 0.975. Report `chance_to_win` but don't use it separately.
  2. The time-block bootstrap 95% CI excludes 0.
- **Power:** `mde(n, p_c, alpha=0.025, power=0.8)`. Report both raw and inflated values, where inflated = n divided by the **squared** SD ratio measured in the local A/A study.
- **Expected accepted rows per arm:** Σ_c rows_c / K_c / 2 ≈ (1.374M/80 + 0.453M/34 + 0.865M/46) / 2 ≈ 24.6k.

## B. Validation fixes (replaces design §8.1–8.2 and spec §10.6)
- **Flagsmith validation replay:** ALL campaign only, to keep the identity quota, full week, `random` vs `bts_replica`. This check is **visible and descriptive, not discriminating.**
- **V1** (descriptive, reported, not a pass/fail claim of discrimination): BTS's live absolute CTR (ALL) lies inside the 95% interval of Flagsmith's `bts_replica` absolute CTR (`sum/n`, Wilson interval).
- **V2:** the local IPW estimate of `bts_replica`'s CTR, **pooled over all three campaigns** (impression-weighted), is within ±10% of BTS's live pooled CTR, with a block-bootstrap CI.
- **V3:** the V2 IPW 95% CI excludes the random log's pooled CTR.
- **Ratio vs lift:** compare like with like. The live ratio 1.43 corresponds to lift 0.43. All charts use absolute CTRs.

## C. A/A (one definition; replaces design §8.3, spec §10.4 and plan Task 9 `aa_rerandomisation`)
- **Flagsmith A/A:** `aa_check`, random vs random, ALL campaign, **Nov 24–25 only** (about 4.9k accepted). It is a pipeline and engine sanity check: expect the interval to span 0.
- **Local A/A study** (no Flagsmith, no clicks needed before the prereg tag *only if* run on BTS rows; otherwise it runs after the tag):
  1. On the **main replay's accepted rows** (after the tag), re-randomise variant labels **at the 10-minute-block level**, 1,000 times.
  2. Recompute Flagsmith's formula for each run, plus the row-level vs block-level SE ratio.
  3. Report the share of runs with `ci_low > 0`, which is the decision rule's real false-positive rate, and the SD ratio, whose square gives the inflation factor.

  Vectorise it: per-block sums, then a permutation of block labels. It must finish in under 1 minute.
- **Peeking illustration** (optional, post-run, exploratory): on the same permutations, how often a sequential "stop when chance_to_win ≥ 0.95" rule would have declared a false winner. This relates to Flagsmith issue #9135.

## D. Acceptance and SRM (replaces spec §9.4's 5σ abort)
- Cached random slates make acceptance clustered for a deterministic ranker, so a binomial 5σ abort mid-run is invalid.
- **Pre-run offline acceptance check** (click-free, allowed before the tag): for each run, compute the acceptance rate per policy over all rows, using logged items only. Each must be within 1/K ± 10% (relative). The replay refuses to start otherwise.
- **Live guard during the replay:** abort only on a gross deviation (accepted/scanned outside [0.5/K̄, 1.5/K̄] after 200k rows), which catches indexing bugs.
- **SRM:** report it with a block-level permutation p-value (from the local A/A machinery), plus the naive chi-squared labelled as such.

## E. Remote-config ranker parameters (approved addition)
- **New feature `smart_ranker_params`**, a standard (non-multivariate) flag, enabled, in environment `experiment`. Its value is a JSON string `{"version": 1, "sha256": <sha of the canonical artifact JSON>, "campaigns": {campaign: {"scores": [...], "m": float, "use_affinity": bool}}}`.
  - Measure the size and assert it is ≤ 20,000 bytes. Round scores to 6 significant digits; the SHA is computed over the rounded canonical JSON.
- **Setup:** after `PREREG.md` is filled, the setup script writes the flag value from `artifacts/smart_ranker.json`, using the same canonicalisation. `PREREG.md` records the SHA.
- **Replay:** `SmartRanker` parameters are **read from Flagsmith** (local evaluation of `smart_ranker_params` through the same SDK client), and the SHA is verified against `PREREG.md` and the artifact. Any mismatch aborts.
- **README and video:** "the ranker's parameters live in Flagsmith; the experiment flag decides who gets the ranker, and the remote-config flag decides what the ranker is."
- **Changing the value mid-experiment is forbidden.** The replay re-checks the SHA at start and end.

## F. Technical fixes (controller rulings)
1. **`data.py`:** parse timestamps with `CAST(timestamp AS TIMESTAMPTZ)` on a UTC-pinned connection, which accepts both with and without fractional seconds. Add a test with a no-fraction row.
2. **`config.py`:**
   - `Settings.__repr__` masks secrets (show only the last 4 characters).
   - `load_settings(required: Iterable[str] | None = None)` only enforces the keys a script needs. `scripts/10_flagsmith_setup.py` requires only `FLAGSMITH_API_KEY` and `FLAGSMITH_ORG`.
3. **Setup scripts never print keys.** They write newly created environment keys directly into `.env`, appending or replacing lines, with file mode 600. They print only "wrote FS_…_KEY to .env".
4. **Checkpoint and mirror advance only after a successful `flush_events()`.** Mirror rows are buffered and written after each flush.
5. **Every DuckDB connection pins UTC.** Use `data.connect()` everywhere. Bucket keys use `date_trunc` under UTC, and a test runs with `TZ=Asia/Kolkata`.
6. **Explorer app:** reads data only through `load_window`, so the guard applies. The Shopper page doesn't show random-log clicks before the tag.
7. **Eval proof:** run `flagsmith eval` on the same 25 identities per arm **before** Complete (the outputs must match the mirror's variants) **and after** Complete (all must match the shipped value). Show both in the video.
8. **Pre-registration anchoring (minimal; the research suggestion was not selected as a separate feature):** the experiment `hypothesis` field contains the PREREG commit SHA. A git remote should be pushed before the replay so the tag's time is public; Yajat decides whether to push.

## G. Identity budget (replaces spec §9.8)

| Run | Accepted (approx.) |
|---|---|
| sandbox | 0.5k |
| aa (ALL, 2 days) | 4.9k |
| validation (ALL, full week) | 17.2k |
| main (3 campaigns, full week) | 49.3k |
| **Total** | **≈ 72k**, under 100k |
