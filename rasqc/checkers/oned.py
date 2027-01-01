"""Checks for the 1D portion of combined 1D/2D unsteady HEC-RAS models.

Every check here returns no result for a model without 1D cross sections, so
the checks can sit in the same suite as the 2D checks.

The flag levels are screening values, not agency criteria. See
``rasqc/criteria.py`` for the source of each one.
"""

from rasqc import criteria, utils
from rasqc.base_checker import RasqcChecker
from rasqc.rasmodel import RasModel
from rasqc.registry import register_check
from rasqc.result import RasqcResult, RasqcResultEncoder, ResultStatus

from geopandas import GeoDataFrame
import numpy as np

from json import dumps
from pathlib import Path
from typing import List, Optional

XS_GEOM_PATH = "Geometry/Cross Sections"
XS_SUMMARY_PATH = (
    "Results/Unsteady/Output/Output Blocks/Base Output/Summary Output/Cross Sections"
)
COMP_GLOBAL_PATH = "Results/Unsteady/Output/Output Blocks/Computation Block/Global"
SOLUTION_OK = "Unsteady Finished Successfully"


def _has_cross_sections(hdf) -> bool:
    """Return True if the HDF file holds at least one 1D cross section."""
    path = f"{XS_GEOM_PATH}/Attributes"
    return bool(hdf) and path in hdf and hdf[path].shape[0] > 0


def _xs_labels(hdf) -> List[str]:
    """Return a 'River / Reach / RS' label for every cross section, in file order."""
    attrs = hdf[f"{XS_GEOM_PATH}/Attributes"][()]
    return [
        " / ".join(row[field].decode().strip() for field in ("River", "Reach", "RS"))
        for row in attrs
    ]


def _xs_lines(hdf) -> Optional[GeoDataFrame]:
    """Return cross section cut lines for mapping, or None if unavailable."""
    try:
        gdf = hdf.cross_sections()
    except Exception:
        return None
    if gdf is None or gdf.empty:
        return None
    # keep the identifying columns only, so the shapefile fields stay short
    return gdf[["River", "Reach", "RS", "geometry"]].copy()


def _flagged_lines(hdf, flag_mask: np.ndarray, column: str, values: np.ndarray):
    """Return cut lines of flagged cross sections with the flagged value attached."""
    lines = _xs_lines(hdf)
    if lines is None or len(lines) != len(flag_mask):
        return None
    lines[column] = values
    return lines.loc[flag_mask].copy()


def _plan_results(checker: RasqcChecker, ras_model: RasModel) -> List[RasqcResult]:
    """Run ``checker._check`` on every plan HDF that holds 1D cross sections."""
    results = []
    for plan_file in ras_model.plans:
        plan_hdf = plan_file.hdf
        if not _has_cross_sections(plan_hdf):
            continue
        result = checker._check(plan_hdf, Path(plan_file.hdf_path).name)
        if result is not None:
            results.append(result)
    return results


