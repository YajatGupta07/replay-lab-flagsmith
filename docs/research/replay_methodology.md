# Replay Lab: statistical methodology research notes

Written 2026-11-28. Scope: running a Flagsmith A/B experiment over recorded Open Bandit Dataset (OBD) impressions using Li et al. (2011) replay.

Labels used below:
- **[FACT]**: stated in the cited source. I read the source text myself, either the PDF text or the code.
- **[MEASURED]**: computed by me on the public 10,000-row OBD sample (`obd/random/all/all.csv`, `obd/bts/all/all.csv` in zr-obp). Small sample, so treat these as indicative only.
- **[INFERENCE]**: my own reasoning. Verify before relying on it.

---

## 0. Headline findings (read this first)

1. **Flagsmith's "Bayesian" engine is a normal approximation, not a Beta-Binomial.** The current kernel is `api/experimentation/stats.py` (commit 44c2b691, 2026-06-16). It computes:
   - lift = (mean_t - mean_c)/mean_c
   - a delta-method standard error (SE) of that ratio
   - CI = lift ± 1.96·SE
   - chance_to_win = Φ(lift/SE)
   - SRM = chi-squared p-value, flagged when p < 0.001

   In effect it is a flat-prior normal posterior on lift. "Chance to beat control > 95%" is therefore exactly a **one-sided z-test at α = 0.05**. [FACT] https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/stats.py

   The older trait-based endpoint `api/app_analytics/experiments.py` does use Beta(1,1) priors with 10k Monte Carlo draws plus a G-test, but that is not what the new Experimentation scorecard uses. [FACT] https://github.com/Flagsmith/flagsmith/blob/main/api/app_analytics/experiments.py
2. **Power is the binding constraint.** ALL campaign, Random log:
   - 1,374,327 rows, CTR 0.35%, K = 80.
   - A 50/50 split gives about **8,590 accepted identities and about 30 clicks per arm**.
   - The minimum detectable effect (MDE) at 80% power is about **+120% relative lift**.
   - A +20% lift is detected only about 17% of the time.

   Ways to get more power: pool the 3 campaigns (MDE about 45%), or replay both arms on all rows (MDE about 68%, with caveats). See §4.
3. **Per-(impression, position) replay is exactly what OBP's own `ReplayMethod` does.** It matches on `action_dist[i, a_i, position_i] == 1` and is valid under the item-position click model that the OBD authors themselves assume. Whole-slate replay is impossible here: the acceptance probability is 1/(80·79·78) ≈ 2×10⁻⁶, so you would expect **about 0.9 accepted slates** in the whole ALL Random log. [FACT + computed]
4. **Under uniform logging, the acceptance probability is exactly 1/K for any target policy.** This holds for deterministic policies and for "sample then match" stochastic policies. So arm sizes stay proportional to the configured split and **SRM stays meaningful**. It breaks if you use the more efficient "tight-M" rejection sampling, whose acceptance rate depends on the policy. [FACT for the deterministic case, Li et al. 2011 §3.1; INFERENCE for the stochastic extension, a one-line proof is given in §6]
5. **The BTS replica validation is sound in spirit, but the naive version has a real bias source:**
   - **BTS propensities vary a lot over time.** In the 10k sample, item 51 at position 1 has pscore ranging from 0.004 to 0.62 within a single day.
   - The mean logged pscore is 0.109, but the Σp̄² implied by the week-average distribution is only about 0.047. That gap means strong temporal fluctuation. [MEASURED]

   A fixed week-average replica ignores Cov_t(p_t(a), q_t(a)). The fix is a time-bucketed replica, either hourly or daily.

   Expected accuracy: the OBD paper (v3) reports **IPW relative estimation error of about 5.1% for Random → BTS (ALL, in-sample)** and about 9.2% out-of-sample. [FACT]
