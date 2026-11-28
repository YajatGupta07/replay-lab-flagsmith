# Replay Lab: improvements research (facts, video, packaging, competitors)

Date: 2026-11-28 (Saturday). Deadline: 2026-11-29 20:00 IST (about 34 hours left).
Scope: read-only on the repo; GitHub source reading via `gh`, plus web fetches. Nothing was submitted or signed into. Builds on `docs/reviews/additions-research.md` and does not repeat it.

Evidence labels used below: **VERIFIED-SRC** (read in Flagsmith source or tests at `main` today), **VERIFIED-DOC** (read on the official docs or pricing page), **INFERRED** (follows from source but not exercised), **OPINION** (my judgement, not a measurement).

---

## 0. Two things that are not research but will sink the entry if missed

1. **The GitHub repo is currently PRIVATE** (`gh repo view YajatGupta07/replay-lab` returns `PRIVATE`, no topics, no homepage). The Rules require "a public GitHub repository, a README, and a short demo video" ([Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)). The local `README.md` is one line (`# Replay Lab`). Make it public (after a secrets scan and `git status` / `.env` check) and write the README before the submission window's last hours.
2. **Every team member must register on the hackathon page with a WeMakeDevs account** (Rules page), and no submission portal is named on the overview page. Register now, check the page's Submission tab and the Discord for the real portal, and submit a complete entry early, then update it.

---

## 1. Summary: top 7 recommendations, ranked by score gain per hour

| Rank | Action | Effort | When | Why it ranks here |
|---|---|---|---|---|
| 1 | **Fix the four Flagsmith call sites that differ from what the source says** (section 3.1: `set_feature_value`, warehouse handling, CLI JSON parsing, hypothesis constraints). | 0.5 to 1 h | before the live run | A wrong endpoint on `smart_ranker_params` blocks the PRE-TAG step and the whole run. Cheapest insurance on the list. |
| 2 | **Make the repo public and write the README as a scorecard map** with the hero chart, headline numbers, "reproduce in 2 minutes", "delete Flagsmith and what breaks", honesty box, badges (section 5). | 1 to 1.5 h | partly now (skeleton), numbers after the run | Rules require it. Most judges open the README before or instead of the video. Competing entries with 0 stars but strong READMEs (ForkCast, Turnout, Verdict) look far more finished than a one-line README. |
| 3 | **Record the video in two passes** (today: everything without result numbers; after the main run: the cold open, hero, result and decision shots), and **open with a 15 to 20 second cold open of the hero** ("predicted X, reality Y") before the problem statement (section 4). | 3 to 4 h total | today plus tomorrow morning | Video is 25% of the score and the organisers warn that a last-hour video "shows". The Open Bandit validation is the one thing nobody else has, so show it first. |
| 4 | **Static no-login "judge page"** on GitHub Pages (`docs/index.html`, one `build_site.py`) with hero chart, decision, A/A, SRM, Flagsmith screenshots, raw Flagsmith results JSON. | 1.5 to 2 h | after the run | Judges may not be able to open your Flagsmith project or run Streamlit. INTENT, Interface Wars and Uninvited all ship one (earlier research). Requires the repo to be public (free Pages). |
| 5 | **Commit raw evidence** (`results/flagsmith_results_*.json`, 4 to 6 Flagsmith screenshots including the experiment page showing the hypothesis text, warehouse card and audit log) and a `make reproduce` that recomputes n, CTR, lift, interval and chance to win from the committed Flagsmith JSON and prints "matches Flagsmith: yes". | 1 h | after the run | The Flagsmith-use proof a judge can check without access. This is the "delete Flagsmith and see if behaviour changes" test, answered with files. |
| 6 | **Two cheap PRE-TAG declarations** if they fall out of existing code: a negative-control policy in the validation (lowest-CTR items must score clearly below random) and the candidate/ablation table on the train window. Declare both in PREREG as non-decisional. | 0.5 to 1 h | before the `prereg` tag only | Shows the method discriminates in both directions, which directly answers the obvious judge question "does your validation just agree with anything?". |
| 7 | **Zero-effort extras**: star Flagsmith (AirPods raffle), add repo topics (`flagsmith`, `toggle-wars`, `ab-testing`, `off-policy-evaluation`), add a "bring your own randomized log" section to README (10 lines, no new code), and a "where this works next" sentence. | 20 min | any time | Impact criterion rewards honest, reusable scope. |

Peeking study (candidate D in the earlier report): still worthwhile only if everything above is done by tomorrow midday. Issue #9135 is still open with 0 comments as of today.

---

## 2. What is already strong (do not touch)

- Nobody else in Track 01 replays recorded human behaviour with an unbiased estimator and validates it against a live deployment. GitHub search found no other repo (created since Nov 14) with Open Bandit, bandit, propensity, off-policy or counterfactual-replay terms next to Flagsmith. The only hit for "open bandit dataset" is the Replay Lab repo itself.
- Pre-registration, guards, hash-locked ranker, local SRM, reconciliation and the A/A study are all now well above the Track 01 baseline.

