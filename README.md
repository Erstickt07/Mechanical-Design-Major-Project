# Mechanical Design Major Project

**Language: English | [简体中文](README.zh-CN.md)**

## Introduction

Task 5: parametric design, 2D drawing and motion simulation of a spur gear pair.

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

## Docs

- Task requirements: `docs/题目要求.md`
- Textbook references: `docs/reference/`
