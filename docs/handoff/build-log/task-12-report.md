# Task 12 report
Status: DONE. Files: README.md, LIMITATIONS.md, CITATION.md, docs/RUNBOOK.md, Makefile (all-dry, test), scripts/all_dry.py.
- all-dry: synthetic fixture (3 campaigns, 30k rows/day, ~80 s) -> zip -> 01 -> 02 -> 03 -> dry-run replays sandbox/aa/validation/main, in a temp copy with its own throwaway git repo + prereg tag. Real repo has no prereg tag (verified `git tag` empty). 30k rows/day needed so the 1/K +-10% offline acceptance check passes (3k failed).
- Synthetic Day-0 D7/D8 report FAIL (synthetic data); reported not raised, pipeline continues.
- README: spec 13 order, honesty box verbatim, Mermaid diagram, placeholders for results, scorecard table.
- Tests: 249 passed. Secrets grep: raw brief regex matches only test fakes/doc placeholders ("ser.x", "user.name" substring, "Api-Key ser.xxx" in research doc); 0 matches for real-length tokens. Not literally empty.
- Concerns: README line links go to files not line numbers; PNG diagram replaced by Mermaid; validation_chart image link dangles until live run; README says "about 80 s".
