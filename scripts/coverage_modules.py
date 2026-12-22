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


def _check(report: Path, profile: Path, authored_file: Path) -> tuple[list[str], int]:
    """Return the failures of one report and the number of modules it measures.

    Args:
        report: A coverage JSON report with branch data.
        profile: The Python profile thresholds.
        authored_file: File with one authored module path per line.

    Returns:
        One message per failure, and the module count.

    Raises:
        ValueError: The authored list names no module.
    """
    authored = authored_file.read_text(encoding='utf-8').splitlines()
    if not any(line.strip() for line in authored):
        raise ValueError(f'{authored_file} names no authored module')
    floors = require_python_floors(profile)
    files = read_object(report).get('files') or {}
    found = report_problems(files, {}, authored) or coverage_failures(files, floors)
    return found, len(files)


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
        found, count = _check(args.report, args.profile, args.authored)
    except (OSError, ValueError, KeyError, ThresholdError) as exc:
        found, count = [f'cannot check the coverage floors: {exc!r}'], 0
    for item in found:
        print(f'::error::{item}')
    if not found:
        print(f'coverage per module: {count} modules at or above the floors')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
