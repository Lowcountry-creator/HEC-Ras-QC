"""Review criteria used by the local checks, with the source of each value.

Two kinds of values live here, and they are kept apart on purpose:

* ``SCDOT`` values come from South Carolina Department of Transportation
  (SCDOT) documents. Each one names the document, edition, and section.
* ``SCREENING`` values are not agency criteria. They are flag levels carried
  over from upstream rasqc or taken from the solver settings of the model
  itself. They point a reviewer at places to look. They do not define
  acceptance.

SCDOT sources
-------------
RHDS
    SCDOT, "Requirements for Hydraulic Design Studies", May 26, 2009.
HDB 2019-4
    SCDOT Hydraulic Design Bulletin No. 2019-4, "Updated Hydraulic Bridge
    Design Criteria", September 25, 2019. Supersedes RHDS Section 1.1.
QC Checklist
    SCDOT, "Quality Control Hydro Checklist for Bridge and Bridge-Sized
    Culvert", Version 10/30/2020.

The SCDOT documents set hydraulic design criteria (backwater, freeboard,
design frequency). They do not publish numerical limits for model stability
such as cell iterations, water surface error, or volume accounting error, and
HDB 2019-4 Section 1.1.3 gives no numeric velocity limit.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

SCDOT = "SCDOT"
SCREENING = "SCREENING"

RHDS = "SCDOT Requirements for Hydraulic Design Studies (May 26, 2009)"
HDB_2019_4 = "SCDOT Hydraulic Design Bulletin 2019-4 (September 25, 2019)"
QC_CHECKLIST = (
    "SCDOT Quality Control Hydro Checklist for Bridge and Bridge-Sized Culvert "
    "(Version 10/30/2020)"
)


@dataclass(frozen=True)
class Criterion:
    """One review criterion and where it comes from.

    Attributes
    ----------
        key: Short identifier.
        description: What the criterion requires, in plain words.
        basis: SCDOT or SCREENING.
        source: Document, edition, and section for SCDOT values. For
            SCREENING values, where the number comes from.
        value: Numeric value, if the criterion has one.
        units: Units of ``value``.
        automated: True if a rasqc check tests this. False if it needs a
            manual review.
        verified: False if the value was not confirmed against the source
            document by a direct read and is shown as UNVERIFIED.
    """

    key: str
    description: str
    basis: str
    source: str
    value: Optional[float] = None
    units: Optional[str] = None
    automated: bool = False
    verified: bool = True


# --------------------------------------------------------------------------
# SCDOT design criteria. None of these can be tested from a single HEC-RAS
# plan without knowing which plan is natural, existing, and proposed, and
# where the low chord and roadway profile are. They are listed in the report
# as manual review items.
# --------------------------------------------------------------------------
SCDOT_CRITERIA: List[Criterion] = [
    Criterion(
        key="design_frequency_secondary",
        description="Design flood for Secondary routes: 4% AEP (25-year).",
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.1, Table 1",
        value=25,
        units="year",
    ),
    Criterion(
        key="design_frequency_primary",
        description=(
            "Design flood for Interstate, Primary, and Evacuation routes: "
            "2% AEP (50-year)."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.1, Table 1",
        value=50,
        units="year",
    ),
    Criterion(
        key="backwater_1pct",
        description=(
            "1% AEP (100-year) backwater of 1.0 ft or less compared to "
            "unrestricted or natural conditions. For a replacement bridge, "
            "backwater should not exceed that of the existing bridge."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.1",
        value=1.0,
        units="ft",
    ),
    Criterion(
        key="no_overtopping_1pct",
        description=(
            "The 1% AEP flood passes with no roadway overtopping and with "
            "free surface flow through the bridge."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.1",
    ),
    Criterion(
        key="freeboard_riverine",
        description=(
            "Riverine freeboard: minimum 2.0 ft above design flood high "
            "water. Large rivers (Congaree, Great Pee Dee, Santee, Wateree): "
            "7.0 ft across the main channel."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.5.1",
        value=2.0,
        units="ft",
    ),
    Criterion(
        key="freeboard_lake",
        description=(
            "Lakes and reservoirs: minimum 8.0 ft of freeboard above maximum "
            "operating pool."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.5.2",
        value=8.0,
        units="ft",
    ),
    Criterion(
        key="freeboard_tidal",
        description=(
            "Tidal: 2.0 ft above the 10% AEP (10-year) high water elevation "
            "plus wave height."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.12.1",
        value=2.0,
        units="ft",
    ),
    Criterion(
        key="design_high_water",
        description=(
            "Design high water is the highest upstream water surface before "
            "drawdown through the bridge. For a HEC-RAS 1D model this is "
            "generally the first cross section upstream of the bridge."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.5.3",
    ),
    Criterion(
        key="velocity",
        description=(
            "Velocities through the opening are limited to minimize scour. "
            "SCDOT gives no numeric limit. Engineering judgment applies."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.3",
    ),
    Criterion(
        key="starting_wse_sensitivity",
        description=(
            "Model extends far enough downstream that a change of plus or "
            "minus 3 ft in the starting water surface does not change the "
            "water surface at the proposed bridge."
        ),
        basis=SCDOT,
        source=f"{RHDS}, Section 1.3.1 Step 2.B; {QC_CHECKLIST}",
        value=3.0,
        units="ft",
    ),
    Criterion(
        key="scenario_runs",
        description="Model includes existing, natural, and proposed runs.",
        basis=SCDOT,
        source=f"{QC_CHECKLIST}; model types in {HDB_2019_4}, Section 1.1.2.1",
        automated=True,
    ),
    Criterion(
        key="model_guidance",
        description=(
            "1D models follow the HEC-RAS Hydraulic Reference Manual. 2D "
            "models follow FHWA, 'Two-Dimensional Hydraulic Modeling for "
            "Highways in the River Environment'."
        ),
        basis=SCDOT,
        source=QC_CHECKLIST,
    ),
    Criterion(
        key="no_impact",
        description=(
            "FEMA 'No Impact': no increase in 1% AEP profiles or floodway "
            "width where a floodway is established. Approximate Zone A and "
            "areas outside the Special Flood Hazard Area: 1.0 ft or less of "
            "backwater and no increase over existing conditions."
        ),
        basis=SCDOT,
        source=f"{HDB_2019_4}, Section 1.1.2.2",
        value=1.0,
        units="ft",
    ),
]


# --------------------------------------------------------------------------
# SCDOT channel Manning's n form (RHDS Section 1.6.3.2, "Site Observations
# for Channels"): n = (nb + n1 + n2 + n3 + n4) * m
#
# UNVERIFIED: the component values below were transcribed through a text
# extraction of the RHDS PDF and were not confirmed by a direct read of the
# page. Confirm them against RHDS page 39 before relying on the bounds.
# --------------------------------------------------------------------------
SCDOT_N_COMPONENT_RANGES: Dict[str, tuple] = {
    "nb (base)": (0.020, 0.028),  # earth 0.020 to coarse gravel 0.028
    "n1 (irregularity)": (0.000, 0.020),  # smooth to severe
    "n2 (cross section variation)": (0.000, 0.015),  # gradual to frequent
    "n3 (obstructions)": (0.000, 0.060),  # negligible to severe
    "n4 (vegetation)": (0.002, 0.100),  # low to very high
}
SCDOT_N_MEANDER_RANGE = (1.00, 1.30)  # m, minor to severe meandering


def scdot_channel_n_bounds() -> tuple:
    """Return the lowest and highest channel n the SCDOT form can produce.

    Equation: n = (nb + n1 + n2 + n3 + n4) * m

    Lowest:  (0.020 + 0.000 + 0.000 + 0.000 + 0.002) * 1.00 = 0.022
    Highest: (0.028 + 0.020 + 0.015 + 0.060 + 0.100) * 1.30 = 0.290

    Returns
    -------
        tuple: (minimum n, maximum n), each rounded to 3 decimal places.
    """
    low = sum(lo for lo, _ in SCDOT_N_COMPONENT_RANGES.values())
    high = sum(hi for _, hi in SCDOT_N_COMPONENT_RANGES.values())
    return (
        round(low * SCDOT_N_MEANDER_RANGE[0], 3),
        round(high * SCDOT_N_MEANDER_RANGE[1], 3),
    )


# --------------------------------------------------------------------------
# Screening values for the 1D checks. Not agency criteria.
# --------------------------------------------------------------------------
# Same screening level the upstream 2D Maximum Velocity check uses (ft/s).
XS_MAX_VEL_FLAG_FPS = 15
FEET_TO_METERS = 0.3048
# Used only if the plan HDF does not record the 1D solver settings.
# These are the values stored in the bundled HEC-RAS 6.5 example plans.
FALLBACK_1D_MAX_ITERATIONS = 20
FALLBACK_1D_WSE_TOLERANCE = 0.02

SCREENING_CRITERIA: List[Criterion] = [
    Criterion(
        key="xs_max_velocity",
        description=(
            "1D cross sections with maximum channel velocity at or above the "
            "flag level."
        ),
        basis=SCREENING,
        source="Same flag level as the upstream rasqc 2D Maximum Velocity check",
        value=XS_MAX_VEL_FLAG_FPS,
        units="ft/s",
        automated=True,
    ),
    Criterion(
        key="xs_max_iterations",
        description=(
            "1D cross sections that reached the plan's '1D Maximum "
            "Iterations' setting, meaning the solver stopped iterating "
            "before meeting tolerance."
        ),
        basis=SCREENING,
        source="Plan computation settings stored in the plan HDF",
        automated=True,
    ),
    Criterion(
        key="xs_wse_error",
        description=(
            "Maximum 1D water surface iteration error above the plan's '1D "
            "Water Surface Elevation Tolerance' setting."
        ),
        basis=SCREENING,
        source="Plan computation settings stored in the plan HDF",
        automated=True,
    ),
    Criterion(
        key="xs_channel_n",
        description=(
            "Channel Manning's n outside the range the SCDOT channel n form "
            "can produce."
        ),
        basis=SCREENING,
        source=(
            f"Derived from the component table in {RHDS}, Section 1.6.3.2. "
            "SCDOT does not state these bounds as a criterion."
        ),
        automated=True,
        verified=False,
    ),
]
