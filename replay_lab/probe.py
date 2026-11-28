"""Live-experiment probe (spec 8.6 step 3).

Evaluates `feature` locally for identifiers probe-0..probe-{n-1} (never sent as events, the
client must have enable_events=False) and checks that every flag carries
`experiment.in_experiment == True` and that the non-control share is in [0.38, 0.62]
(50% +- 12 points, the bound for n=200 under a correct 50/50 hash split).
"""
from replay_lab.config import CONTROL

SHARE_LOW, SHARE_HIGH = 0.38, 0.62


def check_experiment_live(fs_client, feature: str, n: int = 200) -> dict:
    """Return {in_experiment_all, variant_share, ok}; see module docstring."""
    in_exp, variant = 0, 0
    for i in range(n):
        flag = fs_client.get_identity_flags(f"probe-{i}").get_flag(feature)
        in_exp += bool(flag.experiment and flag.experiment.in_experiment)
        variant += flag.variant not in (None, CONTROL)
    share = variant / n
    all_in = in_exp == n
    return {"in_experiment_all": all_in, "in_experiment_all_count": in_exp, "variant_share": share,
            "ok": all_in and SHARE_LOW <= share <= SHARE_HIGH}
