#!/usr/bin/env python3
"""Fail if SPDX SBOM violates SC-LIC-001 deny-list or allow-list policy.

Deny and allow entries match whole SPDX ids, or the start of an id before a
suffix (see ``license_expression``). The allow list, when non-empty, must cover
each asserted license. Empty allow + empty deny means the gate runs but denies
nothing. An SBOM that is missing or has no package list fails (CI-035).

A caller deny list can add entries. It must cover every entry of the org
``license_deny_list``, or a deviation with that ``key`` records the shorter list
as ``repo_value`` (``GUARDRAIL_DEVIATIONS`` names the file).

``LICENSE_OWN_PACKAGE`` names the caller's own package, which both lists leave
out. A name that is not in the SBOM fails.

The deny matching and the own package follow ``license_gate.py`` of commondevops.
This gate stays here for the allow list and the deviation record, which that one
does not have (``tests/test_license_parity.py``).

Run from the DevOps checkout: ``python -m scripts.license_gate``.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from scripts.deviation_records import caller_deviations, list_items, recorded_values
from scripts.license_expression import allowed, denied, names
from scripts.license_own_package import is_exact_name, without_own_package

_UNKNOWN = ('NOASSERTION', 'NONE')


def _parse_string_list(raw: str, env_name: str) -> list[str]:
    """Return normalized lowercase strings from a JSON array string."""
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        raise ValueError(f'{env_name} must be a JSON array')

    out: list[str] = []
    for x in parsed:
        if isinstance(x, str):
            s = x.lower().strip()
            if s:
                out.append(s)

    return out


def _parse_deny_list(raw: str) -> list[str]:
    """Return normalized lowercase deny substrings from a JSON array string."""
    return _parse_string_list(raw, 'LICENSE_DENY_LIST')


def _parse_yaml_bracket_list(text: str, key: str) -> list[str] | None:
    """Parse ``key: []`` or ``key: ["MIT"]``; None when the key is absent or unreadable."""
    match = re.search(
        rf'^{re.escape(key)}:\s*(\[[^\]]*\])\s*(?:#.*)?$',
        text,
        flags=re.M,
    )
    if match is None:
        return None
    try:
        return _parse_string_list(match.group(1), key)
    except (json.JSONDecodeError, ValueError):
        return None


def load_allow_list_from_thresholds(path: Path) -> list[str]:
    """Read ``license_allow_list`` from a vendored supply-chain thresholds file."""
    if not path.is_file():
        return []
    parsed = _parse_yaml_bracket_list(path.read_text(encoding='utf-8'), 'license_allow_list')
    return parsed or []


def _declared_licenses(pkg: Any) -> list[str]:
    """Return the known license fields of a package.

    Syft puts NOASSERTION in ``licenseConcluded`` and the license in
    ``licenseDeclared``, so each field is read on its own.
    """
    if not isinstance(pkg, dict):
        return []
    fields = (pkg.get(key) for key in ('licenseConcluded', 'licenseDeclared'))
    return list(dict.fromkeys(str(value) for value in fields if value and value not in _UNKNOWN))


def _deny_hit(pkg: Any, deny_l: list[str]) -> str | None:
    """Describe a package with a license that the deny list names, else None."""
    known = _declared_licenses(pkg)
    found = {entry for value in known for entry in denied(value, deny_l)}
    if not found:
        return None
    pat = ', '.join(f"'{m}'" for m in deny_l if m in found)
    return f'{pkg.get("name", "?")}: {" / ".join(known)} (matched deny pattern(s) {pat})'


def _find_license_hits(packages: list[Any], deny_l: list[str]) -> list[str]:
    """Collect human-readable hit strings for packages matching any deny pattern."""
    return [hit for pkg in packages if (hit := _deny_hit(pkg, deny_l)) is not None]


def _find_allow_misses(packages: list[Any], allow_l: list[str]) -> list[str]:
    """Collect packages with a license that the allow list does not cover."""
    misses: list[str] = []
    for pkg in packages:
        known = _declared_licenses(pkg)
        if not all(allowed(value, allow_l) for value in known):
            misses.append(
                f'{pkg.get("name", "?")}: {" / ".join(known)} (not on license_allow_list)'
            )
    return misses


def _thresholds_path() -> Path:
    """Vendored SC-LIC-001 lists next to this script, else env override."""
    env = os.environ.get('LICENSE_THRESHOLDS_PATH', '')
    if env:
        return Path(env)
    return Path(__file__).resolve().parent / 'supply-chain.profile.thresholds.yml'


class LicensePolicyError(ValueError):
    """Invalid LICENSE_* env JSON."""

    def __init__(self, message: str, code: int = 2) -> None:
        super().__init__(message)
        self.code = code


def _org_deny_list() -> list[str]:
    """Return the org deny list of the vendored profile, failing closed (CI-022)."""
    path = _thresholds_path()
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    org = _parse_yaml_bracket_list(text, 'license_deny_list')
    if org is None:
        raise LicensePolicyError(f'CI-022: no readable license_deny_list in {path}')
    return org


def _covers(deny_l: list[str], entries: list[str]) -> bool:
    """Whether each of ``entries`` is named by an entry of ``deny_l``."""
    return all(any(names(entry, wanted) for entry in deny_l) for wanted in entries)


def _require_org_entries(deny_l: list[str]) -> None:
    """Fail when the list drops an org entry that no deviation records.

    A record holds when the list still covers everything in its ``repo_value``.
    """
    dropped = [entry for entry in _org_deny_list() if not _covers(deny_l, [entry])]
    if not dropped:
        return
    records = recorded_values(caller_deviations(), 'license_deny_list')
    if any(_covers(deny_l, list_items(value)) for value in records):
        return
    raise LicensePolicyError(
        f'SC-LIC-001: license_deny_list drops the org entries {", ".join(dropped)}, and no '
        'approved, unexpired entry of docs/guardrail-deviations.yml with key '
        'license_deny_list records this list',
        code=1,
    )


def _policy_lists() -> tuple[list[str], list[str]]:
    """Load deny/allow lists from env or vendored YAML."""
    raw = os.environ.get('LICENSE_DENY_LIST')
    try:
        deny_l = _org_deny_list() if raw is None else _parse_deny_list(raw)
    except LicensePolicyError:
        raise
    except (json.JSONDecodeError, ValueError) as e:
        raise LicensePolicyError(f'Invalid LICENSE_DENY_LIST: {e}') from e
    _require_org_entries(deny_l)

    raw_allow = os.environ.get('LICENSE_ALLOW_LIST')
    try:
        if raw_allow is None:
            allow_l = load_allow_list_from_thresholds(_thresholds_path())
        else:
            allow_l = _parse_string_list(raw_allow, 'LICENSE_ALLOW_LIST')
    except (json.JSONDecodeError, ValueError) as e:
        raise LicensePolicyError(f'Invalid LICENSE_ALLOW_LIST: {e}') from e
    return deny_l, allow_l


def main() -> int:
    """Entry point: SPDX path, own package and deny/allow lists from env or thresholds YAML."""
    sbom = Path(os.environ.get('SPDX_SBOM_PATH', 'quality-output/sbom-spdx.json'))
    try:
        deny_l, allow_l = _policy_lists()
    except LicensePolicyError as e:
        print(str(e), file=sys.stderr)
        return e.code

    own = os.environ.get('LICENSE_OWN_PACKAGE', '')
    if not is_exact_name(own):
        print(f'LICENSE_OWN_PACKAGE is one exact package name, not {own!r}', file=sys.stderr)
        return 2
    return _check_sbom(sbom, own, deny_l, allow_l)


def _check_sbom(sbom: Path, own: str, deny_l: list[str], allow_l: list[str]) -> int:
    """Check the packages of one SBOM, without the own package when it is named."""
    if not sbom.is_file():
        print(f'No SPDX SBOM at {sbom}; license gate fails closed.', file=sys.stderr)
        return 1

    try:
        data = json.loads(sbom.read_text(encoding='utf-8', errors='replace'))
    except json.JSONDecodeError as e:
        print(f'Invalid SPDX JSON at {sbom}: {e}', file=sys.stderr)
        return 3

    packages = data.get('packages') if isinstance(data, dict) else None
    if not isinstance(packages, list):
        print(f'{sbom} has no package list, so no license was checked', file=sys.stderr)
        return 3
    if own and (packages := without_own_package(packages, own)) is None:
        print(f'The own package {own!r} is not in the SBOM', file=sys.stderr)
        return 1
    return _check_packages(packages, deny_l, allow_l)


def _print_findings(title: str, findings: list[str]) -> None:
    """Print a titled bullet list to stderr."""
    print(title, file=sys.stderr)
    for finding in findings:
        print(f'  - {finding}', file=sys.stderr)


def _check_packages(packages: list[Any], deny_l: list[str], allow_l: list[str]) -> int:
    """Return 1 when a package is denied or off the allow list, else 0."""
    hits = _find_license_hits(packages, deny_l)
    if hits:
        _print_findings('Denied licenses detected in SPDX SBOM:', hits)
        return 1
    misses = _find_allow_misses(packages, allow_l) if allow_l else []
    if misses:
        _print_findings('Licenses not on SC-LIC-001 allow-list:', misses)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
