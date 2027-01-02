"""Check a built wheel and sdist before they are published.

Run as ``python -m scripts.package_check --dist DIR [--expected VERSION]``. Exit 0 when every
check passes, 1 when a check fails, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import zipfile
from collections.abc import Sequence
from email.parser import Parser
from pathlib import Path

from packaging.version import InvalidVersion, Version


class PackageCheckError(Exception):
    """A release-artifact check failed."""


def find_artifacts(dist: Path) -> tuple[Path, Path]:
    """Return the single wheel and the single sdist in ``dist``.

    Args:
        dist: Directory that holds the build output.

    Returns:
        The wheel path and the sdist path.

    Raises:
        PackageCheckError: If the directory does not hold exactly one of each.
    """
    wheels = sorted(dist.glob('*.whl'))
    sdists = sorted(dist.glob('*.tar.gz'))
    if len(wheels) != 1 or len(sdists) != 1:
        found = [p.name for p in wheels + sdists] or ['nothing']
        raise PackageCheckError(
            f'expected exactly one wheel and one sdist in {dist}, found: {", ".join(found)}'
        )
    return wheels[0], sdists[0]


def run_twine(files: Sequence[Path]) -> None:
    """Run ``twine check --strict`` on the given files.

    Args:
        files: Distribution files to check.

    Raises:
        PackageCheckError: If twine exits non-zero.
    """
    cmd = [sys.executable, '-m', 'twine', 'check', '--strict', *map(str, files)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise PackageCheckError(f'twine check failed:\n{result.stdout}{result.stderr}')


def _headers(text: str) -> dict[str, str]:
    """Parse RFC 822 style metadata headers into a dict of first values."""
    return dict(Parser().parsestr(text, headersonly=True).items())


def read_wheel_metadata(wheel: Path) -> dict[str, str]:
    """Read the ``METADATA`` headers of a wheel.

    Args:
        wheel: Wheel path.

    Returns:
        The metadata headers.

    Raises:
        PackageCheckError: If the wheel has no single ``*.dist-info/METADATA``.
    """
    with zipfile.ZipFile(wheel) as archive:
        names = [n for n in archive.namelist() if n.endswith('.dist-info/METADATA')]
        if len(names) != 1:
            raise PackageCheckError(f'{wheel.name}: expected one dist-info/METADATA')
        return _headers(archive.read(names[0]).decode('utf-8'))


def _is_root_pkg_info(member: tarfile.TarInfo) -> bool:
    """Tell whether a tar member is ``<root>/PKG-INFO``."""
    parts = member.name.split('/')
    return member.isfile() and len(parts) == 2 and parts[1] == 'PKG-INFO'


def read_sdist_metadata(sdist: Path) -> dict[str, str]:
    """Read the top-level ``PKG-INFO`` headers of an sdist.

    Args:
        sdist: Source distribution path.

    Returns:
        The metadata headers.

    Raises:
        PackageCheckError: If the sdist has no top-level ``PKG-INFO``.
    """
    with tarfile.open(sdist) as archive:
        for member in filter(_is_root_pkg_info, archive.getmembers()):
            handle = archive.extractfile(member)
            if handle is not None:
                return _headers(handle.read().decode('utf-8'))
    raise PackageCheckError(f'{sdist.name}: no PKG-INFO')


def _import_name_of(path: str) -> str:
    """Return the import name for a RECORD path, or an empty string if it is not one."""
    parts = path.split('/')
    if len(parts) == 1 and parts[0].endswith('.py'):
        return parts[0][: -len('.py')]
    if len(parts) == 2 and parts[1] == '__init__.py':
        return parts[0]
    return ''


def top_level_names(wheel: Path) -> list[str]:
    """List the importable top-level packages and modules in a wheel.

    Args:
        wheel: Wheel path.

    Returns:
        Sorted import names taken from the wheel ``RECORD``.
    """
    with zipfile.ZipFile(wheel) as archive:
        record = [n for n in archive.namelist() if n.endswith('.dist-info/RECORD')]
        text = archive.read(record[0]).decode('utf-8') if record else ''
    paths = (line.split(',')[0] for line in text.splitlines())
    return sorted({name for name in map(_import_name_of, paths) if name})


def pick_import_name(candidates: list[str], override: str) -> str:
    """Choose the import name.

    Args:
        candidates: Top-level names found in the wheel.
        override: Name given on the command line, or an empty string.

    Returns:
        The import name.

    Raises:
        PackageCheckError: If no override is given and there is not exactly one candidate.
    """
    if override:
        return override
    if len(candidates) != 1:
        raise PackageCheckError(
            f'cannot pick an import name, candidates: {candidates or "none"}; use --import-name'
        )
    return candidates[0]


def _parse(label: str, value: str) -> Version:
    """Parse a version string or raise a check failure."""
    try:
        return Version(value)
    except InvalidVersion as exc:
        raise PackageCheckError(f'{label} is not a valid version: {value!r}') from exc


def check_versions(wheel_meta: dict[str, str], sdist_meta: dict[str, str], expected: str) -> str:
    """Compare the wheel, sdist and expected versions.

    Args:
        wheel_meta: Wheel metadata headers.
        sdist_meta: Sdist metadata headers.
        expected: Version the caller expects, or an empty string to skip the comparison.

    Returns:
        The wheel version string.

    Raises:
        PackageCheckError: If the versions differ, are invalid, or ``expected`` has a ``v``.
    """
    wheel_v = wheel_meta.get('Version', '')
    sdist_v = sdist_meta.get('Version', '')
    if _parse('wheel version', wheel_v) != _parse('sdist version', sdist_v):
        raise PackageCheckError(f'wheel version {wheel_v} differs from sdist version {sdist_v}')
    if expected:
        if expected.startswith(('v', 'V')):
            raise PackageCheckError(f'expected version {expected!r} has a leading v; strip it')
        if _parse('expected version', expected) != _parse('wheel version', wheel_v):
            raise PackageCheckError(f'package version {wheel_v} differs from expected {expected}')
    return wheel_v


def write_outputs(path: str, values: dict[str, str]) -> None:
    """Append ``key=value`` lines to a GitHub output file.

    Args:
        path: Output file path, or an empty string to write nothing.
        values: Output names and values.
    """
    if path:
        with open(path, 'a', encoding='utf-8') as handle:
            handle.writelines(f'{key}={value}\n' for key, value in values.items())


def check_package(dist: Path, expected: str, import_name: str | None) -> dict[str, str]:
    """Run every check on the artifacts in ``dist``.

    Args:
        dist: Directory that holds the build output.
        expected: Expected version, or an empty string.
        import_name: Import name override, an empty string to detect it, or None when\n            nothing imports the wheel.

    Returns:
        The outputs: version, wheel, sdist and import_name.
    """
    wheel, sdist = find_artifacts(dist)
    run_twine([wheel, sdist])
    version = check_versions(read_wheel_metadata(wheel), read_sdist_metadata(sdist), expected)
    name = '' if import_name is None else pick_import_name(top_level_names(wheel), import_name)
    return {'version': version, 'wheel': wheel.name, 'sdist': sdist.name, 'import_name': name}


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser(description='Check a built wheel and sdist.')
    parser.add_argument('--dist', type=Path, required=True, help='directory with the build output')
    parser.add_argument('--expected', default='', help='expected version, without a leading v')
    parser.add_argument('--import-name', default='', help='override the detected import name')
    parser.add_argument(
        '--skip-import-name', action='store_true', help='pick no import name (no import follows)'
    )
    parser.add_argument(
        '--github-output', default=os.environ.get('GITHUB_OUTPUT', ''), help='GitHub output file'
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments, or None to read ``sys.argv``.

    Returns:
        0 on success, 1 when a check fails. A usage error exits with 2 through argparse.
    """
    args = build_parser().parse_args(argv)
    try:
        import_name = None if args.skip_import_name else args.import_name
        outputs = check_package(args.dist, args.expected, import_name)
    except (PackageCheckError, OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        print(f'package check failed: {exc}', file=sys.stderr)
        return 1
    write_outputs(args.github_output, outputs)
    print(
        f'package ok: {outputs["wheel"]} + {outputs["sdist"]} '
        f'version={outputs["version"]} import_name={outputs["import_name"]}'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
