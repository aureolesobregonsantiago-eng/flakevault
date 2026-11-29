"""pytest plugin: tests listed in .flakevault/quarantine.txt still run, but
can't break the build (marked xfail non-strict). Enable with:
    pytest -p flakevault.pytest_quarantine
"""
import os
import pytest

QFILE = os.environ.get("FLAKEVAULT_QUARANTINE", ".flakevault/quarantine.txt")


def _load():
    if not os.path.exists(QFILE):
        return set()
    with open(QFILE, encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def pytest_collection_modifyitems(config, items):
    q = _load()
    if not q:
        return
    for item in items:
        # JUnit ids from pytest look like "tests.test_x::test_name"
        cls = item.nodeid.split("::")[0].replace("/", ".").removesuffix(".py")
        if item.cls is not None:
            cls += "." + item.cls.__name__
        if f"{cls}::{item.name}" in q:
            item.add_marker(pytest.mark.xfail(reason="quarantined by FlakeVault", strict=False))
