---
description: Pytest, line coverage, and pylint gates when editing Python (scripts/ and tests/)
paths:
- scripts/**/*.py
- tests/**/*.py
---

<!-- Generated from .cursor/ by scripts/render-agent-instructions.py. Edit the source under .cursor/, then re-run that script. -->

# Python scripts CI gates — pydevops stricter deltas

Org coverage floors: **[`python-quality-gates.mdc`](../../.cursor/rules/python-quality-gates.mdc)**.

This repo is **stricter** on its own scripts package (no deviation needed):

1. **All tests pass** — **`uv run pytest`** (zero failures).
2. **Line coverage ≥ 95%** on configured packages — do not weaken `--cov-fail-under`.
3. **Pylint ≥ 9.5/10 on `scripts/`** — **`uv run pylint scripts`**
   (`[tool.pylint.main]` `fail-under = 9.5`).

See also **[`interrogate-docstrings.mdc`](../../.cursor/rules/interrogate-docstrings.mdc)** and
**[`python-quality-gates.mdc`](../../.cursor/rules/python-quality-gates.mdc)**.
