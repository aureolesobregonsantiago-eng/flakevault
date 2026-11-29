"""Plan limits: repo count (Polar activations), Slack only on Team, caching, grace."""
import json
import os
import subprocess
import sys

import pytest

from flakevault import license as L

PRO, TEAM = L.PRO_BENEFIT_ID, L.TEAM_BENEFIT_ID
FIX = os.path.join(os.path.dirname(__file__), "fixtures")


class FakePolar:
    """Mimics Polar: Pro benefit has an activation limit; Team has none."""
    def __init__(self, benefit=PRO, limit=10, valid=True):
        self.benefit, self.limit, self.valid = benefit, limit, valid
        self.activations = {}          # id -> label
        self.calls = []
        self.down = False

    def validate(self, key, org, activation_id=None):
        self.calls.append(("validate", activation_id))
        if self.down:
            raise OSError("polar down")
        if not self.valid or (activation_id and activation_id not in self.activations):
            return None
        return {"status": "granted", "benefit_id": self.benefit, "limit_activations": self.limit}

    def activate(self, key, org, label):
        self.calls.append(("activate", label))
        if self.limit is None:
            raise L.LimitReached("does not support activations")
        if len(self.activations) >= self.limit:
            raise L.LimitReached("activation limit reached")
        aid = f"act-{len(self.activations) + 1}"
        self.activations[aid] = label
        return aid


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("FLAKEVAULT_LICENSE_KEY", "FV-SECRET-KEY-ABCDEFGH")


def test_no_key_is_free(monkeypatch):
    monkeypatch.delenv("FLAKEVAULT_LICENSE_KEY")
    plan = L.resolve_plan({}, "o/r", api=FakePolar())
    assert plan.name == "free" and not plan.allows("quarantine") and plan.window == 30


def test_invalid_key_is_free():
    assert L.resolve_plan({}, "o/r", api=FakePolar(valid=False)).name == "free"


def test_pro_features_and_no_slack():
    plan = L.resolve_plan({}, "o/r", api=FakePolar())
    assert plan.name == "pro"
    assert plan.allows("quarantine") and plan.allows("pr_comment")
    assert not plan.allows("slack")
    assert plan.window is None


def test_team_has_slack_and_no_activation():
    api = FakePolar(benefit=TEAM, limit=None)
    state = {}
    plan = L.resolve_plan(state, "o/r", api=api)
    assert plan.name == "team" and plan.allows("slack")
    assert not any(c[0] == "activate" for c in api.calls) and "license" not in state


def test_pro_repo_limit_enforced():
    api = FakePolar(limit=10)
    states = [{} for _ in range(11)]
    plans = [L.resolve_plan(states[i], f"org/repo{i}", api=api) for i in range(11)]
    assert [p.name for p in plans[:10]] == ["pro"] * 10
    assert plans[10].name == "free" and "repo limit reached (10 repos" in plans[10].reason
    assert len(api.activations) == 10


def test_same_repo_reuses_activation_across_runs():
    api = FakePolar(limit=1)
    state = {}                                   # = history.json, persisted on data branch
    assert L.resolve_plan(state, "o/r", api=api).name == "pro"
    for _ in range(5):                           # later CI runs, no local cache
        assert L.resolve_plan(state, "o/r", api=api).name == "pro"
    assert len(api.activations) == 1             # never burns a second slot
    assert L.resolve_plan({}, "o/other", api=api).name == "free"


def test_removed_activation_reactivates():
    api = FakePolar(limit=2)
    state = {}
    L.resolve_plan(state, "o/r", api=api)
    api.activations.clear()                      # customer freed the slot in the portal
    assert L.resolve_plan(state, "o/r", api=api).name == "pro"
    assert state["license"]["activation_id"] in api.activations


def test_cache_restores_activation_into_fresh_history(tmp_path):
    api = FakePolar(limit=1)
    cache = str(tmp_path / "c.json")
    L.resolve_plan({}, "o/r", cache, api=api, now=1000)
    fresh = {}                                   # e.g. history re-fetched before first push
    assert L.resolve_plan(fresh, "o/r", cache, api=api, now=1001).name == "pro"
    assert fresh["license"]["activation_id"] == "act-1"


def test_offline_grace_then_expiry(tmp_path):
    api = FakePolar(benefit=TEAM, limit=None)
    cache = str(tmp_path / "c.json")
    assert L.resolve_plan({}, "o/r", cache, api=api, now=1000).name == "team"
    api.down = True
    assert L.resolve_plan({}, "o/r", cache, api=api, now=1000 + 3 * 86400).name == "team"
    plan = L.resolve_plan({}, "o/r", cache, api=api, now=1000 + 8 * 86400)
    assert plan.name == "free" and "could not reach Polar" in plan.reason
    assert "FV-SECRET-KEY" not in open(cache).read()


def test_cache_is_per_repo(tmp_path):
    api = FakePolar(limit=1)
    cache = str(tmp_path / "c.json")
    L.resolve_plan({}, "o/a", cache, api=api, now=1000)
    assert L.resolve_plan({}, "o/b", cache, api=api, now=1001).name == "free"


def _cli(tmp_path, *args, plan_env):
    env = {**os.environ, "PYTHONPATH": os.path.join(os.path.dirname(__file__), ".."), **plan_env}
    return subprocess.run([sys.executable, "-c",
        "import sys, flakevault.cli as C, flakevault.license as L;"
        "from tests.test_plans import FakePolar;"
        f"L.PolarAPI = lambda: FakePolar(benefit=L.{plan_env['_B']}, limit={plan_env['_LIM']});"
        "sys.exit(C.main(sys.argv[1:]))", *args],
        env=env, capture_output=True, text=True, cwd=os.path.join(os.path.dirname(__file__), ".."))


@pytest.mark.parametrize("bene,lim,slack_ok", [("PRO_BENEFIT_ID", 10, False), ("TEAM_BENEFIT_ID", None, True)])
def test_cli_slack_gate(tmp_path, bene, lim, slack_ok):
    hist = str(tmp_path / "h.json")
    pe = {"_B": bene, "_LIM": str(lim), "GITHUB_REPOSITORY": "o/r"}
    r = _cli(tmp_path, "--history", hist, "ingest", "--junit", os.path.join(FIX, "*.xml"), plan_env=pe)
    assert r.returncode == 0, r.stderr
    # webhook to an unroutable local port: Team must TRY to send (URLError), Pro must skip
    r = _cli(tmp_path, "--history", hist, "analyze", "--md", str(tmp_path / "r.md"),
             "--slack-webhook", "http://127.0.0.1:9/hook", plan_env=pe)
    if slack_ok:
        assert r.returncode == 0 and "Slack alert failed" in r.stderr
    else:
        assert r.returncode == 0 and "Slack alerts are a Team feature" in r.stderr
    if lim:
        assert json.load(open(hist))["license"]["activation_id"] == "act-1"
