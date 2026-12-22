"""Run radon over every authored module and report CC and MI failures (PY-CPLX-001/002)."""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from scripts.org_thresholds import load_python_floors, self_ci_max_cyclomatic

# Vendored copies are owned and tested upstream; the coverage and mutation settings omit them too.
VENDORED = (
    'scripts/check_suppressions.py',
    'scripts/lint-doc-links.py',
    'scripts/suppression_*.py',
    'scripts/validate-yaml.py',
)
ROOTS = ('scripts', 'src')
STRICT_ROOT = 'scripts/quality_gates'


def _radon(kind: str, roots: Sequence[str]) -> dict[str, Any]:
    """Return ``radon <kind> -j`` output for the roots, minus the vendored modules."""
    cmd = ['radon', kind, '-j', '--exclude', ','.join(VENDORED), *roots]
    data = json.loads(subprocess.check_output(cmd, text=True))
    return data if isinstance(data, dict) else {}


def cc_failures(data: dict[str, Any], cap: float, strict_cap: float) -> list[str]:
    """List blocks above their cap; ``STRICT_ROOT`` uses the stricter cap."""
    found: list[str] = []
    for path, blocks in sorted(data.items()):
        limit = strict_cap if path.startswith(STRICT_ROOT) else cap
        for block in blocks if isinstance(blocks, list) else []:
            if isinstance(block, dict) and block.get('complexity', 0) > limit:
                found.append(f'{path}:{block["name"]} CC {block["complexity"]} > {limit:g}')
    return found


def mi_failures(data: dict[str, Any], floor: float) -> list[str]:
    """List modules whose maintainability index is not above the floor."""
    return [
        f'{path} MI {row["mi"]:.2f} <= {floor:g}'
        for path, row in sorted(data.items())
        if isinstance(row, dict) and row['mi'] <= floor
    ]


def _checks(kind: str, floors: dict[str, float]) -> tuple[list[str], str]:
    """Run the ``cc`` and/or ``mi`` check; return its failures and a summary line."""
    cap, strict = floors['max_cyclomatic_complexity'], self_ci_max_cyclomatic(floors)
    mi_floor = floors['min_maintainability_index']
    bad: list[str] = []
    lines: list[str] = []
    if kind in ('cc', 'all'):
        data = _radon('cc', ROOTS)
        worst = max((b['complexity'] for v in data.values() for b in v), default=None)
        bad += cc_failures(data, cap, strict)
        lines.append(
            f'Overall max CC (across {len(data)} files) {worst}'
            f' (limit <= {cap:g}; <= {strict:g} in {STRICT_ROOT})'
        )
    if kind in ('mi', 'all'):
        data = _radon('mi', ROOTS)
        lowest = min((r['mi'] for r in data.values()), default=None)
        bad += mi_failures(data, mi_floor)
        lines.append(f'Minimum MI {lowest} across {len(data)} files (must be > {mi_floor:g})')
    return bad, '\n'.join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Check every authored module; fail closed when radon measures nothing."""
    args = list(sys.argv[1:] if argv is None else argv)
    kind = args[0] if args else 'all'
    if kind not in ('cc', 'mi', 'all'):
        print('usage: radon_authored.py [cc|mi|all]', file=sys.stderr)
        return 2
    bad, summary = _checks(kind, load_python_floors(Path('.')))
    if 'None' in summary:
        print('FAIL: radon measured no modules', file=sys.stderr)
        return 1
    print(summary)
    for line in bad:
        print(f'FAIL: {line}', file=sys.stderr)
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
