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
    return CaseResult(_case_id(case, suite_name), outcome, retried, duration)


def parse_file(path: str) -> list[CaseResult]:
    root = ET.parse(path).getroot()
    results: list[CaseResult] = []
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    for suite in suites:
        for case in suite.findall("testcase"):
            results.append(_parse_case(case, suite.get("name", "")))
    return merge_attempts(results)


def merge_attempts(results: list[CaseResult]) -> list[CaseResult]:
    """Some reporters emit one <testcase> per attempt. Collapse them: if any
    attempt failed and the last one passed, it's a retried pass (flaky signal)."""
    by_id: dict[str, list[CaseResult]] = {}
    for r in results:
        by_id.setdefault(r.test_id, []).append(r)
    merged = []
    for test_id, attempts in by_id.items():
        if len(attempts) == 1:
            merged.append(attempts[0])
            continue
        outcomes = [a.outcome for a in attempts]
        final = attempts[-1].outcome
        retried = final == PASS and FAIL in outcomes
        merged.append(CaseResult(test_id, final, retried or any(a.retried_pass for a in attempts),
                                 sum(a.duration for a in attempts)))
    return merged


def parse_glob(pattern: str) -> list[CaseResult]:
    paths = sorted(set(glob.glob(pattern, recursive=True)))
    if not paths:
        raise FileNotFoundError(f"No JUnit XML files match: {pattern}")
    out: list[CaseResult] = []
    for p in paths:
        out.extend(parse_file(p))
    return merge_attempts(out)
