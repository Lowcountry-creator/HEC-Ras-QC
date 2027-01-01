"""Tests for the 1D checks, the SCDOT checks, and the screening grade."""

from pathlib import Path
import json

import numpy as np

from rasqc import criteria
from rasqc.checkers.oned import (
    NoteCrossSections,
    UnsteadySolutionStatus,
    XsChannelManningN,
    XsIterations,
    XsMaxVelocity,
    XsWaterSurfaceError,
)
from rasqc.checkers.scdot import ScdotManualReviewItems, ScdotScenarioPlans
from rasqc.grading import grade_results
from rasqc.rasmodel import RasModel
from rasqc.result import RasqcResult, ResultStatus

TEST_DATA = Path("./tests/data")
MUNCIE_PRJ = TEST_DATA / "ras/Muncie.prj"  # combined 1D/2D model
BALDEAGLE_PRJ = TEST_DATA / "ras/BaldEagleDamBrk.prj"  # 2D only model


def _result(status: ResultStatus, name: str) -> RasqcResult:
    return RasqcResult(result=status, name=name, filename="x")


def test_scdot_channel_n_bounds_arithmetic():
    """Bounds follow n = (nb + n1 + n2 + n3 + n4) * m."""
    low, high = criteria.scdot_channel_n_bounds()
    assert low == round((0.020 + 0.000 + 0.000 + 0.000 + 0.002) * 1.00, 3) == 0.022
    assert high == round((0.028 + 0.020 + 0.015 + 0.060 + 0.100) * 1.30, 3) == 0.29


def test_note_cross_sections_muncie():
    results = NoteCrossSections().run(RasModel(MUNCIE_PRJ))
    assert len(results) == 1
    summary = json.loads(results[0].message)
    assert results[0].result == ResultStatus.NOTE
    assert summary["cross sections"] == 61
    assert summary["reaches"] == ["White / Muncie"]
    assert summary["structures"] == {"Lateral": 2}


def test_channel_n_muncie_within_bounds():
    results = XsChannelManningN().run(RasModel(MUNCIE_PRJ))
    assert [r.result for r in results] == [ResultStatus.OK]


def test_channel_n_flags_low_value(monkeypatch):
    """Raising the lower bound above the model's channel n flags every section."""
    monkeypatch.setattr(criteria, "scdot_channel_n_bounds", lambda: (0.05, 0.29))
    result = XsChannelManningN().run(RasModel(MUNCIE_PRJ))[0]
    assert result.result == ResultStatus.WARNING
    assert result.gdf is not None and len(result.gdf) == 61


def test_plan_checks_muncie():
    model = RasModel(MUNCIE_PRJ)
    assert UnsteadySolutionStatus().run(model)[0].result == ResultStatus.OK
    assert XsIterations().run(model)[0].result == ResultStatus.OK
    assert XsWaterSurfaceError().run(model)[0].result == ResultStatus.OK


def test_xs_max_velocity_muncie_matches_hdf():
    """Flagged sections are the ones at or above 15 ft/s in the plan HDF."""
    model = RasModel(MUNCIE_PRJ)
    result = XsMaxVelocity().run(model)[0]
    max_vel = list(model.plans)[0].hdf[
        "Results/Unsteady/Output/Output Blocks/Base Output/Summary Output/"
        "Cross Sections/Maximum Channel Velocity"
    ][()][0]
    expected = int((max_vel >= criteria.XS_MAX_VEL_FLAG_FPS).sum())
    assert expected == 2
    assert result.result == ResultStatus.ERROR
    assert len(result.gdf) == expected
    assert np.allclose(sorted(result.gdf["max_vel"]), sorted(max_vel[max_vel >= 15]))


def test_1d_checks_return_nothing_for_2d_only_model():
    model = RasModel(BALDEAGLE_PRJ)
    assert NoteCrossSections().run(model) == []
    assert XsChannelManningN().run(model) == []
    assert XsIterations().run(model) == []
    assert XsWaterSurfaceError().run(model) == []
    assert XsMaxVelocity().run(model) == []
    # run status still applies to a 2D only plan
    assert len(UnsteadySolutionStatus().run(model)) > 0


def test_scdot_scenario_plans_warns_on_example_model():
    result = ScdotScenarioPlans().run(RasModel(MUNCIE_PRJ))
    assert result.result == ResultStatus.WARNING
    for scenario in ("existing", "natural", "proposed"):
        assert scenario in result.message


def test_scdot_manual_review_items_cite_a_source():
    result = ScdotManualReviewItems().run(RasModel(MUNCIE_PRJ))
    items = json.loads(result.message)
    assert result.result == ResultStatus.NOTE
    assert len(items) == sum(not c.automated for c in criteria.SCDOT_CRITERIA)
    assert all("SCDOT" in source for source in items.values())


def test_grade_rubric():
    ok = _result(ResultStatus.OK, "a")
    note = _result(ResultStatus.NOTE, "n")
    assert grade_results([ok, note]).letter == "A"
    assert grade_results([ok, _result(ResultStatus.WARNING, "w")]).letter == "B"
    errors = [_result(ResultStatus.ERROR, f"e{i}") for i in range(5)]
    assert grade_results(errors[:1]).letter == "C"
    assert grade_results(errors[:2]).letter == "C"
    assert grade_results(errors[:3]).letter == "D"
    assert grade_results(errors[:4]).letter == "D"
    assert grade_results(errors[:5]).letter == "F"


def test_grade_counts_a_check_once_and_colors():
    same = [_result(ResultStatus.ERROR, "e")] * 6
    grade = grade_results(same)
    assert grade.letter == "C" and grade.error_checks == ["e"]
    assert grade.results_error == 6
    colors = {
        letter: grade_results(results).color_name
        for letter, results in {
            "A": [],
            "B": [_result(ResultStatus.WARNING, "w")],
            "C": same,
        }.items()
    }
    assert colors == {"A": "green", "B": "yellow", "C": "yellow"}


def test_grade_unstable_run_is_f():
    grade = grade_results([_result(ResultStatus.ERROR, "Unsteady Solution Status")])
    assert grade.letter == "F" and grade.color_name == "red"
