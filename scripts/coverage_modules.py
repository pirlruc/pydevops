"""Check statement and branch coverage of every authored module (PY-TEST-002).

The pytest total hides one weak module, so each module of a coverage JSON report must
meet the statement and branch floors. The report must contain every authored module and
carry branch data, and an empty report fails (CI-035).

    python -m scripts.coverage_modules coverage.json --profile <yml> --authored <list>
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from scripts.org_thresholds import ThresholdError, require_python_floors
from scripts.scripts_floors import coverage_failures, read_object, report_problems


def main(argv: Sequence[str] | None = None) -> int:
    """Print one error line per module below a floor.

    Args:
        argv: Command-line arguments without the program name.

    Returns:
        0 when every authored module meets both floors, else 1.
    """
    parser = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    parser.add_argument('report', type=Path, help='coverage json report with branch data')
    parser.add_argument('--profile', type=Path, required=True, help='Python profile thresholds')
    parser.add_argument('--authored', type=Path, required=True, help='one module path per line')
    args = parser.parse_args(argv)
    try:
        authored = args.authored.read_text(encoding='utf-8').splitlines()
        if not any(line.strip() for line in authored):
            raise ValueError(f'{args.authored} names no authored module')
        floors = require_python_floors(args.profile)
        files = read_object(args.report).get('files') or {}
        found = report_problems(files, {}, authored) or coverage_failures(files, floors)
    except (OSError, ValueError, KeyError, ThresholdError) as exc:
        found = [f'cannot check the coverage floors: {exc!r}']
    for item in found:
        print(f'::error::{item}')
    if not found:
        print(f'coverage per module: {len(files)} modules at or above the floors')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