@register_check(["oned"], dependencies=["GeomHdfExists"])
class NoteCrossSections(RasqcChecker):
    """Note the 1D content of each geometry for the reviewer."""

    name = "1D Cross Section Summary"

    def _check(self, geom_hdf, geom_hdf_filename: str) -> RasqcResult:
        """Summarize the 1D cross sections in a geometry HDF file.

        Parameters
        ----------
            geom_hdf: The HEC-RAS geometry HDF file to summarize.
            geom_hdf_filename: The file name of the geometry HDF file.

        Returns
        -------
            RasqcResult: A NOTE result with the summary as a JSON message.
        """
        attrs = geom_hdf[f"{XS_GEOM_PATH}/Attributes"][()]
        n_values = geom_hdf[f"{XS_GEOM_PATH}/Manning's n Values"][()][:, 1]
        reaches = sorted(
            {
                f"{row['River'].decode().strip()} / {row['Reach'].decode().strip()}"
                for row in attrs
            }
        )
        # pairs of (contraction, expansion) coefficients and how many XS use each
        pairs, counts = np.unique(
            np.column_stack([attrs["Contr"], attrs["Expan"]]),
            axis=0,
            return_counts=True,
        )
        coefficients = {
            f"{contr:g} / {expan:g}": f"{count} cross sections"
            for (contr, expan), count in zip(pairs, counts)
        }
        structures = {}
        struct_path = "Geometry/Structures/Attributes"
        if struct_path in geom_hdf:
            types, type_counts = np.unique(
                geom_hdf[struct_path][()]["Type"], return_counts=True
            )
            structures = {
                t.decode().strip(): int(c) for t, c in zip(types, type_counts)
            }
        summary = {
            "cross sections": int(attrs.shape[0]),
            "reaches": reaches,
            "manning's n range": f"{n_values.min():g} to {n_values.max():g}",
            "contraction / expansion": coefficients,
            "structures": structures if structures else "None",
        }
        return RasqcResult(
            name=self.name,
            filename=geom_hdf_filename,
            result=ResultStatus.NOTE,
            message=dumps(summary, cls=RasqcResultEncoder),
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Summarize 1D cross sections for every geometry in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One NOTE per geometry that has cross sections.
        """
        return [
            self._check(geom.hdf, Path(geom.hdf_path).name)
            for geom in ras_model.geometries
            if _has_cross_sections(geom.hdf)
        ]


@register_check(["oned"], dependencies=["GeomHdfExists"])
class XsChannelManningN(RasqcChecker):
    """Flag channel Manning's n values outside the SCDOT channel n form range.

    The SCDOT channel n form (Requirements for Hydraulic Design Studies,
    May 26, 2009, Section 1.6.3.2) builds n as (nb + n1 + n2 + n3 + n4) * m.
    A channel n below the lowest or above the highest value that form can
    produce is flagged for the reviewer. Lined channels can be lower, so this
    is a WARNING, not an ERROR. Overbank n values are not tested.
    """

    name = "1D Channel Manning's n"

    def _check(self, geom_hdf, geom_hdf_filename: str) -> RasqcResult:
        """Check channel n values in a geometry HDF file.

        Parameters
        ----------
            geom_hdf: The HEC-RAS geometry HDF file to check.
            geom_hdf_filename: The file name of the geometry HDF file.

        Returns
        -------
            RasqcResult: The result of the check.
        """
        n_low, n_high = criteria.scdot_channel_n_bounds()
        attrs = geom_hdf[f"{XS_GEOM_PATH}/Attributes"][()]
        info = geom_hdf[f"{XS_GEOM_PATH}/Manning's n Info"][()]
        values = geom_hdf[f"{XS_GEOM_PATH}/Manning's n Values"][()]
        labels = _xs_labels(geom_hdf)

        channel_min = np.full(len(attrs), np.nan)
        channel_max = np.full(len(attrs), np.nan)
        for i, (start, count) in enumerate(info[:, :2]):
            stations = values[start : start + count, 0]
            n_vals = values[start : start + count, 1]
            # each n value applies from its station to the next station
            ends = np.concatenate((stations[1:], [np.inf]))
            in_channel = (stations < attrs["Right Bank"][i]) & (
                ends > attrs["Left Bank"][i]
            )
            if in_channel.any():
                channel_min[i] = n_vals[in_channel].min()
                channel_max[i] = n_vals[in_channel].max()

        flag_mask = (channel_min < n_low) | (channel_max > n_high)
        if not flag_mask.any():
            return RasqcResult(
                name=self.name,
                filename=geom_hdf_filename,
                result=ResultStatus.OK,
                message=(
                    f"All channel n values are within {n_low} to {n_high} "
                    "(range of the SCDOT channel n form, UNVERIFIED)."
                ),
            )
        flagged = [
            f"{labels[i]} (n {channel_min[i]:g} to {channel_max[i]:g})"
            for i in np.flatnonzero(flag_mask)
        ]
        return RasqcResult(
            name=self.name,
            filename=geom_hdf_filename,
            result=ResultStatus.WARNING,
            message=(
                f"{len(flagged)} cross sections have a channel n outside "
                f"{n_low} to {n_high} (range of the SCDOT channel n form, "
                f"UNVERIFIED): {'; '.join(flagged[:10])}"
                f"{' ...' if len(flagged) > 10 else ''}"
            ),
            gdf=_flagged_lines(geom_hdf, flag_mask, "chan_n_max", channel_max),
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Check channel n values for every geometry in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One result per geometry that has cross sections.
        """
        return [
            self._check(geom.hdf, Path(geom.hdf_path).name)
            for geom in ras_model.geometries
            if _has_cross_sections(geom.hdf)
        ]


@register_check(["oned", "stability"], dependencies=["PlanHdfExists"])
class UnsteadySolutionStatus(RasqcChecker):
    """Check that the unsteady run finished and did not go unstable.

    Applies to every unsteady plan, with or without 1D cross sections.
    """

    name = "Unsteady Solution Status"

    def _check(self, plan_hdf, plan_hdf_filename: str) -> RasqcResult:
        """Check the run status recorded in a plan HDF file.

        Parameters
        ----------
            plan_hdf: The HEC-RAS plan HDF file to check.
            plan_hdf_filename: The file name of the plan HDF file.

        Returns
        -------
            RasqcResult: The result of the check.
        """
        summary = plan_hdf.get_results_unsteady_summary_attrs()
        solution = summary.get("Solution")
        unstable_at = summary.get("Time Stamp Solution Went Unstable")
        went_unstable = summary.get("Time Solution Went Unstable") is not None
        if solution != SOLUTION_OK or went_unstable:
            return RasqcResult(
                name=self.name,
                filename=plan_hdf_filename,
                result=ResultStatus.ERROR,
                message=(
                    f"Run status is '{solution}'. Time solution went unstable: "
                    f"{unstable_at if went_unstable else 'not reported'}."
                ),
            )
        return RasqcResult(
            name=self.name,
            filename=plan_hdf_filename,
            result=ResultStatus.OK,
            message=f"{solution}.",
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Check the run status of every plan in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One result per plan that has an HDF file.
        """
        return [
            self._check(plan_file.hdf, Path(plan_file.hdf_path).name)
            for plan_file in ras_model.plans
            if plan_file.hdf
        ]


@register_check(["oned", "stability"], dependencies=["PlanHdfExists"])
class XsIterations(RasqcChecker):
    """Flag 1D cross sections that reached the maximum iteration count.

    A cross section that reaches the plan's '1D Maximum Iterations' setting
    was cut off by the solver before it met tolerance.
    """

    name = "1D Cross Section Iterations"

    def _check(self, plan_hdf, plan_hdf_filename: str) -> Optional[RasqcResult]:
        """Check 1D iteration counts in a plan HDF file.

        Parameters
        ----------
            plan_hdf: The HEC-RAS plan HDF file to check.
            plan_hdf_filename: The file name of the plan HDF file.

        Returns
        -------
            RasqcResult: The result of the check, or None if the plan has no
            1D summary output.
        """
        path = f"{XS_SUMMARY_PATH}/Maximum Iteration"
        if path not in plan_hdf:
            return None
        max_iter = plan_hdf[path][()]
        limit = plan_hdf.get_plan_param_attrs().get("1D Maximum Iterations")
        if not limit:
            limit = criteria.FALLBACK_1D_MAX_ITERATIONS
        flag_mask = max_iter >= limit
        if not flag_mask.any():
            return RasqcResult(
                name=self.name,
                filename=plan_hdf_filename,
                result=ResultStatus.OK,
                message=(
                    f"No cross section reached the 1D maximum of {limit} "
                    f"iterations (highest: {int(max_iter.max())})."
                ),
            )
        labels = _xs_labels(plan_hdf)
        flagged = [labels[i] for i in np.flatnonzero(flag_mask)]
        return RasqcResult(
            name=self.name,
            filename=plan_hdf_filename,
            result=ResultStatus.ERROR,
            message=(
                f"{len(flagged)} cross sections reached the 1D maximum of "
                f"{limit} iterations: {'; '.join(flagged[:10])}"
                f"{' ...' if len(flagged) > 10 else ''}"
            ),
            gdf=_flagged_lines(plan_hdf, flag_mask, "max_iter", max_iter),
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Check 1D iteration counts for every plan in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One result per plan that has 1D cross sections.
        """
        return _plan_results(self, ras_model)


@register_check(["oned", "stability"], dependencies=["PlanHdfExists"])
class XsWaterSurfaceError(RasqcChecker):
    """Flag a 1D water surface iteration error above the plan tolerance."""

    name = "1D Water Surface Error"

    def _check(self, plan_hdf, plan_hdf_filename: str) -> Optional[RasqcResult]:
        """Check the 1D water surface iteration error in a plan HDF file.

        Parameters
        ----------
            plan_hdf: The HEC-RAS plan HDF file to check.
            plan_hdf_filename: The file name of the plan HDF file.

        Returns
        -------
            RasqcResult: The result of the check, or None if the plan does
            not record 1D iteration errors.
        """
        err_path = f"{COMP_GLOBAL_PATH}/1D Iteration Error"
        iter_path = f"{COMP_GLOBAL_PATH}/1D Iterations"
        if err_path not in plan_hdf or iter_path not in plan_hdf:
            return None
        # column 0 is the water surface error in model length units
        ws_err = np.abs(plan_hdf[err_path][()][:, 0])
        # column 1 points at the cross section that controlled the time step
        xs_pointer = plan_hdf[iter_path][()][:, 1]
        tolerance = plan_hdf.get_plan_param_attrs().get(
            "1D Water Surface Elevation Tolerance"
        )
        if not tolerance:
            tolerance = criteria.FALLBACK_1D_WSE_TOLERANCE
        tolerance = round(float(tolerance), 6)
        worst = int(np.argmax(ws_err))
        max_err = float(ws_err[worst])
        if max_err <= tolerance:
            return RasqcResult(
                name=self.name,
                filename=plan_hdf_filename,
                result=ResultStatus.OK,
                message=(
                    f"Maximum 1D water surface error of {max_err:.4f} is within "
                    f"the plan tolerance of {tolerance:g}."
                ),
            )
        labels = _xs_labels(plan_hdf)
        pointer = int(xs_pointer[worst])
        where = labels[pointer] if 0 <= pointer < len(labels) else "unknown"
        over = int((ws_err > tolerance).sum())
        return RasqcResult(
            name=self.name,
            filename=plan_hdf_filename,
            result=ResultStatus.ERROR,
            message=(
                f"Maximum 1D water surface error of {max_err:.4f} exceeds the "
                f"plan tolerance of {tolerance:g} in {over} computation "
                f"time steps. Largest error is at cross section index "
                f"{pointer} ({where})."
            ),
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Check the 1D water surface error for every plan in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One result per plan that has 1D cross sections.
        """
        return _plan_results(self, ras_model)


@register_check(["oned", "stability"], dependencies=["PlanHdfExists"])
class XsMaxVelocity(RasqcChecker):
    """Flag 1D cross sections with a high maximum channel velocity.

    Uses the same screening level as the upstream 2D Maximum Velocity check.
    SCDOT gives no numeric velocity limit (HDB 2019-4, Section 1.1.3).
    """

    name = "1D Maximum Channel Velocity"

    def _check(self, plan_hdf, plan_hdf_filename: str) -> Optional[RasqcResult]:
        """Check maximum channel velocity at cross sections in a plan HDF file.

        Parameters
        ----------
            plan_hdf: The HEC-RAS plan HDF file to check.
            plan_hdf_filename: The file name of the plan HDF file.

        Returns
        -------
            RasqcResult: The result of the check, or None if the plan has no
            1D summary output.
        """
        path = f"{XS_SUMMARY_PATH}/Maximum Channel Velocity"
        if path not in plan_hdf:
            return None
        max_vel = plan_hdf[path][()][0]  # row 0 is the maximum velocity
        if utils.get_units_system(plan_hdf) == "SI Units":
            limit = round(criteria.XS_MAX_VEL_FLAG_FPS * criteria.FEET_TO_METERS, 1)
            units = "m/s"
        else:
            limit = criteria.XS_MAX_VEL_FLAG_FPS
            units = "ft/s"
        flag_mask = max_vel >= limit
        if not flag_mask.any():
            return RasqcResult(
                name=self.name,
                filename=plan_hdf_filename,
                result=ResultStatus.OK,
                message=(
                    f"All cross sections have maximum channel velocity less "
                    f"than {limit} {units} (highest: {float(max_vel.max()):.1f})."
                ),
            )
        labels = _xs_labels(plan_hdf)
        flagged = [
            f"{labels[i]} ({float(max_vel[i]):.1f})" for i in np.flatnonzero(flag_mask)
        ]
        return RasqcResult(
            name=self.name,
            filename=plan_hdf_filename,
            result=ResultStatus.ERROR,
            message=(
                f"{len(flagged)} cross sections have maximum channel velocity "
                f"greater than or equal to {limit} {units}: "
                f"{'; '.join(flagged[:10])}{' ...' if len(flagged) > 10 else ''}"
            ),
            gdf=_flagged_lines(plan_hdf, flag_mask, "max_vel", max_vel),
        )

    def run(self, ras_model: RasModel) -> List[RasqcResult]:
        """Check maximum channel velocity for every plan in a model.

        Parameters
        ----------
            ras_model: The HEC-RAS model to check.

        Returns
        -------
            List[RasqcResult]: One result per plan that has 1D cross sections.
        """
        return _plan_results(self, ras_model)
