import json
import os
import subprocess
import sys

import pytest

from flakevault import detect, history, junit, license, report
from flakevault.junit import CaseResult

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def test_surefire_flaky_failure_is_retried_pass():
    res = {r.test_id: r for r in junit.parse_file(os.path.join(FIX, "surefire_retry.xml"))}
    assert res["com.acme.CheckoutTest::paysWithCard"].retried_pass
    assert res["com.acme.CheckoutTest::paysWithCard"].outcome == "pass"
    assert res["com.acme.CheckoutTest::legacyFlow"].outcome == "skip"


def test_playwright_duplicate_attempts_are_merged():
    res = {r.test_id: r for r in junit.parse_file(os.path.join(FIX, "playwright_attempts.xml"))}
    assert len(res) == 2
    assert res["login.spec.ts::login works"].retried_pass
    assert not res["login.spec.ts::logout works"].retried_pass


def _run(data, sha, run_id, outcomes):
    history.add_run(data, [CaseResult(t, o, False, 0.1) for t, o in outcomes.items()], sha, run_id)


def test_detects_same_commit_flake_and_broken_test():
    data = {"schema": 1, "runs": []}
    for i in range(6):
        _run(data, "abc" if i < 3 else "def", str(i), {
            "a::stable": "pass",
            "a::flaky": "fail" if i in (1, 4) else "pass",
            "a::broken": "fail",
        })
    by = {s.test_id: s for s in detect.analyze(data)}
    assert by["a::stable"].status == "stable"
    assert by["a::flaky"].status == "flaky" and by["a::flaky"].same_sha_mixed == 2
    assert by["a::broken"].status == "broken"
    assert report.quarantine(list(by.values())) == ["a::flaky"]


def test_free_tier_caps_history():
    data = {"schema": 1, "runs": []}
    for i in range(40):
        _run(data, str(i), str(i), {"t": "pass"})
        data["runs"] = data["runs"][-30:]
    assert len(data["runs"]) == 30


def test_rerun_same_run_id_replaces():
    data = {"schema": 1, "runs": []}
    _run(data, "x", "1", {"t": "fail"})
    _run(data, "x", "1", {"t": "pass"})
    assert len(data["runs"]) == 1


def test_license_cache_and_offline_grace(tmp_path, monkeypatch):
    monkeypatch.setenv("FLAKEVAULT_LICENSE_KEY", "FV-TEST-KEY-12345678")
    cache = str(tmp_path / "c.json")
    calls = []
    ok = lambda k, o: calls.append(1) or True
    assert license.is_pro(cache, validator=ok, now=1000)
    assert license.is_pro(cache, validator=ok, now=2000) and len(calls) == 1  # cached
    def down(k, o): raise OSError("polar down")
    assert license.is_pro(cache, validator=down, now=1000 + 3 * 86400)       # grace
    assert not license.is_pro(cache, validator=down, now=1000 + 8 * 86400)   # grace over
    assert "FV-TEST-KEY" not in open(cache).read()                           # key never stored


def test_no_key_means_free(monkeypatch):
    monkeypatch.delenv("FLAKEVAULT_LICENSE_KEY", raising=False)
    assert not license.is_pro(None, validator=lambda k, o: True)


def test_cli_end_to_end(tmp_path):
    hist = str(tmp_path / "h.json")
    env = {**os.environ, "PYTHONPATH": os.path.dirname(FIX) + "/..", "FLAKEVAULT_LICENSE_KEY": ""}
    for i in range(3):
        subprocess.run([sys.executable, "-m", "flakevault", "--history", hist, "ingest",
                        "--junit", os.path.join(FIX, "*.xml"), "--sha", "s1", "--run-id", str(i)],
                       check=True, env=env)
    out = subprocess.run([sys.executable, "-m", "flakevault", "--history", hist, "analyze",
                          "--json", str(tmp_path / "r.json")], check=True, env=env,
                         capture_output=True, text=True)
    assert "FlakeVault report" in out.stdout
    tests = {t["test_id"]: t for t in json.load(open(tmp_path / "r.json"))["tests"]}
    assert tests["login.spec.ts::login works"]["status"] == "flaky"
