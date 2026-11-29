import os
from flakevault import junit

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def by_id(path):
    return {r.test_id: r for r in junit.parse_file(os.path.join(FIX, path))}


def test_gotestsum_rerun_fail_then_pass():
    r = by_id("gotestsum_rerun.xml")
    assert r["example.com/shop::TestPay"].outcome == "pass" and r["example.com/shop::TestPay"].retried_pass
    assert not r["example.com/shop::TestCart"].retried_pass


def test_pytest_rerunfailures_bare_records():
    r = by_id("extra/pytest_rerun_1661.xml")
    assert r["test_rerun::test_eventually_passes"].retried_pass
    assert r["test_rerun::test_always_fails"].outcome == "fail"
    assert not r["test_rerun::test_always_fails"].retried_pass


def test_go_count_all_pass_not_flaky():
    import tempfile
    xml = ('<testsuite name="p">' + '<testcase classname="p" name="TestX" time="0.1"/>' * 3 + '</testsuite>')
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
        f.write(xml)
    (res,) = junit.parse_file(f.name)
    assert res.outcome == "pass" and not res.retried_pass


def test_matrix_legs_are_not_retries():
    (res,) = junit.parse_glob(os.path.join(FIX, "matrix", "*.xml"))
    assert res.outcome == "fail" and not res.retried_pass


def test_playwright_flaky_and_rerun_elements():
    import tempfile
    xml = ('<testsuites><testsuite name="a.spec.ts">'
           '<testcase name="flaky one" classname="a.spec.ts" time="1"><flakyFailure message="x"/></testcase>'
           '<testcase name="broken one" classname="a.spec.ts" time="1"><failure message="x"/><rerunFailure message="x"/></testcase>'
           '</testsuite></testsuites>')
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
        f.write(xml)
    r = {x.test_id: x for x in junit.parse_file(f.name)}
    assert r["a.spec.ts::flaky one"].retried_pass and r["a.spec.ts::flaky one"].outcome == "pass"
    assert r["a.spec.ts::broken one"].outcome == "fail" and not r["a.spec.ts::broken one"].retried_pass


def test_pytest_rerunfailures_167_zero_time_records(tmp_path):
    # observed with pytest-rerunfailures 16.7: empty rerun records carry time="0.000"
    xml = ('<testsuites><testsuite name="pytest">'
           '<testcase classname="t" name="flaky" time="0.000" />'
           '<testcase classname="t" name="flaky" time="0.000" />'
           '<testcase classname="t" name="ok" time="0.000" />'
           '</testsuite></testsuites>')
    p = tmp_path / "r.xml"
    p.write_text(xml)
    r = {x.test_id: x for x in junit.parse_file(str(p))}
    assert r["t::flaky"].retried_pass and not r["t::ok"].retried_pass
