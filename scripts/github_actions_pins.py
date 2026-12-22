#!/usr/bin/env python3
"""Apply or verify GitHub Actions `uses:` pins from .github/dependencies/github-actions-pins.json."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from scripts.github_actions_pins_drift import PinEntry, _is_sha_ref, _run_check, _tag_sha_pair


def _pin_entry_from_value(value: object) -> str | PinEntry | None:
    """Return normalized pin entry from JSON value, or None when unsupported."""
    if isinstance(value, str):
        return value
    pair = _tag_sha_pair(value)
    if pair is None:
        return None
    tag, sha = pair
    if not _is_sha_ref(sha):
        return None
    return {'tag': tag, 'sha': sha}


def _repo_root() -> Path:
    """Return the repository root directory (parent of ``scripts/``)."""
    return Path(__file__).resolve().parent.parent


def _load_pins(path: Path) -> dict[str, str | PinEntry]:
    """Load action pins from JSON (legacy string refs or ``{tag, sha}`` objects)."""
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise SystemExit('pins file must be a JSON object')

    out: dict[str, str | PinEntry] = {}
    for k, v in data.items():
        if isinstance(k, str):
            entry = _pin_entry_from_value(v)
            if entry is not None:
                out[k] = entry

    return out


def _yaml_files(root: Path) -> list[Path]:
    """List workflow YAML files and composite ``action.yml`` files to scan or rewrite."""
    gh = root / '.github'
    paths: list[Path] = []
    paths.extend(sorted((gh / 'workflows').glob('*.yml')))
    for p in sorted((gh / 'actions').rglob('*.yml')):
        paths.append(p)

    return paths


def _uses_pattern(action: str) -> re.Pattern[str]:
    """Build regex that matches a ``uses: <action>@<ref>`` line, with optional comment."""
    return re.compile(
        rf'(^\s*(?:-\s*)?uses:\s*){re.escape(action)}@[^\s#]+(?:[ \t]+#.*)?[ \t]*$',
        re.MULTILINE,
    )


def _render_pin_spec(name: str, pin: str | PinEntry) -> str:
    """Return canonical ``uses:`` target string for an action pin entry."""
    if isinstance(pin, str):
        return f'{name}@{pin}'
    return f'{name}@{pin["sha"]} # {pin["tag"]}'


def _apply_file(path: Path, pins: dict[str, str | PinEntry]) -> bool:
    """Rewrite ``path`` so every pinned action uses the ref from ``pins``. Return True if changed."""
    text = path.read_text(encoding='utf-8')
    orig = text
    for name in sorted(pins, key=len, reverse=True):
        spec = _render_pin_spec(name, pins[name])
        text = _uses_pattern(name).sub(rf'\1{spec}', text)

    if text != orig:
        path.write_text(text, encoding='utf-8')
        return True

    return False


def _run_apply(files: list[Path], pins: dict[str, str | PinEntry]) -> bool:
    """Apply ``pins`` to all ``files``; return True if any file was modified."""
    changed = False
    for f in files:
        if _apply_file(f, pins):
            changed = True

    return changed


def main() -> None:
    """Parse CLI flags and either verify pins (--check) or rewrite workflow YAML files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--check',
        action='store_true',
        help='verify workflows match pins (exit 1 on drift)',
    )
    args = parser.parse_args()
    root = _repo_root()
    pin_path = root / '.github' / 'dependencies' / 'github-actions-pins.json'
    pins = _load_pins(pin_path)
    files = _yaml_files(root)
    if args.check:
        _run_check(files, pins)
        return

    if _run_apply(files, pins):
        print('Updated GitHub Actions pins in .github/workflows and .github/actions')


if __name__ == '__main__':
    main()
