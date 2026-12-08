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

## Test

```powershell
pytest
ruff check .
```

## Docs

- Task requirements: `docs/题目要求.md`
- Textbook references: `docs/reference/`