---

## 3. Verified Flagsmith facts

Base URLs: backend `https://github.com/Flagsmith/flagsmith/blob/main/`, CLI `https://github.com/Flagsmith/flagsmith-cli/blob/main/`, engine `https://github.com/Flagsmith/flagsmith-engine/blob/main/`.

### 3.1 (a) Setting a standard flag's value in an environment

**Our current code** (`replay_lab/flagsmith_api.py::set_feature_value`): `GET environments/{client_key}/featurestates/?feature=<id>`, pick the row with no identity and no feature_segment, then `PATCH environments/{client_key}/featurestates/{id}/` with `{"feature_state_value": "<raw string>", "enabled": true}`.

What the source says:

| Fact | Source | Status |
|---|---|---|
| `GET /api/v1/environments/{client_key}/featurestates/?feature=<id>` exists. Queryset is the environment's feature states with `feature_segment=None` and `identity=None`, so it already returns only the environment-default row. The `feature` filter works. | `api/features/views.py` (`EnvironmentFeatureStateViewSet.get_queryset`, `BaseFeatureStateViewSet._apply_query_param_filters`) | VERIFIED-SRC |
| The integration test updates the value with **PUT**, not PATCH, sending the full row: `{"id", "feature_state_value": "new-value", "enabled", "feature": <id>, "environment": <id>, "identity": null, "feature_segment": null}`, and asserts `response.json()["feature_state_value"] == new_value`. No test uses PATCH or a partial body. | `api/tests/integration/features/featurestate/test_environment_featurestate_viewset.py` | VERIFIED-SRC |
| `FeatureStateSerializerBasic.feature_state_value` is declared as a `SerializerMethodField` (read-only in DRF), so a partial PATCH that only carries `feature_state_value` is not covered by any test and may silently update only `enabled`. | `api/features/serializers.py` L674-701 | INFERRED (risk) |
| The endpoint's own schema says it "Applies to environments without v2 feature versioning (`use_v2_feature_versioning: false`)". New Cloud environments can be created with v2 versioning on, decided by an org-level OpenFeature flag (`enable_feature_versioning_for_new_environments`). The `environment` JSON has a `use_v2_feature_versioning` field. | `api/features/views.py` L879-886; `api/environments/models.py` L154, L223-235 | VERIFIED-SRC |
| **The call the official CLI v2 uses for every value change** is `PATCH /api/__future__/environments/{client_key}/features/{feature_id}/` with `{"environment_default": {"enabled": true, "value": {"type": "string", "value": "<text>"}}}` (types `string`, `integer`, `boolean`; value is always a string). It also exists as `PUT` (replace semantics). It answers 200 with the flag's full state. Its permission check accepts a Master API key. It refuses with 409 `change_requests_enabled` if the environment has change-request workflows. Minimum Flagsmith 2.263.0. The `__future__` prefix is explicitly "subject to change" but is what the CLI and the experiment Complete code path (`update_flag(...)` in `_apply_rollout_decision`) both use. | `flagsmith-cli/internal/api/client.go` (`UpdateFlagRequest`, `FlagStateUpdate`, `FeatureValue`, `updateFlagPath`, `MinFlagWriteVersion`); `api/features/future/views.py`; `api/features/future/permissions.py`; `api/experimentation/services.py::_apply_rollout_decision` | VERIFIED-SRC |
| Equivalent CLI: `flagsmith flag update smart_ranker_params --value '<json text>' --type string` (with `-e <client key>`). | `flagsmith-cli/internal/cmd/flag_update.go` | VERIFIED-SRC |

**What code must change:** replace the body of `set_feature_value` with the `__future__` PATCH. `FlagsmithAPI._base` ends in `/api/v1/`, so the new path needs a second base. Minimal change:

```python
def set_feature_value(self, env_key: str, feature_id: int, value: str) -> dict:
    url_path = f"../__future__/environments/{env_key}/features/{feature_id}/"  # simplest: build from base.replace("/v1/", "/__future__/")
    body = {"environment_default": {"enabled": True,
                                    "value": {"type": "string", "value": value}}}
    return self._call("PATCH", url_path, body)
```

Cleaner: give `FlagsmithAPI` a `_future_base = base_url.replace("/api/v1/", "/api/__future__/")` and a `_send(..., base=...)` argument. Update the matching test (`tests/` for `set_feature_value`) to assert the new URL and body. Keep a fallback to the old classic route only as a second attempt on a 404, and if you keep it, use **PUT** with the full row shape from the integration test. Also read the response and assert `response["environment_default"]["value"]["value"] == value` (the endpoint returns the resulting state) so a silent no-op is impossible; then also check `len(value.encode()) <= 20000` as already planned.

