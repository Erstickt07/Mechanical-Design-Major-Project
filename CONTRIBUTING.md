# Contributing

[简体中文](CONTRIBUTING.zh-CN.md) | English

Thank you for contributing. This is a course project for spur gear parametric design, 2D drawing and motion simulation using Python (PySide6, NumPy, Matplotlib).

## 1. Development setup

```bash
conda env create -f mdmp.yaml
conda activate mdmp
# or install dependencies directly
pip install -r requirements.txt
```

## 2. Branch model

- `main` is the protected integration branch. Never push directly to it.
- Create short-lived branches from the latest `main`:
  - `feat/<short-name>` for features
  - `fix/<short-name>` for bug fixes
  - `docs/<short-name>` for documentation
  - `test/<short-name>` for tests

## 3. Workflow

1. Open or claim an issue and agree on the scope.
2. Sync `main` and create a branch.
3. Make focused commits; keep each PR small.
4. Push the branch and open a pull request against `main`.
5. Make sure CI passes and address review comments.
6. The PR is merged after review. Use `Closes #n` to link the issue.

## 4. Commit messages

Use Conventional Commits:

- `feat(geometry): add pressure angle solver`
- `fix(forces): correct radial force sign`
- `docs: update README`
- `test: add involute tests`
- `chore: bump dependencies`

## 5. Code style

- Lint with ruff: `ruff check .`
- Keep functions small and add type hints where practical.
- Add or update unit tests under `tests/`; run `pytest` before pushing.
- GUI tests run headless with `QT_QPA_PLATFORM=offscreen`.

## 6. Do

- Keep changes focused on the linked issue.
- Reuse the modules in `src/core` instead of duplicating formulas.
- Add tests for new calculations and document assumptions.
- Keep formulas consistent with the notes in `docs/reference`.
- Discuss large or breaking changes in an issue first.

## 7. Don't

- Do not push directly to `main` or force-push shared branches.
- Do not commit secrets, personal data, or copyrighted material (e.g. textbook PDFs).
- Do not use hard-coded magic numbers; put constants in the data layer.
- Do not disable lint or tests to make CI pass without a reason.
- Do not reformat unrelated code in the same PR.

## 8. Reporting problems

Use the issue templates. For security-sensitive reports, see [SECURITY.md](SECURITY.md).
