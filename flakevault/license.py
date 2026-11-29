"""Plans & licensing via Polar license keys (Polar = merchant of record).

Plans
  free : no key. Analysis window = last 30 runs. Job summary only.
  pro  : $19/mo. Unlimited history, quarantine, PR comment. Max 10 repos.
  team : $49/mo. Everything in Pro + unlimited repos + Slack alerts.

How limits are enforced
  * Plan  = which Polar benefit the key belongs to (validate response `benefit_id`).
  * Repos = Polar *activations*: the Pro benefit is created with an activation
    limit of 10. Each repo activates once (label = owner/repo) and the activation
    id is persisted inside history.json on the data branch, so CI re-runs reuse it.
    When the 11th repo tries to activate, Polar answers 403 -> that repo runs Free.
    Customers free a slot from Polar's customer portal.
  * Slack = Team only (checked client-side from the plan).
Network: only the key, org id, repo label and activation id are ever sent.
Polar outage: last good plan is honoured for 7 days (offline grace).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

API = "https://api.polar.sh/v1/customer-portal/license-keys"
UA = "flakevault/0.1 (+https://github.com/aureolesobregonsantiago-eng/flakevault)"

# ---- filled in at launch (scripts/launch.sh does it from launch.env) ----
POLAR_ORG_ID = os.environ.get("FLAKEVAULT_POLAR_ORG_ID", "REPLACE_WITH_POLAR_ORG_UUID")
PRO_BENEFIT_ID = os.environ.get("FLAKEVAULT_PRO_BENEFIT_ID", "REPLACE_WITH_PRO_BENEFIT_UUID")
TEAM_BENEFIT_ID = os.environ.get("FLAKEVAULT_TEAM_BENEFIT_ID", "REPLACE_WITH_TEAM_BENEFIT_UUID")

PLANS = {
    "free": {"max_repos": None, "slack": False, "quarantine": False, "pr_comment": False, "window": 30},
    "pro":  {"max_repos": 10,   "slack": False, "quarantine": True,  "pr_comment": True,  "window": None},
    "team": {"max_repos": None, "slack": True,  "quarantine": True,  "pr_comment": True,  "window": None},
}
CACHE_TTL = 24 * 3600
GRACE = 7 * 24 * 3600


@dataclass
class Plan:
    name: str
    reason: str = ""

    def allows(self, feature: str) -> bool:
        return bool(PLANS[self.name][feature])

    @property
    def window(self):
        return PLANS[self.name]["window"]


class LimitReached(Exception):
    pass


class PolarAPI:
    """Thin client. Returns dict on success, None on 'invalid key', raises LimitReached
    on activation limit, raises OSError/other on network problems."""

    def _post(self, path: str, payload: dict, timeout: float = 5.0):
        req = urllib.request.Request(f"{API}/{path}", data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)

    def validate(self, key, org_id, activation_id=None):
        body = {"key": key, "organization_id": org_id}
        if activation_id:
            body["activation_id"] = activation_id
        try:
            data = self._post("validate", body)
            return data if data.get("status") == "granted" else None
        except urllib.error.HTTPError as e:
            if e.code in (404, 422):
                return None
            raise

    def activate(self, key, org_id, label):
        try:
            data = self._post("activate", {"key": key, "organization_id": org_id, "label": label[:200],
                                           "meta": {"tool": "flakevault"}})
            return data["id"]
        except urllib.error.HTTPError as e:
            if e.code == 403:
                raise LimitReached(e.read().decode(errors="replace")[:300])
            if e.code in (404, 422):
                return None
            raise


def _plan_for_benefit(benefit_id: str) -> str:
    if benefit_id == TEAM_BENEFIT_ID:
        return "team"
    return "pro"   # unknown benefit of our org -> most restrictive paid plan


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return {}


def _restore_activation(state, cache, fp, repo):
    """Never lose a repo's activation id (losing it would burn another repo slot)."""
    if cache.get("activation_id") and not state.get("license", {}).get("activation_id"):
        state["license"] = {"fp": fp, "repo": repo, "activation_id": cache["activation_id"]}


def resolve_plan(state: dict, repo: str, cache_path: str | None = None, api=None, now=None) -> Plan:
    """state: mutable dict persisted in history.json (stores the repo's activation id)."""
    key = os.environ.get("FLAKEVAULT_LICENSE_KEY", "").strip()
    if not key:
        return Plan("free", "no license key")
    api = api or PolarAPI()
    now = now or time.time()
    fp = key[-8:]                         # never store the full key
    cache = _read(cache_path) if cache_path else {}
    if cache.get("fp") == fp and cache.get("repo") == repo and now - cache.get("ts", 0) < CACHE_TTL:
        _restore_activation(state, cache, fp, repo)
        return Plan(cache["plan"], "cached")

    def remember(plan: Plan) -> Plan:
        if cache_path:
            os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
            act_id = state.get("license", {}).get("activation_id")
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump({"fp": fp, "repo": repo, "plan": plan.name, "ts": now,
                           "activation_id": act_id}, f)
        return plan

    try:
        lic = state.get("license", {})
        act = lic.get("activation_id") if lic.get("fp") == fp and lic.get("repo") == repo else None
        v = api.validate(key, POLAR_ORG_ID, act)
        if v is None and act:                     # activation was removed in the portal
            act = None
            v = api.validate(key, POLAR_ORG_ID)
        if v is None:
            return remember(Plan("free", "license key invalid, revoked or expired"))
        name = _plan_for_benefit(v.get("benefit_id", ""))
        if v.get("limit_activations") and not act:   # repo-limited plan: claim a slot
            try:
                act = api.activate(key, POLAR_ORG_ID, repo)
            except LimitReached:
                limit = v.get("limit_activations")
                return remember(Plan("free", f"repo limit reached ({limit} repos on {name}); "
                                             "free a slot in the Polar customer portal or upgrade to Team"))
            if not act:
                return remember(Plan("free", "activation failed"))
            state["license"] = {"fp": fp, "repo": repo, "activation_id": act}
        return remember(Plan(name, "validated"))
    except Exception as e:  # network / Polar outage
        if cache.get("fp") == fp and cache.get("repo") == repo and now - cache.get("ts", 0) < GRACE:
            _restore_activation(state, cache, fp, repo)
            return Plan(cache["plan"], f"offline grace ({type(e).__name__})")
        return Plan("free", f"could not reach Polar ({type(e).__name__})")


def is_pro(cache_path=None, repo=None, state=None, api=None, now=None) -> bool:
    """Back-compat helper: True for any paid plan."""
    return resolve_plan(state if state is not None else {}, repo or os.environ.get("GITHUB_REPOSITORY", "local"),
                        cache_path, api, now).name != "free"
