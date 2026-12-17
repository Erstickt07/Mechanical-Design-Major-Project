# Mechanical Design Major Project

**Language: English | [简体中文](README.zh-CN.md)**

## Introduction

Task 5: parametric design, 2D drawing and motion simulation of a spur gear
pair.  The pair is a directly meshing cylindrical spur gear drive
(m = 2 mm, z₁ = 34, z₂ = 109, 20° pressure angle) that has to reach
a' ≈ 145 mm; the project therefore uses an angle-modified (V-profile)
gearing with x₁ = +0.502, x₂ = +0.503.

The deliverable is not only the arithmetic.  Every number the report
quotes is produced by the same code that draws the figure and runs the
animation:

- **calculation kernel (M1–M4)** – geometry, nominal forces, bending and
  contact fatigue verdicts, textbook-example regression and hand-check
  cross validation;
- **drawing and simulation (M5)** – 2D meshing drawing (#7) and motion
  simulation (#8); interactive drawing and DXF are tracked in #29;
- **GUI and export (M6)** – the application window that ties the
  parameter form, the drawing and the result tables together (#9), CSV/PNG
  export from the File menu or the command line, and the PyInstaller
  package (#10).

## Download

Release **v1.0** (formal release) provides the stand-alone Windows build as
[`GearDesign-slim.zip`](https://github.com/Erstickt07/Mechanical-Design-Major-Project/releases/download/v1.0/GearDesign-slim.zip):
unzip it and run `GearDesign\GearDesign.exe`; no Python installation is
required. See the [release page](https://github.com/Erstickt07/Mechanical-Design-Major-Project/releases/tag/v1.0)
for the source and release notes.  The earlier v0.5.0 was the first release.

## Design result

| Quantity | Value |
| --- | --- |
| Module / teeth | m = 2 mm, z₁ = 34, z₂ = 109 |
| Center distance a′ | 144.917 mm |
| Working pressure angle α′ | 21.988° |
| Modification coefficients | x₁ = +0.502, x₂ = +0.503 |
| Bending verdict | 103.64 / 104.71 MPa ≤ 326.55 / 245.80 MPa, pass |
| Contact verdict | 489.03 MPa ≤ 496.01 MPa, pass |

The contact margin is only about 1.4 %, which is discussed in the report
together with the approximation limits of the textbook tables.

## Stack

PySide6 + Matplotlib + NumPy (SciPy optional)

## Setup

```powershell
conda create -n mdmp python=3.12 -y
conda activate mdmp
pip install -r requirements.txt
```

## Run

```powershell
python -m src.main
```

The window is in Chinese.  It shows the parameter form (设计参数) on the
left and two tabs: 齿轮啮合演示 (drawing and simulation) and 计算结果
(results).  It opens with the assignment pair already calculated.

- **设计参数** – one editor per input value, grouped by section.  The
  material and the heat treatment are chosen from lists; the hardness is
  entered freely, and a hardness outside the recommended range of the chosen
  material is reported at the field.  Every edit is checked against the data
  model; a value that breaks a rule marks its editor with the reason, and
  *计算* (calculate) stays disabled until the form is valid.
  *恢复课程设计默认值* (Ctrl+R) returns to the assignment values.
- **计算** (F5 or the button) runs the geometry, the tooth forces, the
  bending and contact fatigue checks and the drawing, in a worker thread so
  that the window keeps responding.  A failure that belongs to one input
  value is shown at that field; any other failure is described on the
  results page.
- **齿轮啮合演示** – *播放* starts the mesh animation, *暂停* stops it where
  it is, *复位* returns the pinion to its drawing pose, and the *速度* box
  scales the animation relative to real time.  The pinion turns
  counter-clockwise once every four seconds at 1×; the wheel turns clockwise
  at the tooth ratio `z₁ / z₂`.
- **计算结果** – tables of each gear, the pair, the forces, the torques, the
  two fatigue checks and the load factors.  A banner states whether both
  checks pass and lists what to change when one fails.
- **View** menu – show or hide the parameter panel (Alt+P) and switch
  between the drawing (Ctrl+1) and the results (Ctrl+2).

## Export

- The **File** menu: *导出计算结果 (CSV)…* (Ctrl+E) writes the parameters, every
  results table and the verdicts to a CSV file in UTF-8 with a byte order mark, so
  Excel shows the Chinese text; *导出啮合图 (PNG)…* (Ctrl+Shift+E) saves the
  drawing as a 200 dpi PNG. Both commands are disabled until there is a result.
- `python -m src.main --export DIR` calculates the assignment design and writes
  `results.csv` and `drawing.png` into `DIR` without opening a window.

## Package

```powershell
pip install -r requirements.txt
python -m PyInstaller --noconfirm packaging/gear-design.spec
```

This creates the folder `dist\GearDesign`. Its `GearDesign.exe` runs without a
Python installation; copy the whole folder to distribute the program. The drawing
uses the fonts of the system. PyInstaller also writes an intermediate
`build\gear-design\GearDesign.exe`; that file is the collector stage, not a
stand-alone program, so do not launch it directly. Use
`dist\GearDesign\GearDesign.exe`, or the `GearDesign-slim.zip` release asset.

## Test

```powershell
pytest
ruff check .
```

On Windows with a non-ASCII repository path, the test configuration
(`tests/conftest.py`) moves pytest's cache to a temporary directory. If pytest
still reports that it cannot write `.pytest_cache`, run
`pytest -q -p no:cacheprovider` (or set `PYTEST_ADDOPTS=-p no:cacheprovider`).
The cache is only used by `--lf` and similar options and does not affect test
results.

The suite is organised per module: the model, tables, forces and strength
tests pin down the numbers, and the `test_viz_*` / `test_app_main_window`
tests pin down what the figure, canvas, animation, parameter form, result
tables and window actually show.  Boundary tests (invalid params, overlapping profiles, unknown layer,
non-finite speed) are part of the contract rather than an afterthought.

## Project structure

```
src/
  data/          series/ratios, data model, validation and lookup tables
  core/          involute profiles, meshing layout, forces, fatigue checks
  viz/           drawing, canvas, motion
  app/           main window: parameter form, result tables, design run, CSV/PNG export
docs/
  summary/       LaTeX report source (local) and summary.pdf (tracked)
  reference/     textbook extracts 01–07
packaging/       PyInstaller spec gear-design.spec
tests/           pytest suite
```

## Documentation

- Task requirements: `docs/题目要求.md`
- Textbook references and data sources: `docs/reference/`
- User manual: [docs/manual/用户手册.md](docs/manual/用户手册.md) — install,
  run, every parameter, the worked assignment, export and re-run.
- Defense notes: [docs/defense/答辩提纲.md](docs/defense/答辩提纲.md) — the
  principle behind each result and the questions to expect.
- Report (PDF): `docs/summary/summary.pdf`, version v1.0 (software release
  v1.0): task, theory, the build record of M1–M7, results,
  verification and the remaining enhancements; the LaTeX source is kept
  locally by the issue #23 convention.

## Status

All seven milestones (M1–M7) are complete.  The current suite has 480 passing tests
and 97.8 % line coverage; CI fails below 90 %.  M7 adds the user manual
(#12), the defense notes and the test/CI hardening (#11); the manual is in
[docs/manual/用户手册.md](docs/manual/用户手册.md).  Issue #23 was closed by
the earlier v0.5 report, and the first software release was v0.5.0; the
current formal release is v1.0.  Interactive drawing
and DXF, the MVC split and performance
are post-milestone enhancements tracked in issues #29, #30, #28 and #37;
#46 is closed by writing the shared Chinese labels of the load condition,
shaft support and gear keys to the CSV and the results panel; #43 is closed by
replacing the window's regex translation with stable `ValidationError` codes
and a bilingual catalog (the GUI still renders Chinese); #63 is closed by a
static test that audits every message code under `src/` against that catalog;
#64 is closed by removing the unused `qt_api` pytest option and keeping the
cache out of non-ASCII Windows paths; #42 is closed by validating every
`StrengthOptions` field in `strength_check()` (the form reuses the same check);
#41 is closed by defining the
`GearMaterial` fatigue-limit fields as a descriptive A.7 snapshot that the
check does not read; #35 was closed by removing PyQt6 from the development
environment.
