### Task 10: Complete, ship and eval proof

**Files:**
- Create: `scripts/40_complete_and_ship.py`, `scripts/41_eval_proof.py`, `tests/test_ship.py`

**Interfaces:**
- Consumes: `FlagsmithAPI.complete_experiment`, `results/decision.json`, `flagsmith_ids.json`, the local identifier list `data/derived/identifiers_main.csv` (gitignored; written by Task 8's `identifiers_path`; columns `identifier, identity_sha, variant`).
- Produces:
  - `results/flagsmith_results_{run}_final.json`;
  - `results/eval_proof.txt`: 25 identifiers per arm × `flagsmith eval rec_strategy --identity <id> --json` value, ending with a summary line `N/N returned <value>`.
  - `ship_payload(decision: dict, option_id: int) -> tuple[str, int | None]`: `("variant", option_id)` if `decision["ship"]`, else `("control", None)`.

- [ ] **Step 1: Write the failing test.**
```python
def test_ship_payload():
    assert ship_payload({"ship": True}, 33) == ("variant", 33)
    assert ship_payload({"ship": False}, 33) == ("control", None)
```
- [ ] **Step 2: Run `uv run pytest tests/test_ship.py -v`.** Expected: FAIL. Implement `ship_payload` in `scripts/40_complete_and_ship.py` (importable). Run again. Expected: PASS.
- [ ] **Step 3: Complete the run scripts.**
  - `40_complete_and_ship.py`: completes `main` with `ship_payload`, then `validation` and `aa` with `"control"`, then waits and re-pulls the final results (`is_final`).
  - `41_eval_proof.py`: runs the CLI via `subprocess` with `-e $FS_EXPERIMENT_CLIENT_KEY`; it is transient, never uses `--persist`, and exits non-zero unless all 50 match.
- [ ] **Step 4: Commit** (`feat: complete with rollout decision and eval proof`).

