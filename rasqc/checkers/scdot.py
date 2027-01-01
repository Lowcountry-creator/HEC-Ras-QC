"""Checks tied to South Carolina Department of Transportation (SCDOT) criteria.

SCDOT criteria are hydraulic design criteria (backwater, freeboard, design
frequency). Most cannot be tested from a HEC-RAS model without knowing which
plan is natural, existing, and proposed, and where the low chord and roadway
are. Those are listed in the report for manual review. Sources and editions
are in ``rasqc/criteria.py``.
"""

from rasqc import criteria
from rasqc.base_checker import RasqcChecker
from rasqc.rasmodel import RasModel
from rasqc.registry import register_check
from rasqc.result import RasqcResult, RasqcResultEncoder, ResultStatus

from json import dumps
from typing import Dict, List

# Words searched for in plan titles and short IDs, lower case. The natural
# and proposed lists include the HDB 2019-4 Section 1.1.2.1 model type names
# "Unrestricted" and "Revised".
SCENARIO_KEYWORDS: Dict[str, List[str]] = {
    "existing": ["exist", "ex cond", "corrected effective"],
    "natural": ["natural", "unrestricted", "no bridge", "no structure"],
    "proposed": ["propos", "revised", "prop cond"],
}


@register_check(["scdot"])
class ScdotScenarioPlans(RasqcChecker):
    """Look for existing, natural, and proposed runs among the plans.

    The SCDOT Quality Control Hydro Checklist for Bridge and Bridge-Sized
    Culvert (Version 10/30/2020) asks that the model include existing,
    natural, and proposed runs. This check searches plan titles and short IDs
    for those words. It is a name search only, so a miss is a WARNING for the
    reviewer to confirm, not an ERROR.
    """

    name = "SCDOT Scenario Runs"

    def run(self, ras_model: RasModel) -> RasqcResult:
        """Search plan titles and short IDs for the three SCDOT scenarios.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            RasqcResult: The result of the check.
        """
        filename = ras_model.prj_file.path.name
        found = {scenario: [] for scenario in SCENARIO_KEYWORDS}
        for plan in ras_model.plans:
            text = f"{plan.title or ''} {plan.short_id or ''}".lower()
            for scenario, keywords in SCENARIO_KEYWORDS.items():
                if any(keyword in text for keyword in keywords):
                    found[scenario].append(plan.path.name)
        missing = [scenario for scenario, plans in found.items() if not plans]
        if not missing:
            matched = "; ".join(
                f"{scenario}: {', '.join(plans)}" for scenario, plans in found.items()
            )
            return RasqcResult(
                name=self.name,
                filename=filename,
                result=ResultStatus.OK,
                message=f"Plans found by name for each scenario. {matched}",
            )
        return RasqcResult(
            name=self.name,
            filename=filename,
            result=ResultStatus.WARNING,
            message=(
                f"No plan title or short ID suggests a run for: "
                f"{', '.join(missing)}. This is a name search across "
                f"{len(ras_model.plans)} plans. Confirm the existing, natural, "
                f"and proposed runs manually ({criteria.QC_CHECKLIST})."
            ),
        )


@register_check(["scdot"])
class ScdotManualReviewItems(RasqcChecker):
    """List the SCDOT criteria that need a manual review.

    Writes a NOTE with each SCDOT criterion the automated checks do not test,
    and the document and section it comes from.
    """

    name = "SCDOT Criteria For Manual Review"

    def run(self, ras_model: RasModel) -> RasqcResult:
        """Build the manual review list.

        Parameters
        ----------
            ras_model: The HEC-RAS model being checked.

        Returns
        -------
            RasqcResult: A NOTE result with the list as a JSON message.
        """
        items = {
            criterion.description: criterion.source
            for criterion in criteria.SCDOT_CRITERIA
            if not criterion.automated
        }
        return RasqcResult(
            name=self.name,
            filename=ras_model.prj_file.path.name,
            result=ResultStatus.NOTE,
            message=dumps(items, cls=RasqcResultEncoder),
        )
