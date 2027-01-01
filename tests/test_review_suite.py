"""Tests for the guarded check runner and the composed "review" suite."""

from pathlib import Path

from rasqc import checkers  # noqa: F401  (populates CHECKSUITES)
from rasqc.base_checker import RasqcChecker
from rasqc.checksuite import CheckSuite
from rasqc.rasmodel import RasModel
from rasqc.registry import CHECKSUITES
from rasqc.result import RasqcResult, ResultStatus

TEST_DATA = Path("./tests/data")
MUNCIE_PRJ = TEST_DATA / "ras/Muncie.prj"


class RaisingChecker(RasqcChecker):
    name = "Raising Checker"

    def run(self, ras_model: RasModel) -> RasqcResult:
        raise KeyError("name")


class OkChecker(RasqcChecker):
    name = "Ok Checker"

    def run(self, ras_model: RasModel) -> RasqcResult:
        return RasqcResult(
            name=self.name,
            filename=ras_model.prj_file.path.name,
            result=ResultStatus.OK,
        )


def test_failing_check_does_not_stop_suite():
    """A checker that raises is reported as a WARNING and later checks still run."""
    suite = CheckSuite()
    suite.add_check(RaisingChecker())
    suite.add_check(OkChecker(), dependencies=["RaisingChecker"])
    results = suite.run_checks(MUNCIE_PRJ)
    assert [r.result for r in results] == [ResultStatus.WARNING, ResultStatus.OK]
    assert "RaisingChecker" in results[0].message
    assert "KeyError" in results[0].message


def test_failing_check_does_not_stop_console_run():
    """The console runner uses the same guard."""
    suite = CheckSuite()
    suite.add_check(RaisingChecker())
    suite.add_check(OkChecker(), dependencies=["RaisingChecker"])
    results = suite.run_checks_console(str(MUNCIE_PRJ))
    assert len(results) == 2


def test_review_suite_is_union_of_sources():
    """The review suite holds every check from its source suites, once each."""
    expected = set()
    for source in checkers.REVIEW_SOURCE_SUITES:
        expected |= set(CHECKSUITES[source].checks)
    review = CHECKSUITES["review"]
    assert set(review.checks) == expected
    # every dependency must be resolvable inside the suite
    for deps in review.dependencies.values():
        assert deps <= set(review.checks)
    assert len(review.get_execution_order()) == len(expected)


def test_suite_runs_without_its_dependency_registered():
    """A dependency outside the suite sets order only and is not run."""
    for name in ("oned", "scdot"):
        suite = CHECKSUITES[name]
        assert set(suite.get_execution_order()) == set(suite.checks)
        assert len(suite.run_checks(MUNCIE_PRJ)) > 0


def test_review_suite_runs_on_muncie():
    """The review suite completes on a model that crashes the stock ble suite."""
    results = CHECKSUITES["review"].run_checks(MUNCIE_PRJ)
    assert len(results) > 0
    assert any("could not run" in (r.message or "") for r in results)
