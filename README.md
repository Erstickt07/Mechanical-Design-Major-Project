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
- **application layer (M5)** – 2D meshing drawing (#7, delivered), motion
  simulation (#8, delivered), and the remaining interactive drawing,
  export and GUI work (#9, #10, #29, #30).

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

The window shows the drawing of the assignment pair.  *Play* starts the
mesh animation, *Pause* stops it where it is, *Reset* returns the pinion to
its drawing pose, and the *Speed* box scales the animation relative to real
time.  The pinion turns counter-clockwise once every four seconds at 1×; the
wheel turns clockwise at the tooth ratio `z₁ / z₂`.

## Test

```powershell
pytest
ruff check .
```

The suite is organised per module: the model, tables, forces and strength
tests pin down the numbers, and the `test_viz_*` / `test_app_main_window`
tests pin down what the figure, canvas, animation and window actually
show.  Boundary tests (invalid params, overlapping profiles, unknown layer,
non-finite speed) are part of the contract rather than an afterthought.

## Project structure

```
src/
  data/          series/ratios and the gear-problem data model
  geometry/      involute profile, meshing layout, overlap checks
  calc/          forces, fatigue strength, tolerances
  viz/           drawing, canvas, motion
  app/           main window
docs/
  summary/       LaTeX report source (local) and summary.pdf (tracked)
  reference/     textbook extracts 01–07
tests/           pytest suite
```

## Documentation

- Task requirements: `docs/题目要求.md`
- Textbook references and data sources: `docs/reference/`
- Report (PDF): `docs/summary/summary.pdf`; the LaTeX source is kept
  locally by the issue #23 convention.

## Status

M1–M4 are complete and covered by 325 passing tests.  M5.1 (#7, 2D
drawing) and M5.2 (#8, animation) are delivered; M5.3/M5.4 (interactive
drawing, DXF, GUI export, performance) are tracked in issues #9, #10, #29,
#30, #37.
