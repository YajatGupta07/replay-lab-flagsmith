# Replay Lab: independent project review

Reviewed 2026-11-28, branch `build/replay-lab` at `5b0c1c4` (Tasks 1–3 committed). Scope: the design, build spec, plan, three research notes, all committed code and tests, hackathon fit, and the risks in Tasks 4–13. `uv run pytest -q` gives **53 passed** (that count includes the uncommitted `tests/test_policies.py` from the concurrent Task 4 work). Numbers marked "computed" come from the repo's own `replay_lab/stats.py` functions, run locally with read-only Python.

---

## Executive summary

1. **The headline power claim is wrong.** The design says the MDE is +50%. With the repo's own `mde()` it is **+66%** at one-sided α = 0.05, **+79%** under the decision rule as actually written (`ci_low > 0` means z > 1.96), and roughly **+100% or more** once the planned variance inflation is applied. At the "expected" +31–43% effect, power is only **29–45%**. This has to be fixed before the `prereg` tag.
2. **Validation criterion V1 cannot fail.** Flagsmith's lift CI on about 8.6k identities per arm is about ±0.5–0.65. A replica that is just random would still "pass", so the Flagsmith half of the hero claim can't be falsified. The precise check (IPW) is computed locally, not by Flagsmith.
3. **Cached random slates make acceptance clustered for deterministic policies.** That breaks the binomial assumptions behind the SRM check and the mid-run 5σ "drift abort". It also means the planned A/A study (defined three different ways across the docs) won't measure the right thing.
4. **The committed code is clean and well tested.** I found one real parsing fragility (`strptime` needs fractional seconds; verified in DuckDB 2.0.1), one config design gap (`load_settings` needs keys that don't exist yet at setup time, and its `repr` exposes secrets), and prereg-guard gaps (BTS clicks, a bypass flag, no public remote).
5. **The biggest practical risk is time.** About 30 hours remain for 10 tasks, including a ~12 GB data build, a Flagsmith warehouse that "can take up to a few hours", three live experiments with 5-minute refresh cooldowns, a 4-page app and the video (about 25% of the score). The plan has no schedule and no scope-cut order.

---

## Critical findings

### C1. MDE and power are misstated, and the decision rule is stricter than the power calculation
- **Where:** design §7.3 (lines 206–216), build spec §7.1 (lines 222–227), `replay_lab/stats.py:181-207` (`power_at` and `mde` use one-sided `norm.ppf(1-alpha)`).
- **What's wrong:**
  - **The MDE arithmetic.** About 28.2k accepted rows (14.1k per arm) and pooled p_c ≈ 0.44% give about 62 control clicks. The research note's own rule (`replay_methodology.md` §4.2) says +50% needs about **92** control clicks. Computed with `stats.mde`: **+66.2%** (one-sided α = 0.05).
  - **The rule doesn't match the power α.** Rule 1 asks for `chance_to_win ≥ 0.95` *and* `ci_low > 0`. Flagsmith's CI is lift ± 1.96·SE, so `ci_low > 0` means z > 1.96, which is a one-sided α of 0.025. That makes `chance ≥ 0.95` redundant. At α = 0.025 the MDE is **+79.4%**. Rule 2 (the bootstrap CI must exclude 0) lowers power further.
  - **The variance inflation is misread.** Spec §7.1 inflates n by "the A/A-measured variance factor (expected 1.3–1.5×)". But the 1.31–1.47 in `open_bandit_dataset.md` §5.1 is an **SD** ratio, so the variance factor would be about 1.7–2.2. Computed MDEs at α = 0.025: ×1.3 gives +98%, ×1.5 gives +112%, ×2.0 gives +147%.
    - *Uncertain:* for replayed arms the inflation may be much smaller than for the full-log mean. A deterministic arm's clustered rows all share one item, so item heterogeneity doesn't add variance. Measure it rather than assume it.
  - **Power at the cited expected effects** (computed; n = 14.1k per arm):

    | True lift | one-sided α = 0.05 | α = 0.025 (actual rule) | α = 0.025, n/1.4 |
    |---|---|---|---|
    | +31% | 0.41 | 0.29 | 0.22 |
    | +43% | 0.57 | 0.45 | 0.34 |
    | +60% | 0.75 | 0.64 | 0.50 |
    | +100% | 0.94 | 0.90 | 0.78 |

- **Why it matters:** Goal 1 ("adequately powered for its stated MDE") is not met as designed, and the README/PREREG would state a false MDE. `prob_decisive` in `power.json` would be computed with `power_at` at α = 0.05 and overstate the chance of a decisive result. A judge who checks the numbers will find this.
- **Fix (all before tagging `prereg`):**
  1. Make the rule α-consistent. Either use rule 1 = `chance_to_win ≥ 0.95` and rule 2 = bootstrap **5th percentile** > 0 (both one-sided α = 0.05), or keep `ci_low > 0` and compute power and MDE at `alpha=0.025`. In either case, calculate `prob_decisive` with the same α and include the bootstrap requirement.
  2. Correct design §7.3, §11 and the README text to the computed MDE.
  3. Decide openly on a power trade-off (see Methodology §1):
     - Train `smart` on the concurrent **BTS log** (disjoint rows), as `replay_methodology.md` §5.3 recommends first, and replay the **full week** of the random log. That gives 24.6k per arm, an MDE of **+45%** at α = 0.05 or **+53%** at α = 0.025 (computed). The cost is a weaker "deployable next week" claim.
     - Or keep the time split and pre-register that a null is the likely outcome unless the out-of-sample lift is at least about +80%.
  4. Inflate by the **square** of the measured SD ratio, labelled as such.

### C2. Validation criterion V1 can't discriminate, and design §8.1 understates the interval
- **Where:** design §8.1 (line 236: "roughly ±21% relative") and §8.2 V1 (line 240); build spec §10.6 (line 451).
- **What's wrong:**
  - **The interval is far wider than stated.** With about 8.6k identities per arm and p_c = 0.35%, Flagsmith's lift CI is about **[−0.25, +1.05]** at a true +40% (computed with `flagsmith_inference`). For random vs random it is **±0.505**.
  - **So V1 passes even for a useless replica.** A replica identical to random would still contain 0.43 in its CI. The "±21%" figure is the research note's *absolute-CTR* SE for **17,179** rows (both arms on all rows), not the lift CI for a 50/50 split.
  - **There is a unit mismatch.** V1 compares a *ratio* (1.43) with a CI on *lift* (ratio − 1). Spec §10.6 repeats the wording, which invites an off-by-one bug in `validation_report`.
- **Why it matters:** The pitch says "the method reproduces what really happened". The Flagsmith pathway contributes nothing falsifiable, and the precise evidence (V2, IPW) is computed outside Flagsmith. Design §8.2 says V3 "closes the trivially agrees loophole", but V1 is still trivially true.
- **Fix:**
  1. Redefine V1 on the **absolute** `bts_replica` arm CTR from Flagsmith (`sum/n`, with a Wilson or bootstrap CI) against live BTS CTR, and compare `lift` with `ratio_live − 1` explicitly in code and tests.
  2. Increase n for the Flagsmith validation by **pooling all three campaigns**. Ground truth exists for Men and Women too. That gives about 24.6k per arm and roughly ±17% on the arm CTR. The identity budget becomes about 49k + 28k + 0.5k sandbox ≈ 78k, which fits under 100k if the Flagsmith A/A is dropped or kept small.
  3. In the docs and video, label each number with its source: "Flagsmith replay" (wide) vs "IPW, computed locally" (precise).

### C3. The schedule and critical path don't fit the deadline
- **Where:** plan §18 (no schedule), Task 13; `Now.md` deadline 2026-11-29 20:00 IST.
- **What's wrong:** Ten tasks remain:
  - Data: 413 MB download, about 11.75 GB extract, conversion of a 6.3 GB CSV with a full sort.
  - Flagsmith: the warehouse's first event "can take up to a few hours" (`flagsmith_sdk_api_cli.md` §4), there is a 300 s 403 cache, and results refresh is limited to once per 5 minutes.
  - Runs: sandbox, A/A, validation and main, each with refresh, reconcile and analyse.
  - Deliverables: a 4-page Streamlit app, README/LIMITATIONS/CITATION, a Makefile dry-run, and the video.
- **Why it matters:** The video is about a quarter of the score. The plan only reaches it at the very end, and any Flagsmith surprise (CLI v2.0.0 was released 3 days ago; several [VERIFY] REST fields remain) cascades.
- **Fix:**
  1. **Now, in parallel with Task 4:** do M1–M3, create the environments, enable the managed warehouse and send one probe event per environment. The warehouse clock then runs while the data builds.
  2. Pre-decide the cut order:
     - Flagsmith A/A → local only.
     - Streamlit → Results and Validation pages (or static charts).
     - `make all-dry` → optional.
     - The sandbox can be merged with the A/A run.
  3. Timebox: data and prereg by about T+8 h, live runs by about T+18 h, keep at least 5 h for the video.

---

## Important findings

### I1. Clustered acceptance breaks the SRM and drift-abort assumptions
- **Where:** spec §9.4 (line 370, "abort if accepted/scanned deviates from 1/K by > 5σ"); plan Task 8 step 7 (line 362); design §7.3 SRM guardrail; `stats.srm_pvalue` (`stats.py:88-96`, which assumes binomial counts).
- **What's wrong:** The research found the "random" slates were cached. In 5.5 minutes there were 252 slates but only 45 distinct ones, shown about 5–10 times each over 10–200 s (`open_bandit_dataset.md` §5.1).
  - A **deterministic** policy (`smart`) accepts *every* row of a matching cached slate, so treatment acceptances arrive in lumps.
  - The per-row-seeded `RandomPolicy` doesn't.
  - Rough estimate (*uncertain*, depends on real cache lengths): the treatment-count variance is inflated by about 3×. That turns SRM's p < 0.001 into roughly a 2–3% false-alarm rate. A 5σ binomial drift check becomes roughly a 3.4σ check, and if it is evaluated continuously over 1.5M rows the chance of a false mid-run abort is non-trivial.
- **Why it matters:** A false abort happens *after* exposures have been sent. A false SRM flag invites a post-hoc "investigation" that looks like p-hacking.
- **Fix:**
  - Replace the mid-run statistical abort with an **offline, click-free pre-flight check**. Policies are deterministic or seeded and logged items are known, so before any live run compute each policy's exact match rate per campaign and position against 1/K (prereg-safe, since it reads no clicks). Keep a cheap hard check mid-run (e.g. 0 accepts after N rows).
  - On Day 0, measure cluster size (runs of identical (item, position) within the cache window; no clicks needed).
  - Compute SRM with a cluster-robust variance (block bootstrap of n_t − n_c), and report the naive chi-squared only as a diagnostic.

### I2. The A/A study is defined three incompatible ways and none measures the right thing
- **Where:** design §8.3 (line 248, "500 re-randomisations of the replay assignment"); spec §10.4 (line 435, "main replay logic with fresh assignment salts"); plan Task 9 (line 418, `aa_rerandomisation(mirror_rows, ...)`).
- **What's wrong:**
  - Re-salting the **main** run keeps the true smart-vs-random effect, so chance_to_win won't be uniform.
  - Permuting labels on **mirror rows** (accepted rows only) is a trivial permutation test on independent rows. It tests nothing about acceptance or clustering.
  - A random-vs-random A/A has no clustered arm, so its `variance_ratio` can't stand in for the smart arm's.
- **Performance:** a naive implementation (500 × 1.5M rows × per-row `default_rng`) would take hours.
- **Fix:**
  - Define the A/A as re-running acceptance plus assignment over the raw window rows with fresh salts, for (random_A vs random_B) *and* (smart vs smart).
  - Precompute each row's policy items once. Only the assignment hash changes per run, and only the ~2/K rows that match a policy matter (about 56k), so it vectorises to seconds.

### I3. Timestamp parsing aborts if any timestamp lacks a fractional part
- **Where:** `replay_lab/data.py:181` (`strptime(ts_raw, '%Y-%m-%d %H:%M:%S.%f%z')`).
- **Evidence (verified locally, DuckDB 2.0.1):** `'2019-11-24 00:00:34+00:00'` raises `InvalidInputException`. `'…'::TIMESTAMPTZ` parses both forms.
  - If the CSVs were written row by row with Python `str(datetime)`, about 1 row in a million (about 26 across 26.7M rows) would have no `.ffffff`.
  - *Uncertain:* if they were written by pandas from a datetime64 column, the format is uniform. The research prefixes only saw fractional timestamps.
- **Why it matters:** The build fails loudly (good), but only after minutes of a 6.3 GB parse, on deadline day.
- **Fix:** Use `ts_raw::TIMESTAMPTZ`, or `coalesce(try_strptime(ts_raw, fmt1), try_strptime(ts_raw, fmt2))`, and then assert there are no NULLs so failures still raise. Add a fixture row without microseconds.

### I4. `load_settings` can't support the setup stage, and `Settings` leaks secrets in repr
- **Where:** `replay_lab/config.py:47-61` (every key except `OBD_DIR` is required); `config.py:32-44` (the default dataclass `repr`); plan Task 7 step 3 (line 330).
- **What's wrong:**
  - `10_flagsmith_setup.py` *creates* the environments whose keys fill `FS_*_KEY`, so at that point only `FLAGSMITH_API_KEY` and `FLAGSMITH_ORG` exist. `load_settings()` raises `KeyError`.
  - `print(settings)`, a logged object or a traceback with locals would show the org API key and server keys.
- **Fix:** Add `load_settings(required: Iterable[str])` with per-stage required sets, and use `field(repr=False)` on secret fields (or a custom `__repr__` that masks them).

### I5. The setup script prints secrets to stdout
- **Where:** plan Task 7 step 3 ("prints the client and server keys **once** for Yajat to paste into `.env`").
- **Why it matters:** stdout lands in the agent transcript, terminal scrollback and possibly the screen recording for the video. Server keys (`ser.…`) allow full flag evaluation and event writes.
- **Fix:** Write the keys straight into `.env` (already gitignored) with `os.chmod(0o600)`, print only a masked suffix, and never echo them in scripts used on camera.

### I6. Prereg-guard gaps and weak tamper evidence
- **Where:** `replay_lab/data.py:230-231`, `replay_lab/guards.py:16-27`, plan Task 13 step 4 (line 523, "if a remote exists"); `git remote -v` is empty today.
- **What's wrong:**
  - **(a)** Only the `random` policy is guarded. BTS replay-window clicks reveal per-item CTRs for Nov 27–30, which is exactly what decides smart vs random.
  - **(b)** `allow_replay_clicks=True` is an unconditional bypass, and plan Task 8's `iter_rows(..., allow_replay_clicks)` exposes it.
  - **(c)** Raw `read_parquet` / `pd.read_parquet` reads bypass the guard. Examples: fitting SQL ("all aggregation runs in DuckDB SQL"), and the Streamlit Shopper page, which displays "whether it was clicked" for any row and is planned to be built *in parallel*, i.e. possibly before prereg.
  - **(d)** A local lightweight tag (and commit dates) can be moved or forged. Without a public push, judges can't verify the order.
  - **(e)** Before preregistration the team already looked at the full-week 10k public samples (which contain replay-window clicks), third-party full-data results (zr-obp #208, ope-checks) and Table 1 CTRs.
- **Fix:**
  - Extend the guard to `bts` replay-window clicks (D8 needs counts only), and delete the bypass parameter (or make it require the tag anyway).
  - Route app and fitting reads through `load_window`.
  - Create the public GitHub repo now and push the `prereg` tag before the main replay. Record the tag SHA, the push time and the experiment's `started_at` in `decision.json`.
  - Add a one-paragraph "what we had already seen" disclosure to PREREG.

### I7. Checkpoint and mirror can drift from what Flagsmith actually received
- **Where:** spec §9.6 (lines 379–382), plan Task 8 (lines 353–363), the `test_resume_skips_processed_rows` design.
- **What's wrong:** If the checkpoint and mirror advance per row but events are buffered (up to 2,000) and a crash happens before the flush, resume skips rows whose events were never delivered. Flagsmith then undercounts and reconciliation fails without a clear cause.
- **Fix:** Advance the checkpoint and append the mirror **only after a successful `flush_events()`** (keep pending rows in memory), and test the case where events are lost before the flush.
- **Also:** detecting health from SDK log strings ("dropped", 401/403) is fragile. Read the exact messages in the installed `flagsmith` 6.7.0 source, write tests against those literal strings, and pin `flagsmith==6.7.0`.

### I8. The eval proof proves less than it claims
- **Where:** design §7.4 (line 225), spec §11.2 (lines 464–466), plan Task 10.
- **What's wrong:** After Complete, Flagsmith rewrites the environment default to the winner for **everyone** (`flagsmith_sdk_api_cli.md` line 197). "25/25 return the shipped value" would be true for *any* identifier, including ones never in the experiment.
- **Fix:** Make it a **before/after** proof on the same 50 identifiers:
  - Before Complete, `flagsmith eval` returns mixed values that **match the mirror's recorded variant for each identifier**. This also shows Flagsmith's assignment is the one the replay used, which is strong "Flagsmith is load-bearing" evidence.
  - After Complete, all return the shipped value. Add a retry/wait for Edge propagation.

### I9. The hero moment and the decision are carried by local numbers
- **Where:** design §2.4 and §9 (video shots 4–5), §8.1.
- **What's wrong:** At the stated power, the main Flagsmith verdict is more likely inconclusive than decisive. The precise validation (V2/V3) is IPW computed in `stats.py`. The demo risks reading as "Flagsmith said inconclusive; my code said validated", which runs into the organisers' line: "Delete Flagsmith … if it behaves identically you have not scored". The `--dry-run` HashAssigner mode literally runs the pipeline without Flagsmith.
- **Fix:**
  - Put Flagsmith's own scorecard (absolute CTRs from `sum/n`, lift, CI) on screen first.
  - Show the formula reproduction (`formula_matches_flagsmith`) and the reconciliation as proof that Flagsmith computed the result.
  - Use the pooled validation (C2) so the Flagsmith interval is meaningful.
  - Use the before/after eval (I8).

### I10. The affinity boost is underspecified and its leakage test is weak
- **Where:** spec §6.3 step 4 (lines 198–201), D6 (line 165), design §7.2.
- **What's wrong:**
  - **`n_aff` is ambiguous.** The text says "rows with affinity > 0", which could mean rows where the *shown* item's affinity is > 0 (about 0.08% of rows, so roughly 900 rows and about 5 clicks in the train window) or rows with *any* affinity > 0 (about 4.5%, so about 50k rows). Under the second reading the 2000 pseudo-count does nothing, and `m` is driven by about 5 clicks of noise.
  - **D6 is weak.** Spearman ρ > 0.8 on 3 daily points just means "strictly increasing", which pure noise produces 1 time in 6.
  - **The research's best leakage test isn't in the plan.** That test (`replay_methodology.md` §5.3b) asks whether P(aff_shown > 0 | click) is much greater than P(aff_shown > 0 | no click) on train-window rows.
  - **The boost rarely changes the slate**, so `smart` is in practice greedy popularity.
- **Fix:**
  - Define `n_aff` as rows with `aff_{item_id} > 0`.
  - Add the self-inclusion / click-conditional test to Day 0, and require it for `USE_AFFINITY`.
  - Report the share of rows where the boost changes the slate.
  - Describe the variant honestly as "popularity ranker with an affinity boost".

### I11. Time-zone dependence of hour and day buckets
- **Where:** `replay_lab/data.py:142-146` pins UTC, but only for connections made through `connect()`.
- **Evidence (verified):** a plain `duckdb.connect()` on this machine returns TIMESTAMPTZ values in `Asia/Kolkata` (+05:30).
- **Why it matters:** `date_trunc('hour'|'day', ts)` on TIMESTAMPTZ uses the session zone. Any code path (fitting, an app page, a notebook) that uses a raw connection, or converts to local pandas times, buckets BTS hours **30 minutes off** and days 5.5 hours off. That silently misaligns `BTSReplica` buckets with the replay rows and weakens V2.
- **Fix:** Compute buckets from the UTC epoch in one helper, used by both fitting and `BTSReplica`, and add a test that runs with `TZ=Asia/Kolkata`.

---

## Minor findings

- **M1. Doc paths point at untracked folders.** The design header (line 7) and the spec header (line 5) cite `research_notes/Replay Lab build research/`, which is untracked. The committed copies are in `docs/research/`. Fix the links.
- **M2. Public-repo optics.** Design §2 ("goal is to **win** Track 01", the competitor survey, "What judges reward" and how the project "scores") will be public. Consider moving the strategy content to the untracked `reports/` folder before submission.
- **M3. The mirror's "anonymised" `identity_sha` is reversible** (identifiers are `main-{campaign}-{row_id}`, which can be enumerated). There is no personal data anyway. Commit `campaign, row_id` openly so judges can re-join the public dataset and check every accepted row. That is more credible than a pseudo-hash, and it makes the gitignored identifier file unnecessary.
- **M4. Conversion cost.** `csv_to_parquet` (`data.py:178-188`) does a full `ORDER BY` over 12.4M × 90 columns, even though the files are already sorted (research §2.1). DuckDB spills to `.tmp` in the **current directory** (verified default `temp_directory='.tmp'`, `memory_limit` 19.1 GiB on this 24 GB Mac), which is the repo root and not gitignored. BTS affinity columns are never used.
  - **Fix:** project only the needed columns for BTS; check sortedness and skip the sort; `SET temp_directory='data/tmp'`; add `.tmp/` to `.gitignore`; delete each extracted CSV after conversion (the disk check only runs at download time).
- **M5. Spec §10.6 says "three bars" but lists four.**
- **M6. Small gaps in `data.py`.** `item_context_to_parquet` (`data.py:194-206`) doesn't validate its header. `download_zip` raises a bare `KeyError` when `Content-Length` is missing (`data.py:58`). Neither matters much.
- **M7. `.gitignore` gaps.** It lacks `.tmp/` and `.env.*`. It does ignore `.superpowers/`, so reviews and SDD notes like this file won't be committed (fine).
- **M8. Threshold edge.** The decision uses `≥ 0.95` while Flagsmith's "winning" uses `> 0.95`. This is irrelevant once rule 1 is redefined (C1).
- **M9. Row-count expectation.** `scripts/01_build_parquet.py:17` expects bts/all at about 12.17M, while the research supports about 12.36–12.43M (+1.5–2%). That's within the D1 3% tolerance, but note it in the manifest.
- **M10. Bootstrap skipped draws.** `block_bootstrap_lift_detail` skips draws with zero control clicks (`stats.py:136-138`). This is negligible at about 60 clicks but biased for small runs (sandbox). Record `draws_skipped` in `decision.json` (it is already returned).

---

## Methodology concerns (beyond the findings above)

1. **The time-split decision was made on the wrong MDE.** Design §12 decision 2 accepts "some power" loss for a deployability claim. The real cost is +45% vs +66% MDE at α = 0.05 (+53% vs +79% under the current rule). Revisit this trade-off with the right numbers. Options:
   - **(a)** BTS-log training plus a full-week replay: an honest "out-of-sample rows, same period" claim, with the best power.
   - **(b)** Keep the time split and pre-register a likely null.
   - **(c)** Add a pre-registered *secondary* analysis comparing the smart arm with the full-log random CTR. The control value is known from about 6.4k replay-window clicks rather than about 62, which roughly halves the required n. Label it clearly as a local analysis.
2. **The out-of-sample effect estimate will be noisy.** Fit on Nov 24–25 and IPW on Nov 26 means about 7k matching rows across campaigns and roughly 40–50 smart clicks, so the lift CI is about ±30% or wider. Pre-register how it is used (it informs, it does not gate), and report its CI next to `prob_decisive`.
3. **Pooling campaigns is fine.** Each campaign's accepted share is rows_c/K_c in both arms, so the pooled lift is a fixed-weight average with no Simpson's-paradox risk. State the estimand ("traffic-weighted CTR across campaigns") in PREREG.
4. **The BTS item-CTR estimates are confounded by time, not by user.** BTS shows items more when their recent CTR is high and over-samples some hours. This is mild, but either weight by hour or note it. Pooling with the random log helps.
5. **Replica traffic weighting.** V2 assumes the random:BTS traffic ratio is stable by hour (the research flags this in §3.2). Add the hourly ratio to D8, and weight the hourly IPW by BTS hourly traffic if it varies.
6. **Validation reuses replay-window random rows.** This is acceptable, as the design argues. But V2's ±10% threshold is a point-estimate rule, and the third party's All ratio of 0.948 (0.867–1.033) suggests about a 5% gap is plausible. Pre-register what happens if the estimate is within 10% but the CI crosses the band.
7. **Item-position model.** In replay the other two slots hold random items, not the policy's. Say this one more time where the main result is reported, not only in LIMITATIONS.

---

## Hackathon-scoring gaps

| Criterion | Current plan | Gap | Cheap lift |
|---|---|---|---|
| **Use of Flagsmith** | Flag with variants, experiment, metric, warehouse, results API, Complete with rollout, CLI eval | The decisive numbers (IPW, bootstrap) are local. The eval proof is trivially true after Complete (I8). Dry-run mode shows the pipeline runs without Flagsmith. | Before/after eval matched to the mirror. Formula reproduction to 1e-6 on screen. Flagsmith scorecard as the hero frame. Make the flag **value** carry the version (e.g. JSON `{"policy":"smart","artifact_sha256":"…"}`) so "versions behind a flag" is literal. |
| **Impact** | "Pre-test a variant on recorded users" | Most teams lack uniformly-random logs. The engine is OBD-specific, with no generic input schema. | A short "how to adopt" section: log a small ε-random slice with propensities. A generic CSV contract (`ts, unit_id, item, position, propensity, reward`) for the replay engine. |
| **Creativity** | Strong (no other replay/bandit entries found) | None | Keep the "one deterministic proof moment" crisp. |
| **Demo video (~25%)** | Shot list exists, at the end of the critical path | Likely null main result; statistics-heavy; risk of being squeezed by time | Script the 1-sentence takeaway for both outcomes now. Record Flagsmith UI segments as runs happen. Reserve at least 5 h. |
| **Track 01: one experiment done well** | Main plus validation plus A/A plus sandbox | Three experiments dilute "one" | Present main as *the* experiment and validation as the calibration of the instrument. Make the Flagsmith A/A optional. |
| **Clear hypothesis** | Yes | "Learned ranker" oversells greedy popularity (I10) | Name it honestly. |
| **Metric from real events** | Recorded real clicks, replayed | A judge may read "a script sends events" as scripted traffic | Say "recorded human clicks, replayed through the SDK" on the first screen, and show a real row. |
| **Results you can explain** | Intervals, power, A/A | MDE misstated (C1), V1 unfalsifiable (C2) | Fix both before prereg. |

---

## Plan risks still ahead (Tasks 4–13)

- **Free-plan limits.** "Users in experiments ≤ 100k": the counting method is [UNVERIFIED], probably distinct exposed identifiers. The current budget (about 52.5k) is safe. The pooled validation (C2) brings it to about 78k without the Flagsmith A/A. API requests (50k/month): local evaluation costs one document fetch per 60 s plus event batches, so this is fine. But **don't** use remote `get_experiment_flag`, which persists identities and costs one request each.
- **Warehouse and events.** You must create the warehouse, wait 5 minutes or more, *then* build the SDK client (a 403 permanently disables events for that client). Status "connected" can take hours, but ingestion works once the connection exists. Start this today (C3).
- **Event timestamps.** The SDK stamps `now`, and results count only `[started_at, now)`. Because exposure and conversion come from the same process, same-millisecond timestamps count, which is fine. Never pre-send events before `start`. The probe uses `enable_events=False` (good).
- **Exposure semantics.** Results match exposures on `feature_name`, not experiment id. Never reuse a feature across runs in the same environment while a window is open. The plan keeps separate features (good).
- **CLI v2.0.0 and REST [VERIFY]s.** Unverified items: `feature variant add --key --weight 0` (#9154 workaround), the warehouse POST body, and the Complete payload field names (`rollout_variant`). Have REST fallbacks ready in `flagsmith_api.py`, and write the sandbox step to verify each one.
- **Performance.** Main, validation and A/A replays are fine in Python (minutes). The 500-run A/A study needs vectorising (I2). `BTSReplica` per-row `rng.choice(p=…)` over 1.37M rows takes about 1–3 minutes, which is fine.
- **Memory.** The DuckDB sort of bts/all spills to disk. That is fine on this 24 GB Mac with 807 GB free, but slow (M4). Fitting and Day-0 aggregations are fine in SQL.
- **Drift abort** is likely to false-trigger on the smart arm (I1). Move it offline.
- **Analysis code.** `refresh_and_wait` sleeps 60 s on a 429, against a 5-minute cooldown. That's acceptable, but log the number of attempts. Results are null until each arm has at least 50 identities and 5 conversions. The sandbox at 20%/30% conversion on 500 identities is fine.
- **Time zones and buckets** (I11). **Timestamp parsing** (I3).

---

## Top 10 improvements, ranked by impact per effort

| # | Improvement | Effort | Impact |
|---|---|---|---|
| 1 | **Fix the power maths and make the decision rule α-consistent** (C1): one-sided rule, `prob_decisive` at the same α including the bootstrap, SD² inflation, corrected text | 30–45 min | Prevents a false headline claim; must happen before `prereg` |
| 2 | **Start the Flagsmith account, environments and warehouse now, and write the scope-cut order** (C3) | 15 min of decisions, then waiting | Removes the biggest schedule risk |
| 3 | **Decide the power trade-off** (BTS-trained plus full-week replay, or an honest pre-registered null) (Methodology §1) | 30 min of thought, ~1 h of code changes | Main result goes from ~45% to ~70%+ power at +43% (option a) |
| 4 | **Before/after eval proof matched to mirror variants** (I8) | 30 min | Turns a trivial proof into the best "Flagsmith is load-bearing" moment for the video |
| 5 | **Redefine V1 on absolute CTR, fix the ratio/lift units, pool validation over 3 campaigns** (C2) | 1 h | Makes the Flagsmith half of the hero claim falsifiable |
| 6 | **Public GitHub repo plus pushed `prereg` tag, tag SHA in outputs, prior-exposure disclosure** (I6) | 15 min | Verifiable pre-registration; strong credibility signal |
| 7 | **Timestamp parse fix** (I3) and **UTC bucket helper with a TZ test** (I11) | 20 min | Avoids a failed 6 GB build and a silent validation bias |
| 8 | **Offline click-free acceptance pre-flight replacing the 5σ mid-run abort; cluster-robust SRM** (I1) | 1 h | Avoids false aborts after events are sent; more honest diagnostics |
| 9 | **Per-stage `load_settings`, `repr=False`, keys written to `.env` not stdout; checkpoint and mirror only after flush** (I4, I5, I7) | 45 min | Security, plus correct reconciliation after a crash |
| 10 | **Honest variant naming plus click-conditional affinity leakage test; flag value carries the artifact SHA; "how to adopt" section** (I10, scoring table) | 45 min | Better Track 01 "clear hypothesis" and Impact scores at low cost |
