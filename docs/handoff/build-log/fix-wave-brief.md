# Consolidated fix wave (final, before live run)

Binding sources:
- `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md`
- `.superpowers/reviews/project-review-2.md` (its must-fix list, with file:line references)
- `.superpowers/reviews/improvements-research.md` (its "Verified Flagsmith facts" section)
- `docs/handoff/build-log/progress-ledger.md` (items marked "FIX BEFORE LIVE" and rulings R17–R19)

Fix everything below **test-first**, one commit per group. Every module keeps docstrings explaining the why.

## Group A: critical bugs
1. **C1 (script 40).** After Complete, do **not** POST results/refresh, because Flagsmith answers 400 once results are final. Poll `get_results` until `is_final` is true (with timeout), then save `results/flagsmith_results_{run}_final.json`.
   - Re-running on an already-completed and final experiment must not hang. If the final file exists or `is_final` is already true, skip.
   - Tests: a fake API answers 400 to refresh after Complete, and a re-run is a no-op.
2. **C3 (`31_analyse.py aa`).** JSON-serialise `ArmStats` with `dataclasses.asdict` (or equivalent). Test that `31 aa` writes valid JSON.
3. **C2 (ruling R18).** `31_analyse.py main` must not write `decision.json` unless `reconcile()` passes.
   - It may refresh results (respecting the 5-minute 429 limit) until counts reconcile, or a timeout. Then it applies the pre-registered rule once, to the reconciled results.
   - On timeout, exit non-zero with a clear message and write no decision.
   - `scripts/40` must also refuse unless `decision.json` records `reconciled: true`.
   - Update `PREREG.template.md` §5 wording accordingly. This is pre-tag, so it's allowed.
   - Tests.

## Group B: live-Flagsmith correctness (from improvements-research.md)
4. **`flagsmith_api.set_feature_value`:** use `PATCH /api/__future__/environments/{client_key}/features/{feature_id}/` with body `{"environment_default": {"enabled": true, "value": {"type": "string", "value": <str>}}}`. Assert the response reflects the value. Keep the old method only if something else still needs it. Tests.
5. **CLI `--json` shapes in `flagsmith_setup.py`:**
   - list commands return **bare arrays**;
   - project items are `{id, name, organisation}`;
   - environment items are `{id, name, api_key (client key), project}`;
   - `environment key create --json` returns `{id, key, name, active, created_at, expires_at}`.

   Fix `_pick`, `_adopt` and the key extraction. **`_adopt`:** on a list-command failure, retry once, then **raise** (do not fall through to create), unless the error clearly says the subcommand is unknown. Log a warning either way. Update tests and fakes to the real shapes.
6. **`ship.eval_identity`:** a missing feature in the output, or both `variant` and `value` absent, gets recorded as a MISMATCH for that identity (no KeyError). Tests.

## Group C: pre-registration integrity
7. **Read PREREG content from the tagged version.**
   - The rule text, hypothesis §1 and params SHA used by setup (main hypothesis), replay (params SHA check) and analysis (rule text printed) must come from `git show prereg:PREREG.md` once the tag exists. Before the tag, the working copy is fine.
   - If both exist and differ, abort with a clear message.
8. **Record a code fingerprint at tag time.**
   - Script 04 writes a `code_sha256` (a hash over `replay_lab/*.py` and `scripts/*.py`, sorted paths) into `PREREG.md` (template field).
   - The main replay and `31 main` recompute it and warn loudly (printed and stored in `decision.json` as `code_changed_since_prereg: true/false`) if it differs.
   - **Warn, don't abort:** bug fixes after the tag are allowed but must be disclosed.
9. **Tag time vs start.** Use the tag's commit time as now, but also record and store Flagsmith's `started_at`, plus the remote push evidence if a remote exists (`git ls-remote --tags origin prereg` → sha), in `decision.json`.
   - In README and DEMO wording, say "the tag's commit time precedes the experiment start". Do not claim it "proves the order".

## Group D: deferred FIX-BEFORE-LIVE items
10. **Dry run uses the rounded canonical params.** `scripts/20_replay.py` builds SmartRanker from `json.loads(canonical_ranker_params(artifact))["campaigns"]` in the dry run too. Test with full-precision floats: flag-built and dry-run slates are identical.
11. **Final params check guards against a stale environment document.**
    - Record `fs._environment_updated_at` (or the equivalent attribute, checked in the installed SDK source) before `update_environment()`. Abort if it didn't change.
    - Or re-read the flag value through the REST client.
12. **Timezone-naive `started_at`** in the tag check: localise it to UTC. Test.
13. **Day-0 D9:** `row_id` must be unique per (policy, campaign) file. It is count-only, so allowed before the tag. Test.
14. **`.gitignore`:** add `.env.tmp`, `.env.*.tmp`, `*.tmp/` and DuckDB's spill dir (`.tmp/`). Check that `git status` is clean of them.

## Group E: docs accuracy (Task 12 review and review-2)
15. **`LIMITATIONS.md:70`:** remove the retired "+50%". Use "see `artifacts/power.json`; amendment 1 estimates roughly +79% under the decision rule before real counts".
16. **README:** "on average 1 in K rows"; "about 50/50"; "the tag's commit time precedes the experiment start".
17. **`docs/demo/DEMO-SOURCE.md`:**
    - replace "exactly-once" with "exactly-once in our local accounting (Flagsmith may receive rare duplicates, which its dedup and the occurrence metric absorb)";
    - replace "proves the order of events" with "shows the tag's commit time precedes the experiment start";
    - fix any "exactly 1 in K" to "on average 1 in K".
18. **`scripts/all_dry.py`:** pass `-c commit.gpgsign=false -c tag.gpgsign=false` on its throwaway commit and tag.
19. **`docs/RUNBOOK.md`:**
    - add a sandbox-rehearsal checklist: verify the CLI list output, the flag-value write, the event metadata `experiment_id`, Complete, and the eval output on the sandbox before touching main;
    - add a "check the Flagsmith Usage page after sandbox" quota step;
    - add the `.env.tmp` warning;
    - make sure "prereg tag before ANY random-log replay" is stated.

## Done when
- Full suite green.
- `make all-dry` passes.
- No real `prereg` tag created.
- Secrets grep clean.
- One commit per group (A–E).
- Report written listing each item with its test and commit.
