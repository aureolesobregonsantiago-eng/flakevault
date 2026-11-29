"""History store: a single JSON file, kept in a git data branch or CI cache.
No test data ever leaves the customer's repo/CI."""
from __future__ import annotations

import json
import os
import time
from .junit import CaseResult

SCHEMA = 1


def load(path: str) -> dict:
    if not os.path.exists(path):
        return {"schema": SCHEMA, "runs": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("schema") != SCHEMA:
        raise ValueError(f"Unsupported history schema: {data.get('schema')}")
    return data


def save(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, path)


def add_run(data: dict, results: list[CaseResult], sha: str, run_id: str,
            branch: str = "", max_runs: int | None = None) -> dict:
    run = {
        "run_id": run_id,
        "sha": sha,
        "branch": branch,
        "ts": int(time.time()),
        # compact encoding: test_id -> [outcome, retried_pass(0/1), duration]
        "r": {c.test_id: [c.outcome, int(c.retried_pass), round(c.duration, 3)] for c in results},
    }
    data["runs"] = [r for r in data["runs"] if r["run_id"] != run_id] + [run]
    if max_runs:
        data["runs"] = data["runs"][-max_runs:]
    return data
