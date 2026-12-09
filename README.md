# Mechanical Design Major Project

**Language: English | [简体中文](README.zh-CN.md)**

## Introduction

Task 5: parametric design, 2D drawing and motion simulation of a spur gear
pair.  The pair is a directly meshing cylindrical spur gear drive
(m = 2 mm, z₁ = 34, z₂ = 109, 20° pressure angle) that has to reach
a' ≈ 145 mm; the project therefore uses an angle-modified (V-profile)
gearing with x₁ = +0.48, x₂ = −0.48.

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

## Design result

| Quantity | Value |
| --- | --- |
| Module / teeth | m = 2 mm, z₁ = 34, z₂ = 109 |
| Center distance a′ | 144.917 mm |
| Working pressure angle α′ | 21.988° |
| Modification coefficients | x₁ = +0.48, x₂ = −0.48 |
| Bending verdict | 49.46 MPa ≤ 76.62 MPa, pass |
| Contact verdict | 496.01 MPa ≤ 502.51 MPa, pass |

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
uses the fonts of the system.

## Test

```powershell
pytest
ruff check .
```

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
- Report (PDF): `docs/summary/summary.pdf`, version v0.4 (M6 GUI and
  export edition): task, theory, the build record of M1–M6, results,
  verification and the remaining work; the LaTeX source is kept locally by
  the issue #23 convention.

## Status

M1–M4 are complete; together with the drawing, the animation, the window
and the export they are covered by 418 passing tests.  M6.1 (#9, the
application window) and M6.2 (#10, export and packaging) are delivered
next to the 2D drawing (#7) and the animation (#8).  Interactive drawing
and DXF, the MVC split of the window, performance and the user manual are
tracked in issues #29, #30, #37, #28, #11 and #12; the known defects found
while building M6 are #41, #42 and #43.
