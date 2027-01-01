# HEC-Ras-QC

Working copy of [fema-ffrd/rasqc](https://github.com/fema-ffrd/rasqc) v0.0.8
(MIT License, see `LICENSE`), with changes for general HEC-RAS 2D model review.
The Python package name is still `rasqc`.

## What this copy changes

| Change | Where | Why |
| --- | --- | --- |
| New `review` checksuite, now the CLI default | `rasqc/registry.py`, `rasqc/checkers/__init__.py`, `rasqc/cli.py` | Union of the `ble`, `stability`, and `mesh` suites. Leaves out the FFRD naming and projection rules. |
| A check that raises no longer stops the run | `rasqc/checksuite.py` | Upstream v0.0.8 aborts the whole suite on the first exception. The check is now reported as a WARNING ("Check could not run") and the rest still run. |
| `--files` opens the HTML report on Python 3.13+ | `rasqc/cli.py` | `webbrowser.open` was passed a `Path`, which raises on Python 3.13. |
| CI trimmed to Python 3.12 and 3.13, no Codecov, no PyPI release job | `.github/workflows/` | This copy is not published to PyPI. |

## Scope and limits

- Checks read the HEC-RAS HDF files (`.g##.hdf`, `.p##.hdf`), so the geometry
  must be preprocessed and the plan must be run before checking.
- The result and mesh checks are written for 2D flow areas. Do not treat a
  clean report as a review of 1D cross sections, 1D structures, or steady plans.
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
| `review` (default) | General 2D review: everything in `ble`, `stability`, and `mesh`. |
| `ble` | Model notes (version, projection, units, boundary conditions, settings) plus result and mesh checks. |
| `stability` | Iterations, maximum velocity, volume accounting error, water surface error. |
| `mesh` | Breakline, refinement region, and structure line enforcement; erroneous cells and faces; short faces. |
| `ffrd`, `ras_stac_ffrd`, `hms_stac_ffrd` | FEMA FFRD naming and projection conventions. Upstream behavior, unchanged. |

## Flag thresholds

These are the upstream defaults, set as module constants. They are screening
values chosen by the upstream authors, not agency criteria. Edit the constant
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
| Reference line and point stability (`ffrd` only) | `UNSTABLE_THRESHOLD` | 0.002 (hydrostab default) | `rasqc/checkers/stability.py` |

## Adding a check

1. Add a module in `rasqc/checkers/` with a class that subclasses
   `RasqcChecker`, sets `name`, and returns a `RasqcResult` (or a list) from
   `run(ras_model)`.
2. Decorate it with `@register_check(["ble"])` (or `stability` or `mesh`). It
   is then picked up by `review` as well.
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
