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

窗口显示设计题齿轮副的啮合图。*Play* 开始动画，*Pause* 停在当前位置，*Reset*
让小齿轮回到绘图位置，*Speed* 选择相对真实时间的播放速度。1× 速度下小齿轮
每 4 s 逆时针转一圈，大齿轮按齿数比 `z₁ / z₂` 顺时针转动。

## 测试

```powershell
pytest
ruff check .
```

## 文档

- 题目要求：`docs/题目要求.md`
- 教材参考：`docs/reference/`
