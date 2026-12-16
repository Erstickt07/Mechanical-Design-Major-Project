# 机械设计大作业

**语言：[English](README.md) | 简体中文**

## 项目简介

题 5：直齿圆柱齿轮副的参数化设计、二维绘图与运动仿真。齿轮副为直齿圆柱
齿轮直接啮合传动（m = 2 mm，z₁ = 34，z₂ = 109，压力角 20°），要求中心距
a′ ≈ 145 mm，因此采用角度变位（x₁ = +0.502，x₂ = +0.503）。

本作业不只交算稿：报告里引用的每个数字，都由画图、跑动画的同一套代码
输出：

- **计算内核（M1–M4）**——几何、名义力、弯曲与接触疲劳校核，以及教材例题
  回归与手算对照；
- **绘图与仿真（M5）**——二维啮合图（#7）、运动仿真（#8）；交互绘图与 DXF 见 #29；
- **GUI 与导出（M6）**——把参数表单、啮合图和结果表格连在一起的主窗口（#9），
  文件菜单与命令行的 CSV/PNG 导出，以及 PyInstaller 打包（#10）。

## 下载

首个发布版 **v0.5.0** 提供 Windows 独立运行包
[`GearDesign-slim.zip`](https://github.com/Erstickt07/Mechanical-Design-Major-Project/releases/download/v0.5.0/GearDesign-slim.zip)：
解压后运行 `GearDesign\GearDesign.exe`，无需安装 Python。源码与发布说明见
[发布页](https://github.com/Erstickt07/Mechanical-Design-Major-Project/releases/tag/v0.5.0)。

## 设计结果

| 量 | 数值 |
| --- | --- |
| 模数与齿数 | m = 2 mm，z₁ = 34，z₂ = 109 |
| 中心距 a′ | 144.917 mm |
| 工作压力角 α′ | 21.988° |
| 变位系数 | x₁ = +0.502，x₂ = +0.503 |
| 弯曲校核 | 103.64 / 104.71 MPa ≤ 326.55 / 245.80 MPa，通过 |
| 接触校核 | 489.03 MPa ≤ 496.01 MPa，通过 |

接触强度裕度只有约 1.4%，报告里与教材图表的近似误差限度一起讨论，不把
“通过”当作稳健。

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

窗口为中文界面：左侧是参数表单（设计参数），右侧有“齿轮啮合演示”和“计算结果”
两个标签页，打开时已完成课程设计题给定的齿轮副的计算。

- **设计参数**——每个输入量一个编辑框，按类别分组。材料、热处理方式从下拉列表中选择，
  硬度自行填写；硬度超出所选材料的推荐范围时，会在该编辑框旁提示。每次修改都会按数据
  模型检查，不合规的值在编辑框旁给出原因，表单有效之前 *计算* 按钮不可用；
  *恢复课程设计默认值*（Ctrl+R）回到设计题数值。
- **计算**（F5 或按钮）依次计算几何、齿面受力、弯曲与接触疲劳校核以及啮合图，计算在
  工作线程中进行，窗口不会卡住。属于某个输入量的错误显示在对应编辑框旁，其他错误在
  结果页说明。
- **齿轮啮合演示**——*播放* 开始动画，*暂停* 停在当前位置，*复位* 让小齿轮回到绘图
  位置，*速度* 选择相对真实时间的播放速度。1× 速度下小齿轮每 4 s 逆时针转一圈，大齿轮
  按齿数比 `z₁ / z₂` 顺时针转动。
- **计算结果**——两个齿轮、齿轮副、受力、转矩、两项疲劳校核和载荷系数的表格。
  表格上方的横幅说明两项校核是否通过，不通过时列出需要调整的方向。
- **View** 菜单——显示或隐藏参数面板（Alt+P），在啮合图（Ctrl+1）和
  结果（Ctrl+2）之间切换。
- **文件** 菜单——*导出计算结果 (CSV)…*（Ctrl+E）把设计参数、各结果表格和校核结论写成
  CSV 文件，编码为带 BOM 的 UTF-8，Excel 可直接读出中文；*导出啮合图 (PNG)…*
  （Ctrl+Shift+E）把啮合图保存为 200 dpi 的 PNG。没有计算结果时这两个命令不可用。
- 命令行导出不开窗口：`python -m src.main --export 输出目录` 计算课程设计题的齿轮副，
  在该目录生成 `results.csv` 和 `drawing.png`。

## 打包

```powershell
pip install -r requirements.txt
python -m PyInstaller --noconfirm packaging/gear-design.spec
```

生成 `dist\GearDesign\` 文件夹，双击其中的 `GearDesign.exe` 即可运行，不需要安装
Python。程序运行需要的文件都在这个文件夹里，分发时整夹复制。啮合图中的中文使用系统
字体。PyInstaller 同时会生成 `build\gear-design\GearDesign.exe`，那是收集阶段的
中间文件，不是可独立运行的程序，不要直接双击；请运行
`dist\GearDesign\GearDesign.exe`，或使用 release 的 `GearDesign-slim.zip`。

## 测试

```powershell
pytest
ruff check .
```

在 Windows 中文路径下，`tests/conftest.py` 会把 pytest 缓存移到临时目录；
如仍提示无法写入 `.pytest_cache`，可运行
`pytest -q -p no:cacheprovider`（或设置
`PYTEST_ADDOPTS=-p no:cacheprovider`）。该缓存只供 `--lf` 等选项使用，
不影响测试结果。

测试按模块分层：模型、表格、受力与强度测试锁定数值，`test_viz_*` 与
`test_app_*` 锁定图、画布、动画、参数表单、结果表格和窗口实际画出来的东西；边界
测试（非法参数、齿廓重叠、未知图层、非有限速度）是接口约定的一部分。

## 项目结构

```
src/
  data/          数列/比值、数据模型、校验与数据表
  core/          渐开线齿廓、啮合布局、受力、疲劳校核
  viz/           绘图、画布、运动
  app/           主窗口：参数表单、结果表格、设计计算流程、CSV/PNG 导出
docs/
  summary/       LaTeX 报告源（本地保留）与 summary.pdf（入库）
  reference/     教材摘录 01–07
packaging/       PyInstaller 打包脚本 gear-design.spec
tests/           pytest 测试
```

## 文档

- 题目要求：`docs/题目要求.md`
- 教材参考与数据来源：`docs/reference/`
- 用户手册：[docs/manual/用户手册.md](docs/manual/用户手册.md)——安装、运行、
  每个参数的含义、课程设计题算例、导出与改参重算。
- 答辩提纲：[docs/defense/答辩提纲.md](docs/defense/答辩提纲.md)——每个结果背后的
  原理，以及可能被问到的问题。
- 报告 PDF：`docs/summary/summary.pdf`，当前为 v0.5（文档修订号；软件发布版
  v0.5.0），依次给出任务、理论依据、M1–M7 的构建过程、结果、验证与后续
  增强；LaTeX 源按 issue #23 的约定只在本地保留。

## 当前进度

M1–M7 七个里程碑已全部完成，当前共 480 项测试通过；v0.5 报告记录 423 项，行覆盖率 98.6%，CI 门槛为
90%。M7 补齐用户手册（#12）、答辩提纲和测试/CI 加固（#11）；手册见
[docs/manual/用户手册.md](docs/manual/用户手册.md)。最终报告 v0.5 随 PR 关闭
issue #23；首个软件发布版为 v0.5.0。交互绘图与 DXF、窗口的 MVC 分层、
性能优化是里程碑后的增强项，
分别由 #29、#30、#28、#37 跟踪；#46 已通过让 CSV 与结果面板共用载荷状态、
轴支承布置和齿轮的中文标签关闭；#43 已通过用稳定的
`ValidationError` 错误码与中英消息目录取代窗口的正则翻译（界面仍显示中文）关闭；#63 已通过用
AST 静态检查 `src/` 中的消息码与目录一致性关闭；#64 已通过移除无效的
`qt_api` 配置并把非 ASCII 路径下的 pytest 缓存移到临时目录关闭；#42 已通过在
`strength_check()` 中统一校验 `StrengthOptions`（表单复用同一校验）关闭；#41 已通过
把 `GearMaterial` 的疲劳极限字段定义为 A.7 描述性快照（不参与校核）关闭；
#35 已通过从开发环境移除 PyQt6 关闭。
