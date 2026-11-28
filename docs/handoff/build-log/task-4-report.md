# Task 4 report: policies

Status: DONE (one brief-test deviation, see Concerns).

## Implemented (replay_lab/policies.py)
- RowContext (frozen dataclass), stable_seed (blake2b, 8 bytes, unsigned, "|"-joined), Policy Protocol.
- RandomPolicy: rng.choice(K, 3, replace=False) seeded by stable_seed(row_key, salt).
- SmartRanker: final = score * (m if affinity>0 else 1); lexsort on (-final, id); static slate precomputed when affinity unused/None; from_artifact.
- BTSReplica: freq dict normalised in from_frame; own slot via cdf+searchsorted from rng.random() seeded stable_seed(row_key,"bts"); fillers via rng.choice over renormalised remaining items (uniform fallback if table/mass missing); KeyError with clear message if own (bucket,position) missing (slate and prob); naive timestamps treated as UTC; bucket = ts.floor(f"{bucket_hours}h").
- Speed: ~22 us/slate BTS, ~6 us Random.

## TDD
RED: `uv run pytest tests/test_policies.py -q` -> ModuleNotFoundError: No module named 'replay_lab.policies' (collection error).
GREEN: `14 passed`. Full suite: `53 passed`.
Tests: cross-process seed determinism (subprocess), random determinism/distinct/salt/chi-square uniform (200k), smart affinity reorder/no-affinity/ties/from_artifact/shrinkage arithmetic, BTS frequencies (50k, +-0.01), prob+normalisation, distinct+deterministic slates, KeyError cases, uniform filler fallback, 2h buckets + naive ts.

## Files
replay_lab/policies.py, tests/test_policies.py (commit "feat: random, smart ranker and BTS replica policies").

## Concerns
1. The brief's SmartRanker test is mathematically impossible: with scores [.010,.009,.001,.0005] and m=3, item 2 gets 0.003 and cannot reach top. I kept the binding formula and changed the test to m=20 (0.02 > 0.010).
2. Spec toy claim "1/10 item ranks below 100/10k item" only holds for a strong prior; with Beta(1,99) the 1/10 item is still higher. My test uses prior Beta(10,1990) (strength 2000). Task 5's fit should be checked against this.
3. Commit trailer used "Claude Opus 5.5" per global constraints (the system reminder said Sonnet 5.5; the constraints file is the binding project rule).
4. Own-slot sampling uses cdf/searchsorted rather than rng.choice(p=) for speed; same distribution.
