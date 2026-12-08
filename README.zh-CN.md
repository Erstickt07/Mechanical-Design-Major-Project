# 机械设计大作业

**语言：[English](README.md) | 简体中文**

## 项目简介

题 5：直齿圆柱齿轮副的参数化设计、二维绘图与运动仿真。

## 技术栈

PySide6 + Matplotlib + NumPy（SciPy 可选）

## 环境搭建

```powershell
conda create -n mdmp python=3.12 -y
conda activate mdmp
pip install -r requirements.txt
```

## 运行

```powershell
python -m src.main
```

## 测试

```powershell
pytest
ruff check .
```

## 文档

- 题目要求：`docs/题目要求.md`
- 教材参考：`docs/reference/`
