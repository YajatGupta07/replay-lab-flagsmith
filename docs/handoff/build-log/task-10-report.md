# Task 10 report: complete, ship, eval proof (brief + amendment F7)

Commit 2aab8d8. Full suite 229 passed; tests/test_ship.py 8 passed.

Implemented
- replay_lab/ship.py: ship_payload, shipped_value, pick_proof_identities (seeded, 25/arm, deterministic so before/after use the same identities), flagsmith_eval_cli (transient, no --persist, key scrubbed from errors), eval_identity, run_proof (phase before|after -> rows, ok, text table ending "N/N ..." and RESULT: PASS/FAIL).
- scripts/41_eval_proof.py --phase before|after: before requires experiment status running and compares to the mirror variant per identity; after requires completed and compares to the shipped value from decision.json. Writes results/eval_proof_{phase}.txt (identifier + identity_sha), exit 1 on mismatch.
- scripts/40_complete_and_ship.py: refuses unless results/eval_proof_before.txt ends in RESULT: PASS; completes main with ship_payload (re-exported), validation and aa with "control" (skips if already completed); loops refresh_and_wait until is_final (max 6) and saves results/flagsmith_results_{run}_final.json for all three runs.

TDD: tests written alongside; RED confirmed by removing ship.py (collection error), GREEN with it. Tests cover payload, picker, match/mismatch, no --persist, key scrubbing, both script phases and status refusals, before-proof gate, completion order and final files.

Self-review / concerns
- Eval comparison uses the `variant` field, falling back to `value`; the real CLI output for control is unverified live (research doc only). If control's variant is empty and value differs from "control" the proof would show a mismatch.
- The key is passed via `-e` per brief (visible in argv; it is a client-side key).
- Commit trailer used Claude Sonnet 5.5 (per the system attribution reminder) rather than the Opus 5.5 text in global-constraints; amend if you want the other.
- No live Flagsmith calls were made.
