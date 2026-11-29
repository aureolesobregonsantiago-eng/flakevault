"""Parse JUnit XML (pytest, Playwright, Jest-junit, Maven Surefire, Go gotestsum...)."""
from __future__ import annotations

import glob
import xml.etree.ElementTree as ET
from dataclasses import dataclass

PASS, FAIL, SKIP = "pass", "fail", "skip"
_RETRY_TAGS = {"flakyFailure", "flakyError", "rerunFailure", "rerunError"}


@dataclass
class CaseResult:
    test_id: str
    outcome: str          # pass | fail | skip (final outcome in this run)
    retried_pass: bool     # failed at least once in this run, then passed
    duration: float
    bare: bool = False     # empty pytest-rerunfailures rerun record (a failed attempt)


def _case_id(case: ET.Element, suite_name: str) -> str:
    cls = case.get("classname") or case.get("file") or suite_name or ""
    name = case.get("name") or "<unnamed>"
    return f"{cls}::{name}" if cls else name


def _parse_case(case: ET.Element, suite_name: str) -> CaseResult:
    tags = {child.tag for child in case}
    if tags & {"failure", "error"}:
        outcome = FAIL
    elif "skipped" in tags:
        outcome = SKIP
    else:
        outcome = PASS
    retried = outcome == PASS and bool(tags & _RETRY_TAGS)
    try:
        duration = float(case.get("time") or 0)
    except ValueError:
        duration = 0.0
    # pytest never emits the same test twice in one report except for reruns
    # (pytest-rerunfailures writes an empty record per failed attempt: no `time` in
    # 16.6.1, time="0.000" in 16.7). Other runners (go -count=N) legitimately repeat passes.
    bare = len(case) == 0 and (case.get("time") is None or suite_name == "pytest")
    return CaseResult(_case_id(case, suite_name), outcome, retried, duration, bare)


def parse_file(path: str) -> list[CaseResult]:
    root = ET.parse(path).getroot()
    results: list[CaseResult] = []
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    for suite in suites:
        for case in suite.findall("testcase"):
            results.append(_parse_case(case, suite.get("name", "")))
    return merge_attempts(results)


def merge_attempts(results: list[CaseResult]) -> list[CaseResult]:
    """Collapse repeated <testcase> records of ONE report file into one result.

    Reporters that emit one record per attempt, in order, final attempt last:
      * gotestsum --rerun-fails : failed attempts first, then the passing rerun
      * go test -count=N        : N records
      * pytest-rerunfailures >= 16.6.1 : a bare <testcase/> per rerun, then the final record
    A test whose final attempt passed after an earlier failed (or bare rerun) attempt
    is a retried pass = strong flaky signal.
    """
    by_id: dict[str, list[CaseResult]] = {}
    for r in results:
        by_id.setdefault(r.test_id, []).append(r)
    merged = []
    for test_id, attempts in by_id.items():
        if len(attempts) == 1:
            merged.append(attempts[0])
            continue
        final = attempts[-1]
        earlier = attempts[:-1]
        retried = final.outcome == PASS and any(a.outcome == FAIL or a.bare for a in earlier)
        merged.append(CaseResult(test_id, final.outcome,
                                 retried or any(a.retried_pass for a in attempts),
                                 sum(a.duration for a in attempts)))
    return merged


def combine_files(per_file: list[list[CaseResult]]) -> list[CaseResult]:
    """Same test in several files (shards, OS/version matrix): NOT retries.
    Fail if any leg failed; keep retry flags; never infer flakiness from legs differing
    (an OS-specific failure is a real bug, not a flake)."""
    out: dict[str, CaseResult] = {}
    for results in per_file:
        for r in results:
            if r.test_id not in out:
                out[r.test_id] = r
                continue
            prev = out[r.test_id]
            order = {FAIL: 2, PASS: 1, SKIP: 0}
            outcome = max(prev.outcome, r.outcome, key=order.get)
            out[r.test_id] = CaseResult(r.test_id, outcome, (prev.retried_pass or r.retried_pass)
                                        and outcome == PASS, prev.duration + r.duration)
    return list(out.values())


def parse_glob(pattern: str) -> list[CaseResult]:
    paths = sorted(set(glob.glob(pattern, recursive=True)))
    if not paths:
        raise FileNotFoundError(f"No JUnit XML files match: {pattern}")
    return combine_files([parse_file(p) for p in paths])
