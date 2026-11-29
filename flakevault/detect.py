"""Flakiness detection.

Signals per test, over the history window:
  * same_sha_mixed : the test both passed and failed on the SAME commit  (strong)
  * retried_passes : the test failed then passed within a single run      (strong)
  * flip_rate      : pass<->fail transitions / (executions - 1)           (weak)
A test that fails consistently with no flips is reported as BROKEN, not flaky.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field


@dataclass
class TestStats:
    test_id: str
    runs: int = 0
    passes: int = 0
    fails: int = 0
    retried_passes: int = 0
    flips: int = 0
    same_sha_mixed: int = 0
    last_outcome: str = ""
    score: float = 0.0
    status: str = "stable"   # stable | flaky | broken
    shas_mixed: list = field(default_factory=list)

    @property
    def flip_rate(self) -> float:
        return self.flips / (self.runs - 1) if self.runs > 1 else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["flip_rate"] = round(self.flip_rate, 3)
        return d


def analyze(history: dict, min_runs: int = 3, flip_threshold: float = 0.2,
            broken_threshold: float = 0.9) -> list[TestStats]:
    stats: dict[str, TestStats] = {}
    per_sha: dict[tuple[str, str], set] = {}
    for run in history["runs"]:
        for test_id, (outcome, retried, _dur) in run["r"].items():
            if outcome == "skip":
                continue
            s = stats.setdefault(test_id, TestStats(test_id))
            if s.last_outcome and s.last_outcome != outcome:
                s.flips += 1
            s.runs += 1
            s.passes += outcome == "pass"
            s.fails += outcome == "fail"
            s.retried_passes += int(retried)
            s.last_outcome = outcome
            per_sha.setdefault((test_id, run["sha"]), set()).add(outcome)

    for (test_id, sha), outcomes in per_sha.items():
        if {"pass", "fail"} <= outcomes:
            stats[test_id].same_sha_mixed += 1
            stats[test_id].shas_mixed.append(sha[:12])

    for s in stats.values():
        strong = s.same_sha_mixed + s.retried_passes
        s.score = round(min(1.0, 0.35 * strong + s.flip_rate), 3)
        if strong > 0 or (s.runs >= min_runs and s.flip_rate >= flip_threshold):
            s.status = "flaky"
        elif s.runs >= min_runs and s.fails / s.runs >= broken_threshold:
            s.status = "broken"
    return sorted(stats.values(), key=lambda s: (-s.score, s.test_id))
