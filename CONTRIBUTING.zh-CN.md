# 贡献指南

[English](CONTRIBUTING.md) | 简体中文

感谢参与本项目。这是一个使用 Python（PySide6、NumPy、Matplotlib）实现直齿圆柱齿轮参数化设计、二维绘图与运动仿真的课程项目。

## 1. 开发环境

```bash
conda env create -f mdmp.yaml
conda activate mdmp
# 或直接安装依赖
pip install -r requirements.txt
```

## 2. 分支模型

- `main` 是受保护的集成分支，禁止直接推送。
- 从最新的 `main` 拉取短期分支：
  - `feat/<简短名称>`：新功能
  - `fix/<简短名称>`：缺陷修复
  - `docs/<简短名称>`：文档
  - `test/<简短名称>`：测试

## 3. 工作流程

1. 新建或认领 issue，先确认范围。
2. 同步 `main` 并创建分支。
3. 提交聚焦的改动，保持每个 PR 小而清晰。
4. 推送分支并向 `main` 发起 Pull Request。
5. 确保 CI 通过，并处理评审意见。
6. 评审通过后合并；用 `Closes #n` 关联对应 issue。

## 4. 提交信息

使用 Conventional Commits 约定式提交：

- `feat(geometry): add pressure angle solver`
- `fix(forces): correct radial force sign`
- `docs: update README`
- `test: add involute tests`
- `chore: bump dependencies`

## 5. 代码风格

- 使用 ruff 检查：`ruff check .`
- 函数保持精简，尽量添加类型标注。
- 在 `tests/` 下新增或更新单元测试，推送前运行 `pytest`。
- GUI 测试在无头环境运行：`QT_QPA_PLATFORM=offscreen`。

## 6. 可以做

- 改动始终围绕所关联的 issue。
- 复用 `src/core` 中的模块，不重复编写公式。
- 为新的计算添加测试，并记录假设条件。
- 公式与 `docs/reference` 中的整理笔记保持一致。
- 较大或破坏性改动先在 issue 中讨论。

## 7. 不要做

- 不直接推送 `main`，不强制推送共享分支。
- 不提交密钥、个人数据或受版权保护的材料（如教材 PDF）。
- 不硬编码魔法数字，常量放入数据层。
- 不无理由地关闭 lint 或测试来让 CI 通过。
- 不在同一 PR 中顺手重排无关代码。

## 8. 问题反馈

使用 issue 模板。涉及安全的报告请参阅 [SECURITY.md](SECURITY.md)。
