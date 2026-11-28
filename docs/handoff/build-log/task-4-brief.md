### Task 4: Policies (Random, SmartRanker, BTSReplica)

**Files:**
- Create: `replay_lab/policies.py`, `tests/test_policies.py`

**Interfaces:**
- Consumes: `config.CAMPAIGNS`.
- Produces:
  - `@dataclass(frozen=True) RowContext(campaign: str, row_key: str, ts: pd.Timestamp, position: int, affinity: np.ndarray | None)`.
  - `stable_seed(*parts: str) -> int`: the first 8 bytes of `blake2b("|".join(parts))` as an unsigned int.
  - `class Policy(Protocol)` with `name: str` and `slate(row: RowContext) -> tuple[int, int, int]`.
  - `RandomPolicy(n_items: int, salt: str)`, named `"random"`. Returns 3 distinct uniform items, seeded by `stable_seed(row.row_key, salt)`.
  - `SmartRanker(scores: np.ndarray, m: float, use_affinity: bool)` with `name="smart"` and `from_artifact(d: dict) -> SmartRanker`. `final_i = score_i·(m if affinity[i] > 0 else 1)`; returns the top-3 by `final_i`, ties broken by lower item id.
  - `BTSReplica(freq: dict[tuple[pd.Timestamp, int], np.ndarray], bucket_hours: int)` with `name="bts_replica"`, `from_frame(df: pd.DataFrame, n_items: int, bucket_hours: int) -> BTSReplica` (`df` columns `bucket, position, item_id, freq`), `prob(row: RowContext, item: int) -> float`, and `slate(row)`. The row's own position is sampled from `freq[(bucket(row.ts), row.position)]` with seed `stable_seed(row.row_key, "bts")`; the other slots are distinct fillers.

- [ ] **Step 1: Write the failing tests.**
```python
def test_random_policy_deterministic_and_distinct():
    p = RandomPolicy(80, "M"); r = RowContext("all", "main-all-7", ts0, 2, None)
    assert p.slate(r) == p.slate(r) and len(set(p.slate(r))) == 3

def test_random_policy_uniform_marginal():
    p = RandomPolicy(34, "M")
    picks = [p.slate(RowContext("men", f"k{i}", ts0, 1, None))[0] for i in range(200_000)]
    assert chisquare(np.bincount(picks, minlength=34)).pvalue > 1e-3

def test_smart_ranker_affinity_boost_changes_order():
    s = SmartRanker(np.array([0.010, 0.009, 0.001, 0.0005]), m=3.0, use_affinity=True)
    aff = np.array([0, 0, 1, 0])
    assert s.slate(RowContext("x", "k", ts0, 1, aff)) == (2, 0, 1)
    assert SmartRanker(s.scores, 3.0, False).slate(RowContext("x", "k", ts0, 1, aff)) == (0, 1, 2)

def test_bts_replica_sampling_frequencies():
    # freq for (bucket, pos=1) = [0.7, 0.2, 0.1]; 50k rows → empirical within ±0.01
```
- [ ] **Step 2: Run `uv run pytest tests/test_policies.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `policies.py`.** Sampling uses `rng.choice(K, p=freq)`; fillers come from `rng.choice` over the remaining items.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** (`feat: random, smart ranker and BTS replica policies`).

