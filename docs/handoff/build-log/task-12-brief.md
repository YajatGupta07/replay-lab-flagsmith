### Task 12: Submission documents

**Files:**
- Create/Modify: `README.md`, `LIMITATIONS.md`, `CITATION.md`, `docs/replay_diagram.png` (or `.svg`), `Makefile` (target `all-dry`)

**Interfaces:**
- Consumes: every `results/*` and `artifacts/*` output; `PREREG.md`.
- Produces: a README with the spec §13 sections in that order. The honesty box text is verbatim: "Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic." `make all-dry` runs the dry-run pipeline on the GitHub 10k sample.

- [ ] **Step 1: Write `Makefile` `all-dry`:** download the GitHub `obd/` sample CSVs (small; ask before downloading), build Parquet, Day-0, fit, then a dry-run replay of all runs. Run `make all-dry`. Expected: completes, writes dry-run mirrors.
- [ ] **Step 2: Write `LIMITATIONS.md`** (design §11, using the wording in `research_notes/.../replay_methodology.md` §7) **and `CITATION.md`** (Saito et al. 2021, OBD, CC BY 4.0; Li et al. 2011).
- [ ] **Step 3: Write the README.** Results sections are filled from `decision.json` and `validation.json` after the real runs.
- [ ] **Step 4: Verify that no secrets are in history.** Run `git log -p | grep -E "ser\.[A-Za-z0-9]|Api-Key [A-Za-z0-9]"`. Expected: no output.
- [ ] **Step 5: Commit** (`docs: README, limitations, citation, dry-run pipeline`).

