# Runbook for the live run

Run from the repo root. Keys live only in `.env` (never open or print it). Ask before any download, tag push or account change.

## Order

1. **Env:** fill `.env` from `.env.example` (`FLAGSMITH_API_KEY`, `FLAGSMITH_ORG`); setup writes the other keys.
   Setup writes keys to `.env.tmp` and renames it to `.env`. If a run crashes, **a leftover `.env.tmp` holds every key**: it is gitignored, but delete it (never open, print or commit it).
2. `10_flagsmith_setup.py` early (before the tag it creates every environment, warehouse, metric and the aa/validation/sandbox experiments, and safely refuses `main`), then the **sandbox rehearsal** below.
3. `00_download_data.py`, then `01_build_parquet.py`
4. `02_day0_checks.py` (D9 must pass: `row_id` unique per file)
5. `03_fit_smart.py`
6. `04_power_and_prereg.py` (writes `PREREG.md` with `code_sha256`, does not tag). Run it **right before tagging**: if code changes afterwards, the replay and analysis warn that the code differs from the fingerprint.
7. **Review `PREREG.md`**, commit it (with `artifacts/`).
8. **`git tag prereg` and push the tag.** Nothing after this changes the hypothesis, metric, windows or decision rule; every stage now reads the plan from the tag, and a differing working copy aborts (only section 11, the deviations log, may grow).
9. `10_flagsmith_setup.py` again (creates `main`, writes `smart_ranker_params`). `main` is refused without the `prereg` tag, and its hypothesis carries the tagged commit's SHA (never a merely committed PREREG.md). A params SHA mismatch between `smart_ranker.json` and `PREREG.md` stops setup. Screenshot the main experiment's hypothesis (PREREG commit SHA) and created date.
10. **Wait at least 5 minutes** (ingestion key cache).
11. `aa`: `11_start_experiment.py aa`, `20_replay.py --experiment aa`
12. `validation`: `11_start_experiment.py validation`, `20_replay.py --experiment validation`
13. `main`: `11_start_experiment.py main`, `20_replay.py --experiment main`
14. `30_refresh_results.py <run>` for each run (5-minute throttle between refreshes)
15. `31_analyse.py main` (refreshes until Flagsmith's counts reconcile with the mirror, then applies the rule once; on timeout it writes no decision, so rerun later; it refuses to overwrite a reconciled `decision.json` unless `--force`, which must be logged as a deviation), then `validation`, `aa`, `aa-study`
16. `41_eval_proof.py --phase before`
17. `40_complete_and_ship.py` (refuses without a passing "before" proof or a reconciled `decision.json`; safe to rerun)
18. `41_eval_proof.py --phase after`
19. `uv run streamlit run app/Home.py` (stop it when not recording: it polls the environment document every 60 s)
20. Fill the `⟨…⟩` placeholders in the README from `results/decision.json` and `results/validation.json`.

## Sandbox rehearsal (before touching `main`)

Every live-only code path runs here first, on the sandbox environment:

- [x] **CLI list output:** `flagsmith project list --json` and `flagsmith environment list -p replay-lab --json` print bare arrays (setup's `_adopt` refuses anything else).
- [x] **Flag-value write:** (2026-11-29: done on `smart_ranker_params` in the sandbox environment only; response echoed the value, Edge served it, the experiment environment still showed `pending`) on a throwaway standard flag in the sandbox environment, the `__future__` PATCH (`FlagsmithAPI.set_feature_value`) sets the value and the response echoes it.
- [x] **Event metadata:** (2026-11-28: Flagsmith n/sum 274/251 and 52/78 equal the mirror exactly; `experiment_id` on exposures not yet checked in the UI) `11_start_experiment.py sandbox`, `20_replay.py --experiment sandbox`, then in Flagsmith check the exposures carry `experiment_id` and run `30_refresh_results.py sandbox`. It prints only `as_of` and `is_final`, so open `results/flagsmith_results_sandbox_*.json` for the per-arm `n` and `sum` (dry-run expectation: about 268/242 identities and about 53/70 clicks).
- [x] **Edge vs SDK parity (I1):** (2026-11-28: PASS 10/10) `uv run python scripts/41_eval_proof.py --phase sandbox` runs `flagsmith eval rec_strategy_sbx` (remote/Edge) for 10 identifiers from `data/derived/identifiers_sandbox.csv` and compares each with the variant the SDK local evaluation recorded. It must print `RESULT: PASS`. **If any identifier disagrees, stop and report before starting `main`:** the "before" proof for main would fail the same way (switch that proof to SDK local evaluation first). Output: `results/eval_proof_sandbox.txt`.
- [x] **Eval output:** `flagsmith eval rec_strategy_sbx -i <sandbox identifier> --json -e <sandbox client key>` (CLI v2.0.0) prints the bare flag object `{"name", "enabled", "value", "reason", "variant"}`, not `{"flags": {...}}`; `ship.eval_identity` accepts both.
- [x] **Complete:** (2026-11-29) `rollout_decision=variant` worked: every identity, former control ones included, then got `smart` at weight 100 (`results/eval_after_complete_sandbox.txt`). **Results did not turn `is_final` on their own in 25 minutes; one refresh POST after Complete was accepted (202) and finalised them within seconds**, counts unchanged (`results/flagsmith_results_sandbox_final.json`). `analysis.wait_for_final` now sends that one refresh.
- [ ] **Quota (Yajat):** open Organisation → **Usage** in Flagsmith after the sandbox replay. About 500 events must count as a handful of requests, and about 500 "users in experiments". Stop and rethink if they don't (free plan: 50k requests/month, 100k users in experiments).

## Rules that must not be broken

- **Prereg tag before ANY random-log replay** (dry runs included). The code enforces this, and so does the process: no `20_replay.py` for `aa`, `validation` or `main` before the tag exists. Only the sandbox (synthetic rows) runs before the tag.
- **Do not edit the rollout (the experiment's traffic split) in Flagsmith before resuming** a replay that crashed or was stopped. Resume from the checkpoint with a new client; each experiment is replayed exactly once.
- Do not re-run a completed experiment; checkpoints refuse it.
- Never put a number in the README or video that the run did not produce.

## Practice run

`make all-dry` rehearses the local stages on synthetic data and creates no tag in this repo.