6. **Random and BTS ran concurrently.** The paper says "Each campaign randomly uses either the Random policy or the Bernoulli TS policy for each user impression" during a 7-day experiment in late November 2019. Both 10k samples span 2019-11-24 to 2019-11-30 UTC. [FACT + MEASURED]
7. **OBD has no user ID.** A Flagsmith "identity" must be a synthetic ID per impression row. Do not claim "real users". Say "recorded real impressions and clicks". [FACT: columns listed at https://research.zozo.com/data.html and in the CSV header]
8. **Personalisation evidence is weak, except for affinity:**
   - Reward models on OBD reach only AUC of about 0.55 to 0.65, and relative cross-entropy (RCE) of about 0 to 2% (v3).
   - OBD v1 found that policies using user features alone were *worse* than BTS.
   - Policies that also used user-item affinity were estimated (by DR) at about +56 to 64% over BTS. That analysis was removed from later versions, so treat it with caution.
   - Only about **4.5% of rows have any non-zero affinity** [MEASURED], which caps how much an affinity policy can change the overall CTR.

---

## 1. Replay validity (Li, Chu, Langford, Wang, WSDM 2011; arXiv 1003.5956)

Source: https://arxiv.org/abs/1003.5956 (v2 PDF read in full; arXiv notes it is "revised from the published version at WSDM 2011").

### 1.1 Exact conditions [FACT, §2.1 and §3]
- (x, r_1, …, r_K) is drawn **i.i.d. from a fixed unknown distribution D**. The paper states it as "we assume (x_t, r_t,1, …, r_t,K) is drawn i.i.d. from some unknown distribution D".
- **The logging policy chose each arm uniformly at random at each step**, independent of everything else. Quote: "assuming that the individual events are i.i.d., and that the logging policy chose each arm at each time step uniformly at random."
- **The arm set is constant, of size K.** §3 notes that the news setting violates this; they do not formalise the variable-arm case.
- The evaluated algorithm chooses based only on the history h_{t-1} of **retained** events plus the current context. Rejected events are "entirely ignored, and the algorithm proceeds to the next event without any change in its state" (Algorithm 1 and 2, line 11: h_t ← h_{t-1}).
- **Theorem 1** (infinite stream, Algorithm 1): for all D, all algorithms A, all T and all histories h_T, Pr_PolicyEvaluator(h_T) = Pr_{A,D}(h_T). So any statistic of the history is unbiased, including Ĝ_A/T. Expected number of logged events consumed: **E[L] = K·T**. With probability ≥ 1 − δ, L ≤ 2K(T + ln(1/δ)).
- **Algorithm 2** (finite stream of length L): T is random with mean L/K. Ĝ/T is a ratio estimator and "may not be an unbiased estimate". **Theorem 2** (fixed policy π): |Ĝ_π/T − g_π| = O(√(K g_π / L · ln(1/δ))). Error shrinks at O(1/√L).
- **Example 3**: no concentration guarantee holds for general *learning* algorithms. Their counterexample has a constant 0.5 error for every T. For fixed policies, Theorem 2 applies. → **Our pre-trained, frozen policies are the clean case.**
- Data efficiency: the method "ignores (K − 1)/K fraction of logged data" (§5). For K = 80, 98.75% of rows are discarded.

### 1.2 Non-uniform logging [FACT that it is claimed, with details omitted; INFERENCE on the exact algorithm]
- Li et al. 2011 §3: "this latter assumption can be weakened considerably so that any randomized logging policy is allowed and the algorithm can be modified accordingly using rejection sampling, but at the cost of decreased data efficiency." §5 repeats this. **They omit the details.**
- Standard rejection-sampling form [INFERENCE / textbook]:
  - Accept logged row i with probability π_e(a_i|x_i) / (M · p_log(a_i|x_i)).
  - M must satisfy M ≥ sup_{x,a} π_e(a|x)/p_log(a|x) so that the probability is ≤ 1.
  - **M must be one global constant.** If M varies with x, the accepted rows over-represent contexts with small M_x, which biases the context distribution.
  - Overall acceptance rate = 1/M.
  - Uniform logging with a deterministic π_e gives M = K and acceptance = 1{π_e(x_i) = a_i}, which is the plain replay.
- The nonstationary/learning-policy generalisation with known propensities is in Dudík, Erhan, Langford, Li, "Sample-efficient Nonstationary Policy Evaluation for Contextual Bandits", UAI 2012, https://arxiv.org/abs/1210.4862. The abstract says it unifies importance weighting, doubly robust and nonstationary evaluation, and is about an order of magnitude more data-efficient.
- **The logging policy can itself be nonstationary** (BTS's p_t varies), as long as the per-row propensity of the logged action is known. Only p_log(a_i|x_i) for the *logged* action is needed, and OBD provides it in `propensity_score`. [INFERENCE]

### 1.3 Stochastic target policies [INFERENCE, elementary]
Under uniform logging, these options are distributionally identical:
- (a) Draw ã ~ π(·|x) with independent randomness, and accept if ã = a_log.
- (b) Accept with probability π(a_log|x).

In both, P(accept | x, a_log) = π(a_log|x), so P(accept | x) = Σ_a π(a|x)/K = 1/K. The accepted rows have joint law p(x)·π(a|x)·p(r|x,a), which is exactly the on-policy law.

Two lower-variance alternatives that change acceptance:
- (c) **Tight-M rejection**: M = K·max_{x,a} π(a|x), accept with probability K·π(a_log|x)/M = π(a_log|x)/max π. Acceptance = 1/(K·max π). This is more data, but **the acceptance rate is policy-dependent**.
- (d) **IPW / Rao-Blackwellised replay**: weight w_i = K·π(a_i|x_i), no randomness. This is the lowest variance, but it produces weighted rows rather than binary identities, so it cannot be pushed into Flagsmith.

### 1.4 Empirical evidence in Li et al. [FACT, §4]
- Offline vs online per-article CTRs fall close to the diagonal (Fig. 2). Daily policy CTR matches too (Fig. 3).
- Variance over 100 subsampled runs: std/mean ≈ 2.4% (ε-greedy), < 1.5% (UCB, LinUCB) (Table 1).
- Violations they hit in practice:
  - The arm set changes.
  - Unlogged business rules. These gave a roughly constant multiplicative offline/online ratio per day; regression slope 1.019 for EMP vs SEMP, 1.113 for EMP vs CEMP.
  - Repeated user visits. They handled this by counting "distinct views".

### 1.5 How this maps to OBD [FACT + INFERENCE]
- Arm set: constant within a campaign (80 items for ALL). ✓
- Logging: the Random log's `propensity_score` is 0.0125 = 1/80 on every row. [MEASURED: 1 unique value in 10k rows] ✓
- i.i.d.: violated mildly. There are repeat users with no ID to dedupe, and CTR drifts over the week.

  [INFERENCE] Under uniform logging, acceptance is independent of time and context. So replaying a **fixed** policy still unbiasedly estimates the *week-averaged* CTR the policy would have had during 24–30 Nov 2019, even though rewards are nonstationary. It does **not** estimate future performance (see the out-of-sample numbers in §3.4).

---

## 2. Slates and multiple positions

### 2.1 What OBD and OBP do [FACT]
- OBD paper (v5, NeurIPS 2021 D&B track): "We assume that the reward (click indicator) depends only on the item and its position, which is a general assumption on the click generative process used in the web industry." The Limitations section repeats it: "we assume that the reward of an item at a position does not depend on other simultaneously presented items." https://arxiv.org/abs/2008.07146
- The data has one row per (impression, position). `position` ∈ {1, 2, 3} = left, centre, right. `n_rounds = data.shape[0]`, and CTR is the row mean. https://github.com/st-tech/zr-obp/blob/master/obp/dataset/real.py

  Sanity check: Table 1's CI for Random ALL, ±0.010 pp, equals 1.96·√(0.0035/1,374,327). So #Data counts rows, not impressions. [computed]
- The `action_prob` (CSV column `propensity_score`) is "the probability of an item being recommended at the given position", i.e. a **position-marginal** propensity.
- OBP estimators take `action_dist` of shape (n_rounds, n_actions, len_list) plus a `position` array. **OBP's `ReplayMethod` is literally V̂ = mean(1{π_e(x_i, pos_i) = a_i}·r_i) / mean(1{match})**, computed per row with the policy's distribution for that row's position. https://github.com/st-tech/zr-obp/blob/master/obp/ope/estimators.py

  So position works as a slot index: the policy supplies a separate distribution per slot, and V is averaged over rows.

### 2.2 Literature
- **Li, Abbasi-Yadkori, Kveton, Muthukrishnan, Vinay, Wen, "Offline Evaluation of Ranking Policies with Click Models"** (arXiv 1804.10488; published at KDD 2018 to my knowledge, but the arXiv page lists no venue). [FACT from PDF §3.2]
  - Under the **item-position (IP) model**, the click probability w̄(a, k|x) depends only on item a and position k.
  - Then V(h) = E_x Σ_k Σ_a w̄(a, k|x) h(a, k|x).
  - The **IP estimator** reweights each logged (item, position) click by h(a_k, k|x)/π(a_k, k|x), where π(a, k|x) is the marginal probability of item a at position k. This is exactly per-position IPS with marginal propensities.
  - Special cases:
    - PBM: w̄ = µ(a|x)·p(k|x).
    - RCTR: depends only on position.
    - DCTR: depends only on the item.
  - They are progressively more restrictive and progressively more data-efficient.
  - The IP estimator is unbiased for a larger class of policies than the list estimator (Prop. 4.1, H_L ⊆ H_IP).
- **Swaminathan, Krishnamurthy, Agarwal, Dudík, Langford, Jose, Zitouni, "Off-policy evaluation for slate recommendation", NeurIPS 2017** (arXiv 1605.04812). [FACT from PDF]
  - The **pseudoinverse (PI) estimator** under the **linearity assumption**: the expected slate reward decomposes additively over (slot, item) pairs. This is weaker than per-slot observability, because it works with only a slate-level reward.
  - Sample complexity O(ℓm/ε²) vs IPS's m^Ω(ℓ).
  - [INFERENCE] OBD gives per-position clicks, so the IP estimator / per-position replay is the natural and simpler choice. PI matters when only a slate-level reward is observed.
- McInerney et al. 2020 (cited by OBD as a slate-OPE direction) and OBP's slate estimators exist. They are not needed for a 1.5-day build.

### 2.3 Is per-(row, position) replay valid? [INFERENCE, building on the facts above]

The estimand is
V(π) = (1/3) Σ_k E_x[w̄(π_k(x), k | x)]
i.e. expected clicks per impression divided by 3. This matches the paper's row-averaged V(π).

Under these conditions, per-row replay is unbiased for V(π):
- (i) the IP model holds;
- (ii) Random logging gives each item marginal probability 1/80 at each position (confirmed by pscore = 0.0125);
- (iii) the policy's slot-k choice depends only on (x, k), possibly randomised;
- (iv) all three positions appear equally often (3322 / 3412 / 3266 in the sample).

What it does **not** capture:
- Interactions between items in the same slate (substitution, contrast). In replay, the other two positions hold *random* items, not the policy's items.
- Effects on whole-slate metrics, such as "any click in the impression".

Whole-slate replay is infeasible: P(all 3 match) = 1/(80·79·78) ≈ 2.03×10⁻⁶, giving an expected **0.93 accepted slates** over the roughly 458k ALL impressions.

### 2.4 Recommended design for 1.5 days
1. Every policy outputs a top-3 ranking without replacement, given (user features, affinities). Slot k is the policy's k-th item.
2. Each logged Random row is one candidate identity: `id = f"{campaign}:{row_index}"`. Get the variant from Flagsmith (50/50). For row (x, k, a_log, click), compute the arm's slot-k item. **Accept iff it equals a_log.** On acceptance, record exposure and conversion = click.
3. Report CTR per accepted identity (Flagsmith Occurrence). Also show per-position CTRs in your own UI as a diagnostic.
4. State the assumption in one line: "clicks at a slot depend on the user, the item and the slot, not on the neighbouring items (the same assumption as the dataset authors)."
5. [INFERENCE] Alternative if exposures are recorded at flag-evaluation time for *every* row: conversion = click only if accepted, so each arm's rate = CTR_policy/K. **Lift is unchanged in expectation** and SRM still works. Variance is about the same for rare events. The absolute "conversion rate" display is then divided by 80, which is confusing, so prefer recording exposure only on acceptance.

---

## 3. Validation: replay of a "bts_replica" over the Random log

### 3.1 Facts about the two logs
- Concurrent A/B: "We collected the data in a 7-day experiment in late November 2019 on three 'campaigns' … Each campaign randomly uses either the Random policy or the Bernoulli TS policy for each user impression." (v5 §3) [FACT]
- Both 10k samples span 2019-11-24 00:00 to 2019-11-30 23:59 UTC. [MEASURED] The traffic split is roughly 8.9:1 BTS:Random (12.17M vs 1.37M rows).
- **Randomisation is per impression, not per user.** The same user can appear in both logs. This is good for comparability.
- Ground truth (Table 1, ALL): Random CTR 0.35% ± 0.010 pp; **BTS 0.50% ± 0.004 pp; Relative-CTR 1.43**. Men: 0.51% / 0.67%. Women: 0.48% / 0.64%. The Women BTS CI "±0.056" looks like a typo for about ±0.006. [FACT + my note]
- BTS propensities "computed … by Monte Carlo simulations based on the policy parameters (e.g., parameters of the beta distribution used by Bernoulli TS) used during the data collection process" (footnote 4, v5). [FACT]
- v2/v3 footnote: "we pre-trained Bernoulli TS for over a month before the data collection process and the policy well converges to a fixed one. Thus, we suppose that our data are generated by a fixed policy." [FACT, arXiv 2008.07146v2/v3]
- **But the propensities in the data are far from fixed.** [MEASURED, 10k BTS sample]
  - Item 51 at position 1: daily mean pscore ranges 0.115 to 0.294. Within a single day, min to max spans 0.004 to 0.62.
  - Up to 325 distinct pscore values for a single (item, position).
  - Mean logged pscore = 0.109, vs Σ_a p̄(a)² ≈ 0.047 from week-level empirical frequencies.

  By Jensen's inequality, E_t[Σ_a p_t(a)²] ≥ Σ_a p̄(a)², and a large gap means large variation over time. [INFERENCE] Either BTS parameters were refreshed often (batch updates), or there is MC noise in the propensities. Probably both.
- The BTS top-5 items per position (51, 39, 7, 61, 59, …) hold about 6 to 12% share each. All 80 items have non-zero probability. [MEASURED]
- The modified TS picks "three actions with the three highest sampled rewards" (Appendix A). So BTS's slot distributions are the marginals of a without-replacement top-3. [FACT]

### 3.2 Is the validation sound? [INFERENCE]
- **Concept: yes.** A policy that samples from BTS's slot distributions, replayed on the concurrent Random log, should recover BTS's on-policy CTR. This is the paper's own "Random → BTS" protocol, with replay instead of IPW.
- **Bias from a fixed week-average replica:**
  - On-policy: V_on = E_t[Σ_a p_t(a) q_t(a)].
  - Fixed-replica replay estimates Σ_a p̄(a) q̄(a).
  - Difference = Σ_a Cov_t(p_t(a), q_t(a)), plus traffic-weighting differences if the BTS:Random ratio varies over time.

  TS shifts mass toward items with high recent CTR, so the covariance is plausibly **positive**. A fixed replica would then **under-estimate** BTS. **Fix:** bucket by hour or day. For each Random row at time t, use BTS's empirical slot distribution from the same bucket. That is about 72k BTS rows per hour, or about 24k per position per hour, which is plenty for 80 items.
- Do not try to use BTS's `action_prob` as the replica's π directly. It gives only the logged item's probability, not the full distribution needed to sample a slate. Empirical frequencies per bucket are simpler and unbiased. Alternatively, rebuild the static "production" BTS with OBP's `BernoulliTS(is_zozotown_prior=True, campaign="all").compute_batch_action_dist(n_sim=100000)`, which is the paper's own approach (v5 Appendix E code). That version is a *static* policy, so the same covariance caveat applies.
- **Slot-marginal sampling ≠ the joint slate.** Sampling each slot independently from its marginal can put the same item in two slots of one impression. For per-row replay this does not matter, because each row looks at one slot only. [INFERENCE]
- **Use a precise estimator for the validation, not the 1/K replay.** [computed in `scratchpad/scripts/power.py`, V = 0.005, N = 1,374,327]

| Estimator over the full ALL Random log | Effective accepted rows | Relative SE | ≈95% band |
|---|---|---|---|
| Sample-then-match replay (1/K) | 17,179 | 10.8% | ±21% |
| Tight-M rejection (M = 80·0.12 ≈ 9.6) | ~143,000 | 3.7% | ±7% |
| IPW with π̂_BTS (E[w²r] ≈ 80·0.047·0.005) | all 1.37M (weighted) | 2.3% | ±4.6% |

  Recommendation:
  - Show the IPW / tight-M estimate with its CI against the 0.50% truth.
  - Then show that the Flagsmith-style 1/K replay is consistent, but noisier.
- **What accuracy to expect (paper benchmark)**:
  - **OBD v3** (arXiv 2008.07146v3), Table 4, ALL, relative-EE = |V̂ − V_on|/V_on, averaged over 30 bootstraps:
    - Random → BTS: **IPW 0.051 ± 0.034 in-sample**, 0.092 out-of-sample.
    - SNIPW 0.051 / 0.089. DR 0.053 / 0.091. DM 0.234 / 0.257.
  - Men's: IPW 0.111 in-sample / 0.195 out-of-sample. Women's: IPW 0.028 / 0.040 (Tables 7 and 8).
  - Reverse direction (BTS → Random), ALL: IPW 0.023 in-sample / 0.083 out-of-sample.
  - **OBD v1** (arXiv 2008.07146v1), Table 2: IPW relative error for predicting BTS from Random: ALL 0.046, Men 0.094, Women 0.065.
  - **OBD v5** switched to RMSE. Random → BTS, n = 300k, ALL: IPW RMSE 0.474×10⁻³ ≈ 9.5% of 0.005. Small-sample (n = 10k): 1.104×10⁻³ ≈ 22% (Tables 9 and 10).
  - → **Target: within about 5 to 10% of 0.50% if done well. A ±20% band is honest for the 1/K replay.** "IPW" in the paper is the Rao-Blackwellised version of replay, so replay should be at least that noisy.

### 3.3 Second, independent validation (recommended, cheap) [INFERENCE]
Replay the **Random policy on the BTS log** with rejection sampling:
- Target π = 1/80.
- Accept with probability (1/80)/(M·p_i), with M = (1/80)/min p.
- The sample min pscore is 4.5×10⁻⁵, so M ≈ 278 and acceptance ≈ 1/278. That gives about 44k accepted rows out of 12.17M.
- Compare to Random's on-policy 0.35% ± 0.010.

This exercises the non-uniform-logging path. Caveat: very small MC-simulated propensities are noisy. A probability around 4.5×10⁻⁵ from about 10⁵ simulations is only about 4 hits. Truncating M (capping weights) adds a small, documented bias. Find the real min pscore in the full data first.

### 3.4 Distribution shift / time
- In-sample vs out-of-sample (the paper's time split) roughly doubles the error (IPW 5.1% → 9.2%). [FACT, v3 Table 4]
- Reward models also degrade out-of-sample: LR AUC 0.564 → 0.531, RCE turns negative (v3 Table 6). [FACT]

---

## 4. Power and sample size

### 4.1 What Flagsmith computes [FACT, `stats.py`]
For each arm: n = identities, sum = conversions (Occurrence metric: per-identity 0/1), sum_squares, and variance s² = (Σx² − (Σx)²/n)/(n − 1).

```
lift = (m_t - m_c) / m_c
Var  = s_t^2 / (n_t m_c^2) + m_t^2 s_c^2 / (n_c m_c^4)     # delta method
CI95 = lift ± 1.96·SE ;  chance_to_win = Φ(lift / SE)
winning: chance > 0.95 ; losing: < 0.05
floor: every arm ≥ 50 identities and ≥ 5 conversions
SRM: chi-squared vs configured shares, warn if p < 0.001, only when total ≥ 100
```
Sources: https://docs.flagsmith.com/experimentation/statistics and https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/services.py

- "Winning" (chance > 95%) is less strict than "CI clear of zero" (needs z > 1.96).
- The docs claim "peeking doesn't inflate your error rate". That is **not true for this decision rule**: a threshold on a flat-prior posterior equals a z-test, and repeated looks do inflate false positives. See D. Robinson, "Is Bayesian A/B Testing Immune to Peeking? Not Exactly" (2015), https://www.r-bloggers.com/2015/08/is-bayesian-ab-testing-immune-to-peeking-not-exactly/ and A. Molas (2025), https://www.alexmolas.com/2025/10/30/bayesian-ab-test-peeking.html
- Practical rule: fix the replay size in advance and read the result once at the end. Replay makes this easy, because you stream a fixed log.

### 4.2 Formula [derived]
For Bernoulli with p_c small and ratio r = p_t/p_c, with equal n per arm:

  SE(lift)² ≈ r(1 + r) / (n·p_c)  (dropping (1 − p) terms)

Requiring P(z > 1.645) ≥ 0.80, with z_α = 1.645 (one-sided 95%) and z_β = 0.842:

  **n_accepted_per_arm ≈ (z_α + z_β)² · r(1 + r) / (p_c (r − 1)²) = 6.18 · r(1 + r) / (p_c (r − 1)²)**

  **logged rows needed = n · K · (number of arms)** = n·160 for a 2-arm, K = 80 split.

For comparison, a classic two-proportion test / Beta-Binomial posterior gives n ≈ 6.18·(1 + r)/(p_c (r − 1)²). That is smaller by a factor of r, because the delta-method SE is evaluated at the treatment level. The two are close for modest lifts.

Equivalently, the requirement is about **6.18·r(1 + r)/(r − 1)² control clicks per arm**: about 406 clicks for +20%, 116 for +43%, 92 for +50%. This does not depend on p_c.

### 4.3 Worked numbers [computed; exact binary search on Flagsmith's SE formula]

| p_c | Lift | Accepted / arm | Control clicks / arm | Logged rows (2 arms, K = 80) |
|---|---|---|---|---|
| 0.35% | +20% | 116,141 | 406 | 18.6M |
| 0.35% | +43% | 33,061 | 116 | 5.3M |
| 0.35% | +50% | 26,386 | 92 | 4.2M |
| 0.50% | +20% | 81,165 | 406 | 13.0M |
| 0.50% | +50% | 18,437 | 92 | 2.9M |

What the actual data supports, at 80% power, one-sided 95%:

| Scenario | n / arm | Control clicks | MDE (80%) | Power at +20% | Power at +43% | E[chance to win] at +43% |
|---|---|---|---|---|---|---|
| ALL, 50/50 split (1,374,327/160) | 8,590 | 30 | **+120%** | 17% | 35% | 0.90 |
| ALL, both arms replayed on all rows (/80) | 17,179 | 60 | +68% | 25% | 56% | 0.96 |
| Men, split (452,949/68) | 6,661 | 34 | +107% | 18% | 38% | 0.91 |
| Women, split (864,585/92) | 9,398 | 45 | +85% | 21% | 46% | 0.94 |
| **3 campaigns pooled, split** | 24,648 | ~109 | **+45%** | – | 78% | – |

Notes:
- The control arm in your test may be "popularity" rather than random. A higher p_c means fewer rows needed (n ∝ 1/p_c), but the clicks requirement is unchanged.
- "Both arms on all rows" needs a separate identity per (row, arm), e.g. `row:arm`, to avoid Flagsmith's quarantine. The arms are then **positively correlated**, because when the policies agree, the same click counts in both. Flagsmith assumes independent arms, so its SE is **conservative**. This is valid but is not a true randomised split. Label it "paired replay".
- Pooling campaigns: train and evaluate each campaign's policy separately (different item sets: 80 / 34 / 46). Then feed all accepted identities into one Flagsmith experiment. The estimand becomes the traffic-weighted average CTR across campaigns.
- Do not use the BTS log to "add rows" for arbitrary policies. M = max π/p_log is huge for deterministic targets (min p ≈ 4.5×10⁻⁵ means acceptance near 1/22,000).
- With the honest ALL split, a true +43% effect (Random vs BTS-replica) still yields only about a **35% chance** of a "winning" verdict. **Demo implication:** pick a large-effect comparison for the headline. Examples: worst-item policy vs popularity, or random vs greedy-popularity. Present the personalisation test as "likely inconclusive at this data size", with the MDE shown in the UI.

---

## 5. Personalised policy options

### 5.1 Evidence from OBD
- **v1** (arXiv 2008.07146v1, Aug 2020, §5.2, Table 3). DR-estimated CTR relative to BTS:
  - Policies using only user features ("Context Set 1": age, gender, length of membership, etc.) were mostly *worse* than BTS. Quote: "using only Context Set 1 (user features) is worse than the current policy using no feature."
  - Adding user-item affinity ("Context Set 2") with logistic UCB (α = 0.1) was estimated at **1.638 [1.333, 2.007]** (ALL), 1.646 (Men) and 1.568 (Women).
  - v1 says this "led the company to change its algorithm". [FACT]
  - **Caution:** this analysis was removed from v2 onward. These are DR estimates for policies far from the logging policy, while the same paper shows DM failing and reward models barely beating the mean. Treat it as weak evidence that affinity carries signal. [INFERENCE]
- **v1 Table 4**: LightGBM reward model trained on Random data, AUC 0.708 / RCE 0.070 (ALL). **v3 Table 6**: LR AUC 0.56 to 0.58, RCE about 0.002 to 0.006 (negative out-of-sample); RF AUC 0.59 to 0.65, RCE 0.004 to 0.022. **v5 Table 8**: GB RCE 0.295 ± 0.10 trained on Random → BTS, 0.085 on BTS → Random. Those models also use item features; much of the signal is probably item/position popularity. [FACT + INFERENCE]
- No published OPL results (IPWLearner / NNPolicyLearner) on the real OBD appeared in my search. OBP's examples use synthetic data for OPL. [Searched; absence not proven]

### 5.2 Affinity facts [MEASURED, 10k samples]
- 80 `user-item_affinity_*` columns. Values are small integer counts (0, 1, 2, 3).
- **About 4.5% of rows have any non-zero affinity.** About 0.1% of (row, item) entries are non-zero.
- Shown item has affinity > 0 in only 8 of 10,000 Random rows (0 clicks), and 7 of 10,000 BTS rows (1 click). Far too few in the sample. **Measure CTR(shown-item affinity > 0) vs CTR(= 0) on the full Random log.** Because logging is uniform, that difference is an unbiased estimate of the affinity effect, and it is the single most useful pre-check before building an affinity policy.
- Ceiling: if only about 4.5% of rows can be affected, even a 3× CTR boost on those rows gives about +9% overall at best (0.045·2). That is **undetectable** at these sample sizes. [INFERENCE]

### 5.3 Leakage checks
- "User-item affinity scores induced by the number of past clicks observed between each user-item pair" (README, paper). **The time window is not documented.** [FACT: undocumented]
- Self-inclusion test [MEASURED]: 0 of 38 clicked Random rows had affinity > 0 for the shown item. So the row's own click is **not** counted in its affinity (otherwise clicked rows would show affinity ≥ 1). It is not proven that future-week clicks are excluded. On the full data, check:
  - (a) whether mean affinity trends upward across the 7 days (that would mean a running counter);
  - (b) whether P(aff_shown > 0 | click) is much larger than P(aff_shown > 0 | no click).
- **Train/evaluate leakage is the bigger risk.** Training on the Random rows you then replay gives in-sample optimism. Also, picking the best of many policies by replay on the same rows gives a winner's curse.
  - **Train on the BTS log** (12.17M rows, concurrent, disjoint), or time-split the Random log (days 1–4 train, days 5–7 replay; this costs power).
  - [INFERENCE] BTS is context-free: P(a|x, t) = p_t(a). So conditional on time, which item a user saw is independent of their features. A supervised CTR model q(x, a, k) fitted on BTS rows is therefore **not confounded by selection on x**. IPW is not required for unbiasedness, only to rebalance item coverage.
- "IPW-weighted training on random data" is identical to unweighted training, because pscore is constant at 1/80. IPW only matters for the BTS log.

### 5.4 Recommended policies, in order
1. **Greedy popularity per slot.** Top-3 items by CTR per position, estimated on the BTS log with Beta smoothing. Strong and explainable. Expect a large lift over Random. [INFERENCE: BTS itself, roughly "popularity plus exploration", is 1.43× Random]
2. **Affinity-boosted popularity.** If any item has affinity > 0, put the highest-affinity item in the best slot and fill the rest by popularity. This is the "explainable personalisation" story, backed by the v1 evidence. It differs from (1) on only about 4.5% of rows.
3. **Logistic regression** with features: item one-hot + position one-hot + candidate-item affinity (+ user_feature × item-category interactions), trained on the BTS log. Rank by predicted CTR. Optionally use logistic UCB / TS for v1 parity, but a frozen greedy model is cleaner for replay (Theorem 2).
4. Avoid "user features only" models. v1 showed they lose to BTS.

---

## 6. A/A test and SRM under rejection sampling

### 6.1 Acceptance is exactly 1/K under uniform logging [FACT + INFERENCE]
- Deterministic π: P(accept | x) = P(a_log = π(x)) = 1/K, "independent of everything else" (Li et al. §3.1). [FACT]
- Stochastic π, sample-then-match or accept with probability π(a_log|x): P(accept | x) = Σ_a π(a|x)·(1/K) = 1/K. [INFERENCE, one line]
- Per slot: OBD Random pscore = 1/80 at every position, so 1/80 holds per row, whatever the slot. [MEASURED]
- So accepted counts per arm are approximately Binomial(N, s_arm/K), and their ratio matches the configured split. **SRM remains a valid health check.** It will catch:
  - policies emitting invalid item IDs (e.g. an item outside a campaign's range, or a Men/Women index mix-up);
  - asymmetric row drops (API errors, rate-limit retries, timeouts in one arm);
  - identity collisions or quarantine;
  - using tight-M rejection by mistake (acceptance 1/(K·max π) differs by policy).
- It would *not* hold under non-uniform logging. There, acceptance = 1/M, and M depends on the target policy.

### 6.2 A/A design [INFERENCE]
- Same policy (e.g. popularity) in both arms, 50/50, full ALL log. Expected: lift about 0, CI covers 0, verdict "inconclusive".
- Do it at scale offline with a local re-implementation of Flagsmith's `compare_to_control` and `srm_p_value` (copy the formulas above). Run 200 to 1,000 re-randomisations (re-salt the identity→arm hash).
- Check that:
  - chance_to_win is roughly Uniform(0, 1);
  - about 5% are "winning" and about 5% "losing";
  - about 95% of CIs cover 0;
  - SRM p-values are roughly uniform, with about 0.1% below 0.001.

  Show this as a histogram in the app. That is strong evidence the pipeline is calibrated.
- Then run one live A/A through Flagsmith, so the real scorecard shows "inconclusive" and no SRM warning.
- Further controls:
  - Uniform-random policy replay should match the logged CTR of 0.35% (it accepts a uniform 1/80 thinning).
  - Positive control: Random vs BTS-replica, true lift about +43%.
  - Negative control: a policy using the historically worst items, which should lose.

---

## 7. Honest limitations (phrasing for judges)

- "**Offline replay, not a live test.** The impressions and clicks are real, recorded on ZOZOTOWN during 24–30 Nov 2019 under a uniform-random recommender. Our policies never ran live. We show each policy only the logged impressions where it would have shown the same item, which is an unbiased slice under the Li et al. (2011) conditions."
- "**Identities are impressions, not people.** OBD has no user IDs, so each Flagsmith identity is one anonymous impression slot. 'Conversion rate' here means click-through rate."
- "**We keep 1 row in 80.** That is the price of unbiasedness. With about 8.6k replayed impressions and about 30 clicks per arm, only very large effects (about +70 to 120% relative) reach Flagsmith's 95% chance-to-win. Smaller differences correctly show as inconclusive, and we show the minimum detectable effect next to every result."
- "**Same assumption as the dataset authors:** a click depends on the user, the item and its slot, not on the neighbouring items. Whole-slate effects are out of scope."
- "**One week, one site.** Replay estimates what would have happened that week. The OBD authors report that off-policy error roughly doubles when predicting a later period (IPW about 5% → 9%)."
- "**We validated the machinery.** Replaying a BTS-mimicking policy recovers BTS's measured CTR of 0.50% to within [x]% (paper benchmark for this setting: about 5%). 1,000 A/A re-runs give calibrated chance-to-win and SRM rates."
- "**Flagsmith's engine** is a normal approximation to the lift (delta method). With about 30 clicks per arm that approximation is rough, so we cross-check with an exact Beta-Binomial posterior. We read results once, at a pre-set size, because threshold rules on posteriors are not immune to peeking."
- "**Policies were trained on separate data** (the concurrent BTS log), never on the rows used for the test."

---

## 8. Source list
- Li, Chu, Langford, Wang (2011). Unbiased Offline Evaluation of Contextual-bandit-based News Article Recommendation Algorithms. WSDM'11. https://arxiv.org/abs/1003.5956
- Dudík, Erhan, Langford, Li (2012). Sample-efficient Nonstationary Policy Evaluation for Contextual Bandits. UAI'12. https://arxiv.org/abs/1210.4862
- Saito, Aihara, Matsutani, Narita. Open Bandit Dataset and Pipeline. NeurIPS 2021 D&B. https://arxiv.org/abs/2008.07146
  - v1 (counterfactual policy table, relative errors): https://arxiv.org/abs/2008.07146v1
  - v3 (relative-EE tables, BTS pretraining footnote): https://arxiv.org/abs/2008.07146v3
  - v5 (final): https://arxiv.org/abs/2008.07146v5
- OBD data page: https://research.zozo.com/data.html. Sample + README: https://github.com/st-tech/zr-obp/tree/master/obd
- OBP code: https://github.com/st-tech/zr-obp/blob/master/obp/dataset/real.py and https://github.com/st-tech/zr-obp/blob/master/obp/ope/estimators.py (ReplayMethod)
- Li, Abbasi-Yadkori, Kveton, Muthukrishnan, Vinay, Wen (2018). Offline Evaluation of Ranking Policies with Click Models. https://arxiv.org/abs/1804.10488
- Swaminathan et al. (2017). Off-policy evaluation for slate recommendation. NeurIPS. https://arxiv.org/abs/1605.04812
- Flagsmith Statistics Glossary: https://docs.flagsmith.com/experimentation/statistics. Source: https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/stats.py, `services.py`, legacy `api/app_analytics/experiments.py`
- Robinson (2015), Bayesian peeking: https://www.r-bloggers.com/2015/08/is-bayesian-ab-testing-immune-to-peeking-not-exactly/
- Molas (2025): https://www.alexmolas.com/2025/10/30/bayesian-ab-test-peeking.html

Helper scripts I wrote (scratchpad, may be cleared):
- `/private/tmp/claude-501/-Users-yajatgupta-Library-Application-Support-Claude-scratch-workspaces-0cd6c4d0-ec00-41b7-82ad-8f633fa7d80e-f4356d51-d84d-4d56-a1bc-1ca936b3bdcc-scratch-2026-11-26-ff8c26/5476da7a-deb2-4a98-8800-c11aec072acc/scratchpad/scripts/power.py`
- `/private/tmp/claude-501/-Users-yajatgupta-Library-Application-Support-Claude-scratch-workspaces-0cd6c4d0-ec00-41b7-82ad-8f633fa7d80e-f4356d51-d84d-4d56-a1bc-1ca936b3bdcc-scratch-2026-11-26-ff8c26/5476da7a-deb2-4a98-8800-c11aec072acc/scratchpad/scripts/inspect_obd.py`
- `/private/tmp/claude-501/-Users-yajatgupta-Library-Application-Support-Claude-scratch-workspaces-0cd6c4d0-ec00-41b7-82ad-8f633fa7d80e-f4356d51-d84d-4d56-a1bc-1ca936b3bdcc-scratch-2026-11-26-ff8c26/5476da7a-deb2-4a98-8800-c11aec072acc/scratchpad/scripts/bts_drift.py`
