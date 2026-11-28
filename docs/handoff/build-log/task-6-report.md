# Task 6 report: Flagsmith REST client

Implemented replay_lab/flagsmith_api.py (FlagsmithAPI + FlagsmithAPIError) and tests/test_flagsmith_api.py (17 tests, fake Session, no network).
TDD: RED = collection ImportError before module existed; GREEN = 17 passed. Full suite run before commit (see commit).
Design: single _send loop; retries 429/5xx up to 5 times (sleep 1,2,4,8,16 or Retry-After on 429), injectable `sleep`; 4xx raise immediately; error message holds status + <=300-char body excerpt, never the key. refresh_results uses retry=False, returns 202/429, raises otherwise. get_results returns inner dict or None. get_feature uses ?search= then exact-name match, LookupError if none; accepts paginated or list responses. complete_experiment validates decision and requires option_id for "variant".
Concerns: warehouse list/feature list assume either a bare list or {"results": [...]} (DRF default); network-level exceptions (ConnectionError) are not retried (not requested). Session.request is called with headers/json/params/timeout kwargs, so fake sessions must accept those.