### 3.2 (b) Flagsmith CLI v2 `--json` shapes

CLI v2 latest release: v2.0.0 (2026-08-21). Global flag `--json` (env `FLAGSMITH_JSON_OUTPUT`), `--jq`, `-p/--project`, `-e/--environment` (client-side key, env `FLAGSMITH_ENVIRONMENT`) (`internal/cmd/root.go`). Every list command renders **a bare JSON array** (never wrapped in `results`), `[]` when empty (`internal/cmd/render.go`). Project, Environment and Organisation items carry the server's **full raw object**, with the curated fields below always present (`internal/api/client.go`, `rawItem`):

| Command | JSON output | Always-present fields | Source |
|---|---|---|---|
| `flagsmith project list --json` | array of project objects | `id` (int), `name`, `organisation` (int id), `use_edge_identities` (bool), plus other raw server fields (do not rely on them) | `internal/cmd/project.go`, `internal/api/client.go` L480-500 |
| `flagsmith environment list --json` (needs project context, `-p`) | array of environment objects | `id`, `name`, **`api_key`** (this is the client-side key, not a server key), `project` (int), `description`, `use_v2_feature_versioning` | `internal/cmd/environment.go`, `client.go` L1033-1041 |
| `flagsmith environment create <name> --json` | one environment object (same fields) | as above; the human line "Created environment ..." goes to stderr | `environment.go` L119-139 |
| `flagsmith environment key create <env> --name <n> --json` | one object **without raw passthrough**: `{"id", "key", "name", "active", "created_at", "expires_at"}`. `key` is the `ser.` server-side key, shown once. The hint line "Store this now" goes to stderr. | `environment.go` L305-335, `client.go` L1095-1102 | VERIFIED-SRC |
| `flagsmith environment key list <env> --json` | array of the same object, with `key` omitted (omitempty) | | VERIFIED-SRC |
| `flagsmith eval <feature> -i <id> --json` | `{"$schema": "...", "flags": {"<feature>": {"name", "enabled", "value", "reason"?, "variant"?}}}` ; `reason` and `variant` are `omitempty` | `internal/cmd/evaluate.go` L40-66 | VERIFIED-SRC |

**What code must check:**
- Any parser that does `data["results"]` on `project list` / `environment list` output is wrong; it must treat the stdout as a list. Match environment by `name`, read the client key from `api_key`, the project by `name` or `id`.
- Read the server key from `key` in the `environment key create --json` stdout and never log it. Remember that `key list` never returns the value, so setup must save the key into `.env` immediately and never rely on listing it later (the existing "write straight into `.env`, mode 600" design is right).
- `eval --json`: `variant` can be absent. `replay_lab/ship.py::eval_identity` already uses `flag.get("variant") or flag.get("value")`, which is correct. Keep it.
- `eval` is transient by default (`--persist` opts out); it evaluates through the Go SDK against Edge with `-e <client key>`, so it needs the client key, not the `ser.` key.

### 3.3 (c) Does `flagsmith eval --json` return `variant` for control after an experiment completes?

- **Engine level: yes.** For any feature that has variants in its context and an identity key, `get_flag_result_from_context` sets `variant = "control"` by default and overrides it with the matched variant's `key`; it only stays `None` when the feature has no variants or there is no identity key (`flagsmith-engine/flag_engine/segments/evaluator.py`, function `get_flag_result_from_context`).
- **What Complete does:** `_apply_rollout_decision` serves the decision from the environment default and removes the rollout override: for `variant` it writes weights `100` for the chosen option and `0` for every other option; for `control` it writes `0` for all options; for `disable` it only sets `enabled=false`. The rollout segment is kept (it records the audience) (`api/experimentation/services.py`, L682-724). So after completing with the winner, every identity lands in the winner's 100% band and `variant` is the winner's key. After a `control` decision, every identity gets `variant: "control"` at the engine level.
- **Caveat (INFERRED):** the `eval` command goes through Edge via the Go SDK, and the Edge API implementation is not public, so "variant is populated on the wire for control" is not verifiable from source. Our fallback (`variant or value`) makes the proof robust either way: control's flag value is `"control"`.
- **Cheap check:** during the sandbox plumbing test, run `flagsmith eval rec_strategy -i some-id --json -e <key>` once and keep the output. If `variant` is absent for control, nothing changes in code.

### 3.4 (d) How "users in experiments (100k)" on the free plan is counted

