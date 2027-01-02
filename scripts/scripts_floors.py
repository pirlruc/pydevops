"""Check each module of a flat-script repository against the Python floors (PDO-SCRIPTS-001).

A total hides one weak module, so coverage (PY-TEST-002) and maintainability
(PY-CPLX-002) are checked per module, and complexity (PY-CPLX-001) per block.
The coverage JSON report names the modules, so the caller's
``[tool.coverage.run]`` is the only list of exclusions. Radon's ``cc -j`` and
``mi -j`` output for the same folder gives the metrics. A module that the report
names and radon did not measure fails, and so does an empty report (CI-035).
A module can keep a lower MI floor, and the profile can hold a floor looser
than the org one, only when the caller's ``docs/guardrail-deviations.yml``
records it.

Run from the DevOps checkout::

    python -m scripts.scripts_floors coverage.json --cc cc.json --mi mi.json --profile <yml>
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from scripts.deviation_records import looser_values, unrecorded
from scripts.org_thresholds import ThresholdError, load_python_floors, require_python_floors


def percent(part: int, total: int) -> float:
    """Return a share in percent. Nothing to measure counts as complete.

    Args:
        part: Covered count.
        total: Count to cover.

    Returns:
        The share in percent.
    """
    return 100.0 if total == 0 else 100.0 * part / total


def coverage_failures(files: dict[str, Any], floors: dict[str, float]) -> list[str]:
    """Return the modules below the statement or the branch floor.

    Args:
        files: The ``files`` map of a coverage JSON report with branch data.
        floors: The Python floors.

    Returns:
        One message per module and kind below its floor.
    """
    found: list[str] = []
    for name, data in sorted(files.items()):
        summary = data['summary']
        measured = {
            'statement': percent(summary['covered_lines'], summary['num_statements']),
            'branch': percent(summary['covered_branches'], summary['num_branches']),
        }
        for kind, value in measured.items():
            floor = floors[f'{kind}_coverage']
            if value < floor:
                found.append(f'PY-TEST-002: {name}: {kind} coverage {value:.1f} < {floor:g}')
    return found


def number(entry: Any, key: str) -> float | None:
    """Return one number of a radon entry, or None when radon has none.

    Args:
        entry: One block of ``radon cc -j`` or one module of ``radon mi -j``.
        key: ``complexity`` or ``mi``.

    Returns:
        The value as a float, or None.
    """
    value = entry.get(key) if isinstance(entry, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def measured_blocks(
    cc: dict[str, Any], modules: Sequence[str]
) -> tuple[list[tuple[str, str, float]], list[str]]:
    """Return the blocks radon measured, and the modules it has no list for.

    Args:
        cc: Output of ``radon cc -j``.
        modules: Module paths to read.

    Returns:
        Rows of module, block name and complexity, and the modules without a result.
    """
    rows: list[tuple[str, str, float]] = []
    missing: list[str] = []
    for name in modules:
        blocks = cc.get(name)
        if not isinstance(blocks, list):
            missing.append(name)
            continue
        for block in blocks:
            value = number(block, 'complexity')
            if value is not None:
                rows.append((name, str(block.get('name')), value))
    return rows, missing


def average_cc_failure(rows: list[tuple[str, str, float]], floors: dict[str, float]) -> list[str]:
    """Return a failure when the average block complexity is over its limit.

    Args:
        rows: Module, block name and complexity of every block.
        floors: The Python floors.

    Returns:
        One message, or none.
    """
    average = statistics.mean(value for *_, value in rows) if rows else 0.0
    limit = floors['avg_cyclomatic_complexity']
    if average > limit:
        return [f'PY-CPLX-001: average CC {average:.2f} > {limit:g}']
    return []


def complexity_failures(
    cc: dict[str, Any], modules: Sequence[str], floors: dict[str, float]
) -> list[str]:
    """Return the blocks over the maximum, and an average over the limit.

    Args:
        cc: Output of ``radon cc -j``.
        modules: Module paths to check.
        floors: The Python floors.

    Returns:
        One message per failure.
    """
    rows, missing = measured_blocks(cc, modules)
    limit = floors['max_cyclomatic_complexity']
    found = [f'PY-CPLX-001: {name}: radon cc has no result' for name in missing]
    for name, block, value in rows:
        if value > limit:
            found.append(f'PY-CPLX-001: {name}: {block} has CC {value:g} > {limit:g}')
    return found + average_cc_failure(rows, floors)


def mi_scores(mi: dict[str, Any], modules: Sequence[str]) -> tuple[dict[str, float], list[str]]:
    """Return the MI of each module radon measured, and the modules it did not.

    Args:
        mi: Output of ``radon mi -j``.
        modules: Module paths to read.

    Returns:
        MI by module path, and the modules without a result.
    """
    scores: dict[str, float] = {}
    missing: list[str] = []
    for name in modules:
        score = number(mi.get(name), 'mi')
        if score is None:
            missing.append(name)
        else:
            scores[name] = score
    return scores, missing


def average_mi_failure(scores: dict[str, float], floors: dict[str, float]) -> list[str]:
    """Return a failure when the average MI is under its limit.

    Args:
        scores: MI by module path.
        floors: The Python floors.

    Returns:
        One message, or none.
    """
    limit = floors['avg_maintainability_index']
    average = statistics.mean(scores.values()) if scores else limit
    if average < limit:
        return [f'PY-CPLX-002: average MI {average:.2f} < {limit:g}']
    return []


def maintainability_failures(
    mi: dict[str, Any],
    modules: Sequence[str],
    floors: dict[str, float],
    recorded: dict[str, float],
) -> list[str]:
    """Return the modules below their MI floor, and an average below the limit.

    Args:
        mi: Output of ``radon mi -j``.
        modules: Module paths to check.
        floors: The Python floors.
        recorded: A lower floor that a deviation records for one module.

    Returns:
        One message per failure.
    """
    scores, missing = mi_scores(mi, modules)
    found = [f'PY-CPLX-002: {name}: radon mi has no result' for name in missing]
    for name, score in scores.items():
        floor = recorded.get(name, floors['min_maintainability_index'])
        if score < floor:
            found.append(f'PY-CPLX-002: {name}: MI {score:.2f} < {floor:g}')
    return found + average_mi_failure(scores, floors)


def recorded_floor(text: str) -> tuple[str, float]:
    """Parse ``PATH=VALUE`` into a module path and an MI floor.

    Args:
        text: One recorded floor.

    Returns:
        The module path and its floor.

    Raises:
        argparse.ArgumentTypeError: The text is not ``PATH=VALUE`` with a number.
    """
    name, sep, value = text.partition('=')
    if not sep or not name:
        raise argparse.ArgumentTypeError(f'{text!r} is not PATH=VALUE')
    try:
        return name, float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f'{text!r} is not PATH=VALUE') from exc


def module_key(path: str) -> str:
    """Return a module path without a leading ``./``, for comparison."""
    return path.strip().removeprefix('./')


def report_problems(
    files: dict[str, Any], recorded: dict[str, float], authored: Sequence[str] = ()
) -> list[str]:
    """Return why a report cannot be checked: no modules, no branches, unknown records.

    Args:
        files: The ``files`` map of a coverage JSON report.
        recorded: Lower MI floors by module path.
        authored: Authored module paths; each one must be in the report (PY-TEST-002).

    Returns:
        One message per problem; empty when the report can be checked.
    """
    if not files:
        return ['the coverage report has no modules, so nothing was checked']
    unknown = sorted(set(recorded) - set(files))
    found = [f'recorded MI floor for {name}, which the report does not measure' for name in unknown]
    measured = {module_key(name) for name in files}
    found.extend(
        f'PY-TEST-002: {name} is authored but the coverage report does not measure it'
        for name in sorted({module_key(path) for path in authored if path.strip()} - measured)
    )
    return found + _branchless(files)


def _branchless(files: dict[str, Any]) -> list[str]:
    """Report one message per module whose coverage data lacks branch counts."""
    return [
        f'{name}: the coverage report has no branch data; run it with branch = true'
        for name, data in sorted(files.items())
        if 'num_branches' not in data['summary']
    ]


def report_failures(
    report: dict[str, Any],
    metrics: tuple[dict[str, Any], dict[str, Any]],
    floors: dict[str, float],
    recorded: dict[str, float],
    authored: Sequence[str] = (),
) -> list[str]:
    """Return every failure of the modules in one coverage report.

    Args:
        report: A coverage JSON report.
        metrics: Output of ``radon cc -j`` and of ``radon mi -j``.
        floors: The Python floors.
        recorded: Lower MI floors by module path.
        authored: Authored module paths that the report must contain.

    Returns:
        One message per failure; empty when every module meets its floors.
    """
    files = report.get('files') or {}
    found = report_problems(files, recorded, authored)
    if found:
        return found
    modules = sorted(files)
    cc, mi = metrics
    print(f'modules checked: {len(modules)}')
    return [
        *coverage_failures(files, floors),
        *complexity_failures(cc, modules, floors),
        *maintainability_failures(mi, modules, floors, recorded),
    ]


def read_object(path: Path) -> dict[str, Any]:
    """Read a JSON file whose root is an object.

    Args:
        path: The file.

    Returns:
        The object.

    Raises:
        ValueError: The root is not an object.
    """
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'{path}: the root is not a JSON object')
    return data


def main(argv: Sequence[str] | None = None) -> int:
    """Check one coverage report and print one error line per failure.

    Args:
        argv: Command-line arguments without the program name.

    Returns:
        0 when every module meets its floors, else 1.
    """
    parser = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    parser.add_argument('report', type=Path, help='coverage json report with branch data')
    parser.add_argument('--cc', type=Path, required=True, help='radon cc -j output')
    parser.add_argument('--mi', type=Path, required=True, help='radon mi -j output')
    parser.add_argument('--profile', type=Path, required=True, help='Python profile thresholds')
    parser.add_argument(
        '--recorded-mi', type=recorded_floor, action='append', default=[], metavar='PATH=VALUE'
    )
    parser.add_argument(
        '--authored',
        type=Path,
        help='file with one authored module path per line; each must be in the report',
    )
    parser.add_argument(
        '--deviations',
        type=Path,
        default=Path('docs/guardrail-deviations.yml'),
        help='deviations file that records each floor below the profile or the org value',
    )
    args = parser.parse_args(argv)
    try:
        authored = args.authored.read_text(encoding='utf-8').splitlines() if args.authored else []
        floors = require_python_floors(args.profile)
        metrics = (read_object(args.cc), read_object(args.mi))
        org = load_python_floors(Path(__file__).resolve().parents[1])
        found = [
            *looser_values(floors, org, args.deviations),
            *unrecorded(
                args.recorded_mi,
                args.deviations,
                'min_maintainability_index',
                floors['min_maintainability_index'],
            ),
            *report_failures(
                read_object(args.report), metrics, floors, dict(args.recorded_mi), authored
            ),
        ]
    except (OSError, ValueError, KeyError, ThresholdError) as exc:
        found = [f'cannot check the floors: {exc!r}']
    for item in found:
        print(f'::error::{item}')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
