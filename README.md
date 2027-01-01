# HEC-Ras-QC

Working copy of [fema-ffrd/rasqc](https://github.com/fema-ffrd/rasqc) v0.0.8
(MIT License, see `LICENSE`), with changes for review of HEC-RAS 2D and combined 1D/2D unsteady models
against South Carolina Department of Transportation (SCDOT) criteria.
The Python package name is still `rasqc`.

## What this copy changes

| Change | Where | Why |
| --- | --- | --- |
| New `review` checksuite, now the CLI default | `rasqc/registry.py`, `rasqc/checkers/__init__.py`, `rasqc/cli.py` | Union of the `ble`, `stability`, `mesh`, `oned`, and `scdot` suites. Leaves out the FFRD naming and projection rules. |
| 1D checks for combined 1D/2D models | `rasqc/checkers/oned.py` | Run status, cross section iterations, 1D water surface error, maximum channel velocity, channel Manning's n, and a 1D summary note. Silent on 2D only models. |
| SCDOT checks and criteria catalog | `rasqc/checkers/scdot.py`, `rasqc/criteria.py` | Scenario run name search, plus a list of the SCDOT criteria that need manual review, each with its source. |
| Screening grade (A to F, green, yellow, red) | `rasqc/grading.py`, `rasqc/template.html`, `rasqc/cli.py` | Shown in the console, the JSON output, and the HTML report, with a status badge on every check. |
| A check that raises no longer stops the run | `rasqc/checksuite.py` | Upstream v0.0.8 aborts the whole suite on the first exception. The check is now reported as a WARNING ("Check could not run") and the rest still run. |
| `--files` opens the HTML report on Python 3.13+ | `rasqc/cli.py` | `webbrowser.open` was passed a `Path`, which raises on Python 3.13. |
| CI trimmed to Python 3.12 and 3.13, no Codecov, no PyPI release job | `.github/workflows/` | This copy is not published to PyPI. |

## Scope and limits

- Checks read the HEC-RAS HDF files (`.g##.hdf`, `.p##.hdf`), so the geometry
  must be preprocessed and the plan must be run before checking.
- Covered: 2D flow areas and the 1D cross sections of combined 1D/2D unsteady
  plans.
- Not covered: steady flow plans, 1D bridge and culvert hydraulics, and any
  comparison between plans (backwater, no-rise).
- A clean report is a screening aid. It does not replace engineering review.

## Quick start (Windows PowerShell)

```powershell
git clone https://github.com/Lowcountry-creator/HEC-Ras-QC.git
cd HEC-Ras-QC
py -3.12 -m venv venv-rasqc
.\venv-rasqc\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

Run on a model (use a copy of the model folder, since `--files` writes a
`rasqc` subfolder next to the `.prj`):

```powershell
# console summary, review suite
python -m rasqc.cli "C:\path\to\Model.prj"

# HTML report plus shapefiles of flagged cells, faces, and breaklines
python -m rasqc.cli "C:\path\to\Model.prj" --files

# one suite only
python -m rasqc.cli "C:\path\to\Model.prj" --checksuite stability
```

The shapefiles in `rasqc\shapes` load directly in QGIS or RAS Mapper.

## Checksuites

| Suite | Use |
| --- | --- |
| `review` (default) | Everything in `ble`, `stability`, `mesh`, `oned`, and `scdot`. |
| `oned` | 1D cross section checks for combined 1D/2D unsteady models. |
| `scdot` | SCDOT scenario run search and the SCDOT manual review list. |
| `ble` | Model notes (version, projection, units, boundary conditions, settings) plus result and mesh checks. |
| `stability` | Iterations, maximum velocity, volume accounting error, water surface error, plus run status and the 1D result checks. |
| `mesh` | Breakline, refinement region, and structure line enforcement; erroneous cells and faces; short faces. |
| `ffrd`, `ras_stac_ffrd`, `hms_stac_ffrd` | FEMA FFRD naming and projection conventions. Upstream behavior, unchanged. |

## SCDOT criteria

Sources (all in `rasqc/criteria.py` with section numbers):

- SCDOT, *Requirements for Hydraulic Design Studies* (RHDS), May 26, 2009.
- SCDOT Hydraulic Design Bulletin (HDB) 2019-4, *Updated Hydraulic Bridge
  Design Criteria*, September 25, 2019. Supersedes RHDS Section 1.1.
- SCDOT, *Quality Control Hydro Checklist for Bridge and Bridge-Sized
  Culvert*, Version 10/30/2020.

These documents set hydraulic design criteria. They do not publish numeric
limits for model stability (iterations, water surface error, volume error),
and HDB 2019-4 Section 1.1.3 gives no numeric velocity limit. So the stability
and velocity flags in this tool stay screening values and are labeled that way.

| SCDOT criterion | Source | In this tool |
| --- | --- | --- |
| Existing, natural, and proposed runs | QC Checklist; HDB 2019-4 Section 1.1.2.1 | Automated name search of plan titles and short IDs (`SCDOT Scenario Runs`). A miss is a WARNING to confirm by hand. |
| 1% annual exceedance probability (AEP) backwater of 1.0 ft or less over natural, and no more than existing for a replacement | HDB 2019-4 Section 1.1.1 | Manual review list |
| 1% AEP passes with no roadway overtopping and free surface flow | HDB 2019-4 Section 1.1.1 | Manual review list |
| Design flood: 4% AEP Secondary; 2% AEP Interstate, Primary, Evacuation | HDB 2019-4 Section 1.1.1, Table 1 | Manual review list |
| Freeboard: 2.0 ft riverine, 7.0 ft large rivers, 8.0 ft lakes, 2.0 ft above 10% AEP plus wave height for tidal | HDB 2019-4 Sections 1.1.5.1, 1.1.5.2, 1.1.12.1 | Manual review list |
| Starting water surface sensitivity of plus or minus 3 ft | RHDS Section 1.3.1 Step 2.B; QC Checklist | Manual review list |
| FEMA "No Impact" | HDB 2019-4 Section 1.1.2.2 | Manual review list |
| Channel Manning's n by component form, n = (nb + n1 + n2 + n3 + n4) m | RHDS Section 1.6.3.2 | `1D Channel Manning's n` flags channel n outside 0.022 to 0.290, the lowest and highest values the form can produce. UNVERIFIED: see note below. |

Verification status: the section numbers and values above were read through a
text extraction of the SCDOT PDFs, not a page-by-page read. The headline
criteria agree across all three documents. The Manning's n component table
came from one extraction only and is marked UNVERIFIED in the code and in the
report. Confirm it against RHDS page 39 before relying on that check.

## Screening grade

"Screening grade" is this tool's term for a letter grade computed only from
the automated results. It is not a grade of the engineering and does not
cover the manual review list.

| Grade | Color | Condition |
| --- | --- | --- |
| A | green | No checks with errors and no checks with warnings |
| B | yellow | No checks with errors, at least one check with warnings |
| C | yellow | 1 or 2 checks with errors |
| D | red | 3 or 4 checks with errors |
| F | red | 5 or more checks with errors, or a run that did not finish or went unstable |

A check counts once, however many files or elements it flagged. The rubric is
set by constants at the top of `rasqc/grading.py`.

## Flag thresholds

These are the upstream defaults, set as module constants. They are screening
values chosen by the upstream authors or taken from the plan's own solver
settings, not agency criteria. Edit the constant
to change one.

| Check | Constant | Default | File |
| --- | --- | --- | --- |
| Maximum Velocity | `MAX_VEL_FLAG` | 15 ft/s (converted to m/s for SI models) | `rasqc/checkers/max_velocity.py` |
| Volume Accounting Error | `VOLUME_ERROR_PERCENT_TOLERANCE` | 2 percent | `rasqc/checkers/volume_accounting.py` |
| Water Surface Error | `ERROR_FLAG` | 0.01 (units as stored in the plan HDF; UNVERIFIED, expected ft for US customary models) | `rasqc/checkers/ws_error.py` |
| Iterations | `ITER_FLAG` | more than 1 iteration in a cell | `rasqc/checkers/iterations.py` |
| Iterations | `LAST_FLAG` | last cell iterating in more than 10 time steps | `rasqc/checkers/iterations.py` |
| Short Cell Faces | `MIN_FACE_LENGTH_FEET` | 10 ft | `rasqc/checkers/short_cell_faces.py` |
| Erroneous Faces | `MIN_ANGLE` | 75 degrees | `rasqc/checkers/erroneous_faces.py` |
| Breakline Enforcement | `ENFORCEMENT_TOLERANCE_FEET` | 5 ft | `rasqc/checkers/breaklines.py` |
| Breakline Enforcement | `MIN_FLAG_LENGTH_FEET` | 10 ft | `rasqc/checkers/breaklines.py` |
| 1D Maximum Channel Velocity | `XS_MAX_VEL_FLAG_FPS` | 15 ft/s, same as the 2D check | `rasqc/criteria.py` |
| 1D Cross Section Iterations | plan setting | reaches the plan's "1D Maximum Iterations" | read from the plan HDF |
| 1D Water Surface Error | plan setting | above the plan's "1D Water Surface Elevation Tolerance" | read from the plan HDF |
| Reference line and point stability (`ffrd` only) | `UNSTABLE_THRESHOLD` | 0.002 (hydrostab default) | `rasqc/checkers/stability.py` |

## Adding a check

1. Add a module in `rasqc/checkers/` with a class that subclasses
   `RasqcChecker`, sets `name`, and returns a `RasqcResult` (or a list) from
   `run(ras_model)`.
2. Decorate it with `@register_check(["ble"])` (or `stability`, `mesh`, `oned`,
   or `scdot`). It is then picked up by `review` as well.
3. Import the module in `rasqc/checkers/__init__.py`, above the
   `compose_suite` call.
4. Add a test in `tests/`.

## Pulling upstream updates

```powershell
git remote add upstream https://github.com/fema-ffrd/rasqc.git   # one time
git fetch upstream
git merge upstream/main
```

The upstream history is part of this repository, so this is a normal merge.

---

# Upstream README (rasqc)

Automated QA/QC checks on [HEC-RAS](https://www.hec.usace.army.mil/software/hec-ras/) models.

*Pronunciation: `raz·kju·si`*

## Developer Setup

Create a virtual environment in the project directory:
```shell
$ python -m venv venv-rasqc
```

Activate the virtual environment:
```shell
# For macOS/Linux
$ source ./venv-rasqc/bin/activate
```
```shell
# For Windows
$ ./venv-rashdf/Scripts/activate
```

Install dev dependencies:
```shell
(venv-rasqc) $ pip install ".[dev]"
```

## Code Formatting

```shell
(venv-rasqc) $ ruff format
```

## Unit Testing

```shell
(venv-rasqc) $ pytest
```

## Run

```shell
(venv-rasqc) $ python -m rasqc.cli --help
```

## Build Console App

```shell
(venv-rasqc) $ pyinstaller "./rasqc/cli.py" --name rasqc --onefile --collect-all pyogrio --add-data "./rasqc/template.html:./rasqc"
```

## CLI

The `rasqc` command-line interface allows export directly to a variety of formats.
```shell
$ & "rasqc.exe" ras_model [--checksuite] [--theme] [<options$]
```

CLI help:
```shell
$ & "rasqc.exe" --help
```

Example: run the "ble" checksuite and write output files to the disk ({model root folder}/rasqc):
```shell
$ & "rasqc.exe" "Muncie.prj" --checksuite ble --files
```

Example: run the "ble" checksuite and write results to `stdout`:
```shell
$ & "rasqc.exe" "Muncie.prj" --checksuite ble
```

Example: run the "ble" checksuite, print results as `GeoJSON`, and return a `dict` of results:
```shell
$ & "rasqc.exe" "Muncie.prj" --checksuite ble --json
```
