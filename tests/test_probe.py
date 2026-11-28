"""Probe tests with a fake SDK client (no network)."""
from types import SimpleNamespace as NS

from replay_lab.probe import check_experiment_live


class FakeFS:
    def __init__(self, in_experiment=True, variant_every=2):
        self.in_experiment, self.every, self.seen = in_experiment, variant_every, []

    def get_identity_flags(self, ident):
        self.seen.append(ident)
        i = int(ident.split("-")[1])
        flag = NS(experiment=NS(in_experiment=self.in_experiment),
                  variant="smart" if i % self.every == 0 else "control")
        return NS(get_flag=lambda feature: flag)


def test_probe_ok_balanced():
    fs = FakeFS()
    out = check_experiment_live(fs, "rec_strategy")
    assert out["ok"] and out["in_experiment_all"] and 0.38 <= out["variant_share"] <= 0.62
    assert fs.seen[0] == "probe-0" and fs.seen[-1] == "probe-199" and len(fs.seen) == 200


def test_probe_detects_not_live():
    assert check_experiment_live(FakeFS(in_experiment=False), "rec_strategy")["ok"] is False


def test_probe_detects_no_experiment_metadata():
    fs = FakeFS()
    fs.get_identity_flags = lambda i: NS(get_flag=lambda f: NS(experiment=None, variant="smart"))
    assert check_experiment_live(fs, "rec_strategy")["in_experiment_all"] is False


def test_probe_unbalanced_fails():
    assert check_experiment_live(FakeFS(variant_every=10), "rec_strategy")["ok"] is False
