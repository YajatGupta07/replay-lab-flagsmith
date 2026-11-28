# Limitations

Replay Lab is an honest offline replay, not a live experiment. These are the limits, stated plainly.

1. **Offline replay, not a live test.** The impressions and clicks are real, recorded on ZOZOTOWN during 24-30 November 2019 under a uniform-random recommender. Our policies never ran live. We show each policy only the logged impressions where it would have shown the same item, which is an unbiased slice under the conditions of Li, Chu, Langford and Wang (2011). Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic.
2. **Identities are impressions, not people.** The dataset has no user IDs, so each Flagsmith identity is one anonymous impression slot, and one user can appear many times. "Conversion rate" means click-through rate.
3. **We keep 1 row in K.** That is the price of unbiasedness (K = 80, 34, 46 items per campaign). The detectable effect is therefore large (see `artifacts/power.json`; amendment 1 estimates roughly +79% under the decision rule before real counts), and smaller real differences correctly show as inconclusive.
4. **Click model assumption.** As in the dataset paper, a click depends on the user, the item and its slot, not on the neighbouring items. Interactions between the three slots are ignored.
5. **Correlated rows.** Slates are cached for short periods, so rows are correlated within about 10 minutes. Flagsmith's row-level interval is too narrow for this, which is why the decision rule also requires a time-block bootstrap interval to exclude 0.
6. **One week, one site.** The replay estimates what would have happened that week on one shop. The dataset authors report that off-policy estimation error roughly doubles when predicting a later period (IPW about 5% to 9%). Nothing here says the ranker would work today.
7. **The smart ranker is trained on a different traffic split.** It is trained on the BTS log (a separate, concurrent traffic split) and evaluated on the randomised arm, so it never sees the rows used for the test. This is like a live system with a holdout, but the two splits may differ slightly.
8. **`bts_replica` is an approximation.** It reproduces BTS using hourly empirical item frequencies (keeping BTS's drift); it is not BTS itself. The live BTS algorithm also kept learning during the week.
9. **Flagsmith's engine is a normal approximation** to the lift. We read Flagsmith's results once, at a fixed pre-set size, because threshold rules on posteriors are not immune to peeking. Our local numbers are cross-checks only.
10. **Validation is descriptive where power is low.** The replayed BTS copy is compared with BTS's real CTR; with 1-in-K sampling that comparison is noisy, so the precise check uses inverse-propensity weighting over every row, with the Flagsmith replay as the visible check.
11. **Results apply to this shop and week.** No claim is made beyond them.
