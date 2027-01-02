"""Only the vendored scripts that something runs or refreshes stay (PDO-AUDIT22-001-T8)."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_only_vendored_scripts_are_the_ones_in_use() -> None:
    """The workflows run the pinned checker, so its copies were never run.

    validate-yaml.py is in use: the ops docs job runs it from ``scripts/``.
    """
    assert (ROOT / 'scripts' / 'vendored_modules.txt').read_text(encoding='utf-8').split() == [
        'scripts/lint-doc-links.py',
        'scripts/validate-yaml.py',
    ]
    dead = ['check_suppressions.py']
    dead += [path.name for path in (ROOT / 'scripts').glob('suppression_*.py')]
    assert [name for name in dead if (ROOT / 'scripts' / name).exists()] == []


def test_the_tool_settings_name_no_removed_file() -> None:
    """Coverage and mutmut leave out only files that exist."""
    tool = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['tool']
    named = [*tool['coverage']['run']['omit'], *tool['mutmut']['do_not_mutate']]
    assert [
        name for name in named if name.startswith('scripts/') and not (ROOT / name).exists()
    ] == []