- The pricing page lists the free plan as "Up to 100,000 Users in Experiments" and does not define the counting rule (per month, unique identities or lifetime) ([pricing](https://flagsmith.com/pricing), read today). A pricing tracker records the limit as added between 19 and 26 Oct 2026.
- I found **no enforcement or counting code** in the public repo (searches for `experiment_users`, `users_in_experiments`, `max_experiment` returned nothing). The limit lives in the SaaS billing layer, which is not public. **UNRESOLVED.**
- Practical answer: our planned total is about 72k accepted identities across all environments (handoff section "Env / Run / Accepted"). Under any plausible rule (unique identities per environment, unique exposures across environments, or events) that is under 100k. Things that could push it over: re-running the same replay into the same environment (do not; use a new identifier namespace or a new environment if a run must be repeated), leaving the sandbox with big test runs, or the limit counting every exposure event instead of unique identities (one exposure per accepted identity, so still about 72k). Keep the dry-run and plumbing tests small (under 2k identities) and do not run a second full main replay. If a message about the limit appears, ask in the hackathon Discord or support@flagsmith.com (the pricing page names that address). Do not spend more time on this.

### 3.5 (e) `POST warehouse-connections/ {"warehouse_type":"flagsmith"}`

**VERIFIED-SRC: it works, with three details that matter.**
- A unit test posts exactly `{"warehouse_type": "flagsmith"}` and asserts `201`, `status == "created"`, `config is None`, `name == "Flagsmith Warehouse - <env name>"` (`api/tests/unit/experimentation/test_views.py` L66-81). The Flagsmith warehouse type takes no config or credentials (`api/experimentation/warehouses/flagsmith.py`: `validate_config` rejects any config, `validate_credentials` raises "take no credentials").
- **A second POST returns `409`** ("This environment already has an active warehouse connection.") (same test file, L84-102), and there is a DB unique constraint of one active connection per environment (`api/experimentation/models.py`).
- **On Flagsmith Cloud, creating an environment may already auto-create the connection**: `Environment.auto_connect_warehouse` runs `ensure_flagsmith_warehouse_connection` after create, which creates a connection named just `Flagsmith` when the org's warehouse flag config has `auto_connect_flagsmith` (`api/environments/models.py` L187-191, `api/experimentation/services.py` L154-175). So the right order is: **GET list first, POST only if empty, treat 409 as success**. Our `flagsmith_setup.py` (L216-227) already lists first, which is correct; add an explicit 409 handler in `create_flagsmith_warehouse` for the race.
- The admin-only permission applies: non-admins get 403. An organisation Master API key passed the integration tests in other endpoints, but I did not find a test for warehouse create with a master key. If it 403s, create it once in the dashboard (Environment Settings, Warehouse, Flagsmith, Enable).
- **`POST .../{id}/test-warehouse-connection/` on a Flagsmith-type connection returns 200 and moves the status to `pending_connection`, then refreshes from event stats** (`api/experimentation/views.py` L189-205). It does not return 400. Our `test_warehouse` call is fine. The status turns `connected` only when the first event arrives, "up to a few hours" ([docs](https://docs.flagsmith.com/experimentation/connect-a-warehouse)). Docs also say the warehouse "must be in place before you can create experiments"; it does not need to be Connected.

### 3.6 (f) Experiment hypothesis max length

- `Experiment.hypothesis = models.TextField()` with no `max_length` (`api/experimentation/models.py` L174), exposed through a plain ModelSerializer field with no extra validator (`serializers.py` L365-372), and a search of the frontend found no `maxLength` for it. **There is no enforced maximum.**
- It is **required and cannot be blank** (a `TextField()` without `blank=True`). Our setup sends a non-empty value; keep a test asserting the hypothesis string is not empty.
- Practical limit: put H1 plus `prereg=<sha>; PREREG.md sha256=<hash>` in it, keep it under about 1,500 characters so the dashboard card stays readable. A long PREREG section 1 is fine technically, but a judge reads the dashboard card.

### 3.7 Other facts picked up while reading (useful, cheap)

- Experiment `POST /complete/` requires a decision or it raises "Cannot complete an experiment without a rollout decision" (matches our API wrapper). On Complete, final results and exposures are recomputed (`compute_experiment_results`, `compute_experiment_exposures`), and fix #9140 ("compute final results when an experiment is completed") landed yesterday (2026-11-27). After completing, wait a minute before you pull the "after" results and re-pull rather than trusting the last cached payload.
- Docs for ending an experiment with a rollout choice were added 2026-11-27 (#9141). Worth a one-line mention in the video: "Complete picks the winner and Flagsmith serves it from the default."
- #9128 (`srm_p_value` null) is still open and has 4 comments today, including a note that the dashboard still shows "Winner Probability Confirmed" when SRM cannot be computed. Your local sign-flip SRM is therefore a genuine value-add; say so in the README in one sentence.
- #9135 (peeking), #9154 (variant keys dropped), #8766 (variant edits unlocked) are all still open. #9154 has 0 comments.

---

## 4. Demo video playbook

Sources for what the organisers want: [How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md) (2 to 3 minutes; about 15 seconds on the problem; most time on the working project; clear Flagsmith role; do not record in the last hour; video is a quarter of the score and the only part most judges watch fully) and the [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules) (no length or hosting limit). A hackathon video production guide ([AI Tinkerers](https://aitinkerers.org/docs/public/video_production_guide.md?markdown=1)) says 2 to 3 minutes, about 30 seconds of overview then the working product, not slides, mention sponsor tools, and that polish does not affect judging. I could not find a public list of WeMakeDevs winners with judge feedback (the "Flip the Switch" directory lists 702 projects without winners), so everything below beyond those two sources is **OPINION** grounded in the competing entries I read.

### 4.1 Structure for Replay Lab (target 2:40, hard cap 2:55)

| # | Time | Beat | Notes |
|---|---|---|---|
| 0 | 0:00 to 0:18 | **Cold open on the hero**: the validation chart, voice only: "My Flagsmith replay predicted 0.xx% click-through. The real algorithm, running live on real shoppers, got 0.yy%. Here is how, with zero users." | Real numbers only. Recorded after the run. Static chart with the error bars drawing in is enough. |
| 1 | 0:18 to 0:33 | Problem: hard-coded `p_click` snippet beside a fake "B wins" page. "The script decides who wins." | One shot, one sentence. Keep the 3-line code visible 4 seconds. |
| 2 | 0:33 to 0:58 | The replay trick, animated in 4 steps with the casino analogy. | Excalidraw or Keynote build steps. Voice is the trick; the diagram only reveals one box per sentence. |
| 3 | 0:58 to 1:25 | Flagsmith doing the work: flag with `smart` variant, `smart_ranker_params` JSON, experiment page showing the hypothesis text with the PREREG SHA, warehouse card with events. Say "delete Flagsmith and nothing assigns, records, scores or ships." | Cursor movement slow, zoom 125%. This is the Use of Flagsmith minute. |
| 4 | 1:25 to 1:40 | Terminal: `git tag prereg`, then the replay counters running (sped up 4x). | Fast; do not read numbers aloud. |
| 5 | 1:40 to 2:05 | Result: Flagsmith results page, then the app's decision panel. Say lift and interval in words ("somewhere between a and b percent better"), then the pre-registered rule and the decision. | If the honest outcome is "not shown", the same slot works; judges reward the explained version. |
| 6 | 2:05 to 2:25 | Ship: `41 --phase before`, `40_complete`, `41 --phase after` with 25/25. | Show the two PASS lines large. |
| 7 | 2:25 to 2:40 | Honesty card plus "any team with randomised logs can pre-test a change on recorded users" plus repo URL. | Card stays up 4 seconds with captions. |

This moves the hero from 1:35 (DEMO-SOURCE) to the first 18 seconds, which the earlier research and the organisers' emphasis on a quick, clear read both support, and the cold open doubles as the thumbnail frame.

### 4.2 Tips specific to a stats-heavy project (OPINION)

- **One number per shot, on screen at least 3 seconds, and spoken once.** Never read the interval digits; say what they mean. Show the number large (80pt+), the unit and the source ("Flagsmith results page") in a small caption.
- **Constant colours:** control grey, smart in Flagsmith purple, truth/live in white or amber, across the chart, the Flagsmith screenshots and the app. Re-use the same colours in the README chart.
- **Draw the claim, not the formula.** The only formula-ish content is the 1-in-K acceptance picture and the "match or skip" arrow. Skip Wilson, IPW, bootstrap on screen; they live in the README.
- **Credibility props that are cheap:** the `prereg` tag line in a terminal, the "245 tests" badge on the README (briefly), and one shopper in the explorer (accepted and rejected). Do not show `.env`, the shell history, the org name or avatar.
- **Say the limits once, early enough to be believed:** "recorded impressions from Nov 2019, one shop". The earlier research and Interface Wars show judges like fragile results flagged by the author.
- **Voice:** record voiceover separately from the screen capture, in a quiet room, from a script that is read at normal speed; re-record sentences rather than editing around mistakes. Add burned-in captions (judges often watch muted); YouTube auto-captions then corrected, or export an SRT from the script and burn it in with the editor.
- **Tools:** Screen Studio (Mac) for smooth zoom and cursor follow if you already have it; otherwise QuickTime plus iMovie or DaVinci Resolve. Excalidraw for the animated diagram (use its "export each build step as PNG" and fade in the editor; do not hand-animate). Loom is acceptable but its watermark and compression make dense charts blurry; export 1080p MP4 and upload to YouTube unlisted (competing entries use YouTube, Drive and Vercel pages; YouTube is the most reliable).
- **Recording order that protects the schedule:** (1) today, record screen takes for beats 1 to 3 plus terminal takes for beat 4 and 6 on the sandbox flow (a clearly labelled "sandbox" run is fine for showing the mechanics, not for numbers); (2) tomorrow morning after the main run, record beat 0 and beat 5 and any chart; (3) record the voiceover last, one pass, then edit. Leave at least 2 hours before 20:00 IST for export and upload, and check the final file plays on a phone.
- **Thumbnail/title:** "Replay Lab: a real Flagsmith A/B test on 2.7M real shopper clicks (Toggle Wars Track 01)".

---

## 5. README and submission packaging checklist

Patterns copied from what the strongest entries do (read today: [Turnout](https://github.com/tharunkumardeveloper/turnout) 10 stars, [ForkCast](https://github.com/ShambhaviCode/ForkCast), [Verdict](https://github.com/Daimx1214/verdict), [Did It Win?](https://github.com/Glitch-On/did-it-win), plus INTENT and Interface Wars from the earlier report).

Top of README (above the fold, in this order):
- [ ] Title, one-line pitch: "Most teams fake their users. Replay Lab replays real shoppers' recorded clicks through a Flagsmith experiment and checks the method against what really happened live."
- [ ] Row of links: **Video**, **Judge page**, **Pre-registration (git tag `prereg`)**, **How Flagsmith is used**, **Reproduce in 2 minutes**, **Limits**.
- [ ] Badges (shields.io, static): `Toggle Wars | Track 01`, `Flagsmith Experimentation`, `tests | 245 passing` (only if the final run still passes), `license`, `python`, and optionally `data | Open Bandit Dataset (CC BY 4.0)`. ForkCast and Turnout both use this style.
- [ ] **Hero chart** embedded (PNG from `results/validation_chart.png`) and **four headline numbers**: rows replayed, accepted identities per arm and Flagsmith n, lift with the 95% interval and decision, validation error versus the live BTS result.
- [ ] **Honesty box**: "Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019), one shop; not live traffic."
- [ ] **Scorecard table**: rows Use of Flagsmith, Impact, Creativity, Demo video, Track 01 checklist (hypothesis, versions behind a flag, metric from real events, results you can explain), each with a link to the file, screenshot or video timestamp.
- [ ] **"Delete Flagsmith and what breaks"**: one short list (assignment, exposure and conversion events, inference, remote-config ranker, shipping via Complete, CLI eval proof). Matches the organisers' own test.

Below the fold:
- [ ] **Reproduce in 2 minutes** (no keys): `git clone`, `uv sync`, `uv run python scripts/reproduce.py` (or `make reproduce`), which reads the committed `results/flagsmith_results_*.json` and the mirror, recomputes n, CTR, lift, interval and chance to win, and prints `matches Flagsmith: yes`. Also `make all-dry` for the dry-run replay if it exists. State exactly what success looks like in one code block.
- [ ] **Full run** instructions with the environment variables (`FLAGSMITH_API_KEY`, `FLAGSMITH_ORG`, and what each does), the order of scripts, expected durations (replay about 30 s; Flagsmith results throttle 5 minutes), and "keys never in the repo". The organisers: "The README cannot assume your laptop."
- [ ] **Evidence folder** `docs/evidence/`: raw Flagsmith results JSON, experiment page screenshot with the hypothesis text, warehouse card, audit-log screenshot, the timeline PNG (tag time < experiment created < started < first exposure).
- [ ] **Pre-registration section**: link to the tag, show the guard in `replay_lab/guards.py` in 5 lines, note that tag creation time is locally forgeable and the commit SHA stored inside Flagsmith plus the push history is what anchors it.
- [ ] **How it generalises**: "any team with a uniformly randomised log" plus a 10-line contract (columns `ts`, context, logged action, `click`, K) and a pointer to the 10k Open Bandit sample for a tiny runnable example. No new framework.
- [ ] **Limits and next steps** (one short list): offline replay, 1/K acceptance limits power, slot-wise validity, one shop and week, Flagsmith SRM null (#9128) so SRM is computed locally. One sentence on where it works next (other randomised logs).
- [ ] **Credits and licence**: Open Bandit Dataset (Saito et al., 2021, CC BY 4.0), Li, Chu, Langford and Wang (WSDM 2011), your repo licence.
- [ ] Do not name or criticise other entries.

Static judge page (GitHub Pages):
- [ ] `scripts/build_site.py` writes `docs/index.html` from `results/*.json` and the chart PNGs; enable Pages on `/docs` (needs the repo public); one file, no server, no login. Include the hero, the headline numbers, the decision text, A/A and SRM, the evidence screenshots, links to video and repo. Fallback if time is short: skip the page and make sure the README embeds the same charts (do not spend over 2 hours).

Submission mechanics:
- [ ] Repo public; topics added; description set; homepage set to the Pages URL or video.
- [ ] Every team member registered on the hackathon page; find the actual submission form or portal; submit a complete entry once the main run is done and update it later.
- [ ] Video link works logged out (YouTube unlisted works), plays on mobile, has captions.
- [ ] Secrets scan before making public (`run_secret_scanning` via the GitHub tooling, or `git log -p | rg 'ser\.|Api-Key'` on the repo and a look at `.env` handling).

---

## 6. Competitor snapshot (GitHub, 2026-11-28 evening)

Method: `gh search repos` for Flagsmith repos created since Nov 14, sorted by stars and by update, plus targeted queries ("open bandit dataset", "off-policy evaluation", "counterfactual replay", "propensity", "replay evaluation recommender", "recorded traffic replay"). Private repos are invisible; counts are lower bounds. Roughly 100 Flagsmith repos were updated in the last two days; the large majority are Track 02 to 04 tooling, agents and skills.

**Direct answer: has anyone else done replay, logged-bandit or real recorded data?** No. Only the Replay Lab repo matches "open bandit dataset". The off-policy/counterfactual hits are unrelated academic repos (StructOPE, SCIS OPE, uplift-targeting) with no Flagsmith link. The closest in spirit:

| Repo | Track | What it is | Evidence it shows | Gap versus Replay Lab |
|---|---|---|---|---|
| [Delta17920/intent](https://github.com/Delta17920/intent) | 01 | Replays Amazon ESCI queries through a Flagsmith experiment of two rankers; ends "keep old ranker". | Public static dashboard, demo script | Human relevance labels, not behaviour; no live-deployment validation. |
| [Daimx1214/verdict](https://github.com/Daimx1214/verdict) | 01 | Documentation assistant: screens 8 retrieval configs offline, then a live Flagsmith experiment, ends "keep control" (interval -5.0 to +17.0, SRM check, guardrails). | Live site, Drive video link, evidence screenshots, locked metric, pre-registered protocol, a traffic disclosure that all participants were simulated | Strong honesty and packaging. Traffic is simulated (0 real participants, as it says itself). |
| [7dracoder/preflight-flagsmith](https://github.com/7dracoder/preflight-flagsmith) | 02/03 | Rehearses a proposed Flagsmith config change against 5,000 sampled identities. | CLI output example, exit codes | Simulated identities; not an experiment on behaviour. |
| [tharunkumardeveloper/turnout](https://github.com/tharunkumardeveloper/turnout) | 03 | Whole-site A/B proxy; 10 stars; highest polish. | Headline numbers, at-a-glance table, 2:50 video, 700 tests | Different track; the README template to beat. |
| [ShambhaviCode/ForkCast](https://github.com/ShambhaviCode/ForkCast) | 01 | Forecast, rehearse and read an A/B test (3-field vs 6-field signup); live app, badges, screenshots, SUBMISSION.md. | Visual polish, wiring checks, guardrail | Simulated visitors; common-idea lane. |
| [Glitch-On/did-it-win](https://github.com/Glitch-On/did-it-win) | 01 | Plain-English A/B result reader that matches Flagsmith's numbers; tests whether the plain-English interval changes ship calls. | Tests match Flagsmith's figures to one decimal, EXPERIMENT.md | Visitors are other hackathon participants; tiny N likely. |
| [sahu-SuMiT/headline-lab](https://github.com/sahu-SuMiT/headline-lab), [rxp017/one-more-try](https://github.com/rxp017/one-more-try), [Mounesh-S/rollback-drill](https://github.com/Mounesh-S/rollback-drill), [CallMeAtif/agent-docs-lab](https://github.com/CallMeAtif/agent-docs-lab), [TUMO-MOGAME/heirloom-toggle-wars](https://github.com/TUMO-MOGAME/heirloom-toggle-wars), [Mcarl97/bous-paw-experiment](https://github.com/Mcarl97/bous-paw-experiment) | 01 | Landing page, game, drill, docs-for-agents, planner and top-up-fee tests. | Guardrail metrics, honest small-N notes | Crowded lane: real but small human traffic or agents; no unbiased estimator, no validation. |
| [LangerSword/docket](https://github.com/LangerSword/docket), [iamAdarshh/experiment-doctor](https://github.com/iamAdarshh/experiment-doctor), [roybishal362/preflight-flagsmith](https://github.com/roybishal362/preflight-flagsmith), [abhi-0404/lander-flagsmith](https://github.com/abhi-0404/lander-flagsmith) | 01/02 | Tooling that audits Flagsmith experiments or refuses to ship on noise. | Wiring checks, release gates | Meta-tools; none run an experiment on real behaviour. "Refuse to ship on noise" alone is not unique any more. |

Takeaways:
- Strongest entries by polish are Turnout (10 stars) and ForkCast, Verdict and the earlier INTENT, Interface Wars and Uninvited: each has a live link or static page, screenshots, an honest limits section, and a video link at the top.
- Pre-registration, A/A, SRM, guardrails and honest "keep control" outcomes are now common; do not lead with them. Lead with **recorded real human behaviour plus validation against a live algorithm**.
- Most Track 01 entries run on simulated or tiny traffic and say so. Replay Lab's honest framing ("recorded, not live") is consistent with the tone judges are seeing, and its 2.7M real impressions are the differentiator.
- The Flagsmith "Complete experiment with a rollout decision" flow shipped as a docs update yesterday (#9141), so a clear on-screen Complete moment will read as current to judges.

---

## 7. Cheap, high-value additions that do not break "one experiment done well" or the pre-registration

| Addition | Effort | Phase | Notes |
|---|---|---|---|
| Cold-open hero shot and a thumbnail from it | 20 min | post-run | Free Creativity/Demo gain. |
| README scorecard map, headline numbers, reproduce block | 1 to 1.5 h | post-run | Rank 2 above. |
| Evidence folder with raw Flagsmith JSON, screenshots and `make reproduce` | 1 h | post-run | Rank 5. |
| Timeline PNG: tag time, experiment created, started, first exposure, ended | 1 h | post-run | From the earlier report (candidate B). Uses fields already returned by the API. The video can show it for 5 seconds as the "I did not peek" proof. |
| Negative-control policy and train-window candidate table (declared in PREREG as non-decisional) | 0.5 to 1 h | PRE-TAG only | If either is not trivial, skip it; do not edit PREREG after the tag. |
| "Bring your own randomised log" README section | 20 min | any | Impact, no code. |
| One-line "Impact" sentence in the video and README: a team can pre-test a change on recorded users before exposing a single live user; "zero live shoppers saw the worse ranker" as the risk-avoided framing | 5 min | any | Impact criterion rewards honest scope. |
| Star Flagsmith, repo topics, registration on the hackathon page | 10 min | now | |

---

## 8. Do-not-do list

- Do not change the metric, windows, variants, decision rule, ranker or the hypothesis text after the `prereg` tag. This includes "just fixing" the hypothesis length.
- Do not add a third arm, a bandit or adaptive weights, a second dataset, segment audiences, Track 03 self-hosting, MCP or an AI agent, a live streaming dashboard or an animated HTML explainer. (All previously ruled out; nothing in today's research changes that.)
- Do not edit variants, keys or weights on a running experiment (#8766), and do not create the feature with `multivariate_options` (#9154; use `feature variant add --key`).
- Do not rely on Flagsmith's `srm_p_value` (#9128) or on the dashboard's "Winner Probability Confirmed" banner; keep the local SRM and the two-condition rule.
- Do not re-run the full main replay into the same environment (identity quota ambiguity, duplicated exposures). If a rerun is unavoidable, use a new environment and say so.
- Do not put any number in the video or README that the actual run did not produce, and do not say "live users", "Bayesian engine" or "proves it will work today" (DEMO-SOURCE section 12 already says this).
- Do not show `.env`, the org name, avatar, API keys or shell history on screen, and do not make the repo public before a secrets scan.
- Do not spend the last two hours on features. Reserve them for upload, link checks (logged out, on a phone), the submission form and a final README read.
- Do not name or criticise other entries.

---

## 9. Sources

Flagsmith source and tests read today (GitHub `main`):
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/models.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/serializers.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/services.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/views.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/warehouse_validation.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/warehouses/flagsmith.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/tests/unit/experimentation/test_views.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/features/views.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/features/serializers.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/features/future/views.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/features/future/permissions.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/tests/integration/features/featurestate/test_environment_featurestate_viewset.py
- https://github.com/Flagsmith/flagsmith/blob/main/api/environments/models.py
- https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/set-up-with-a-coding-agent.mdx
- https://github.com/Flagsmith/flagsmith-engine/blob/main/flag_engine/segments/evaluator.py
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/project.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/environment.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/render.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/evaluate.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/flag_update.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/api/client.go
- https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/auth/kind.go
- Issues: https://github.com/Flagsmith/flagsmith/issues/9128, /9135, /9154, /8766

Docs and hackathon pages: https://docs.flagsmith.com/experimentation/connect-a-warehouse , https://flagsmith.com/pricing , https://www.wemakedevs.org/hackathons/flagsmith , https://www.wemakedevs.org/hackathons/flagsmith/rules , https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md , https://aitinkerers.org/docs/public/video_production_guide.md?markdown=1

Competitor repos read: Delta17920/intent, Daimx1214/verdict, 7dracoder/preflight-flagsmith, tharunkumardeveloper/turnout, ShambhaviCode/ForkCast, Glitch-On/did-it-win (READMEs and metadata via `gh`), plus the list in section 6.

Caveats:
- No public list of WeMakeDevs winners with judge feedback was found; the video playbook beyond the two organiser/guide sources is opinion.
- (d) (free-plan counting) stays unresolved: the pricing page gives no definition and the public repo has no enforcement code.
- (c) is verified at engine level only; the Edge API (what `eval` calls) is not public. Our existing `variant or value` fallback covers both outcomes.
- The `__future__` flag-update endpoint is labelled experimental; the CLI and the experiment Complete code both depend on it today, but keep the `set_feature_value` change small so it can be swapped.
- I did not run any Flagsmith API call or change any repo file other than this one.
