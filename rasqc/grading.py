"""Screening grade for a set of check results.

"Screening grade" is a term used in this copy of rasqc. It is a letter grade
computed only from the automated check results. It summarizes how many
distinct checks raised errors or warnings. It is not a grade of the
engineering, and it does not cover the criteria listed for manual review.

Rubric (edit the constants below to change it):

=====  ======  =====================================================
Grade  Color   Condition
=====  ======  =====================================================
A      green   No checks with errors and no checks with warnings
B      yellow  No checks with errors, at least one check with warnings
C      yellow  1 or 2 checks with errors
D      red     3 or 4 checks with errors
F      red     5 or more checks with errors, or a run that did not
               finish or went unstable
=====  ======  =====================================================

A "check with errors" is counted once by check name, however many files or
elements it flagged.
"""

from rasqc.result import RasqcResult, ResultStatus

from dataclasses import dataclass, asdict
from typing import List

# highest count of distinct checks with errors allowed for each grade
MAX_ERROR_CHECKS_FOR_C = 2
MAX_ERROR_CHECKS_FOR_D = 4
# an ERROR from any of these checks sets the grade to F
AUTOMATIC_F_CHECKS = ["Unsteady Solution Status"]

GREEN = "rgb(46, 160, 67)"
YELLOW = "rgb(227, 179, 65)"
RED = "rgb(218, 54, 51)"
GRAY = "rgb(130, 130, 130)"

GRADE_COLORS = {"A": GREEN, "B": YELLOW, "C": YELLOW, "D": RED, "F": RED}
GRADE_COLOR_NAMES = {"A": "green", "B": "yellow", "C": "yellow", "D": "red", "F": "red"}
STATUS_COLORS = {
    ResultStatus.OK: GREEN,
    ResultStatus.WARNING: YELLOW,
    ResultStatus.ERROR: RED,
    ResultStatus.NOTE: GRAY,
}


@dataclass
class Grade:
    """Screening grade and the counts behind it.

    Attributes
    ----------
        letter: A, B, C, D, or F.
        color: CSS color for the letter.
        color_name: green, yellow, or red.
        reason: One sentence stating why the letter was assigned.
        error_checks: Names of the distinct checks with at least one ERROR.
        warning_checks: Names of the distinct checks with at least one
            WARNING and no ERROR.
        results_ok: Count of OK results.
        results_warning: Count of WARNING results.
        results_error: Count of ERROR results.
    """

    letter: str
    color: str
    color_name: str
    reason: str
    error_checks: List[str]
    warning_checks: List[str]
    results_ok: int
    results_warning: int
    results_error: int

    def to_dict(self) -> dict:
        """Convert the grade to a dictionary for JSON output."""
        return asdict(self)


def grade_results(results: List[RasqcResult]) -> Grade:
    """Compute the screening grade for a list of check results.

    Parameters
    ----------
        results: The results of a checksuite run.

    Returns
    -------
        Grade: The screening grade and the counts behind it.
    """
    error_checks = []
    warning_checks = []
    for result in results:
        if result.result == ResultStatus.ERROR and result.name not in error_checks:
            error_checks.append(result.name)
    for result in results:
        if (
            result.result == ResultStatus.WARNING
            and result.name not in error_checks
            and result.name not in warning_checks
        ):
            warning_checks.append(result.name)

    n_err = len(error_checks)
    n_warn = len(warning_checks)
    automatic_f = [name for name in error_checks if name in AUTOMATIC_F_CHECKS]
    if automatic_f:
        letter = "F"
        reason = f"Error in {', '.join(automatic_f)}."
    elif n_err > MAX_ERROR_CHECKS_FOR_D:
        letter = "F"
        reason = f"{n_err} checks with errors (more than {MAX_ERROR_CHECKS_FOR_D})."
    elif n_err > MAX_ERROR_CHECKS_FOR_C:
        letter = "D"
        reason = (
            f"{n_err} checks with errors "
            f"({MAX_ERROR_CHECKS_FOR_C + 1} to {MAX_ERROR_CHECKS_FOR_D})."
        )
    elif n_err > 0:
        letter = "C"
        reason = f"{n_err} checks with errors (1 to {MAX_ERROR_CHECKS_FOR_C})."
    elif n_warn > 0:
        letter = "B"
        reason = f"No checks with errors, {n_warn} checks with warnings."
    else:
        letter = "A"
        reason = "No checks with errors or warnings."
    if n_err == 1:
        reason = reason.replace("1 checks", "1 check")
    if n_warn == 1:
        reason = reason.replace("1 checks with warnings", "1 check with warnings")

    return Grade(
        letter=letter,
        color=GRADE_COLORS[letter],
        color_name=GRADE_COLOR_NAMES[letter],
        reason=reason,
        error_checks=error_checks,
        warning_checks=warning_checks,
        results_ok=sum(r.result == ResultStatus.OK for r in results),
        results_warning=sum(r.result == ResultStatus.WARNING for r in results),
        results_error=sum(r.result == ResultStatus.ERROR for r in results),
    )
