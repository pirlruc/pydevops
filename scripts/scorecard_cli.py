"""Command line entry for the Scorecard summary: read JSON or SARIF, print Markdown."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from scripts.scorecard_sarif import sarif_to_payload
from scripts.scorecard_scores import _checks
from scripts.scorecard_summary_core import render_markdown


def _with_repo_source(data: dict[str, Any], repo_display: str | None) -> dict[str, Any]:
    """Attach the CLI repository label and a default source to a Scorecard JSON payload."""
    out = dict(data)
    repo = out.get('repo')
    if repo_display and not (isinstance(repo, dict) and repo.get('name')):
        out['repo'] = {'name': repo_display, 'source': 'cli'}
    elif isinstance(repo, dict):
        out['repo'] = {'source': 'cli', **repo}
    return out


def _parse_input(path: Path, repo_display: str | None) -> dict[str, Any]:
    """Load Scorecard JSON/SARIF from file and normalize to summary payload shape."""
    raw_txt = path.read_text(encoding='utf-8', errors='replace')
    data = json.loads(raw_txt)
    if not isinstance(data, dict):
        raise ValueError('Root JSON value must be an object')
    if path.suffix.lower() == '.sarif' or (data.get('version') == '2.1.0' and 'runs' in data):
        return sarif_to_payload(data, repo_display)
    if 'checks' in data or _checks(data):
        return _with_repo_source(data, repo_display)
    raise ValueError('Unrecognized format: expected Scorecard JSON or SARIF 2.1.0')


def _split_repo_option(argv: list[str]) -> tuple[str | None, list[str]]:
    """Pop a leading ``--repo VALUE`` pair from the arguments."""
    if len(argv) >= 2 and argv[0] == '--repo':
        return argv[1], argv[2:]
    return None, argv


def _default_repo_display() -> str | None:
    """Repository label from ``GITHUB_REPOSITORY`` when set."""
    repo = (os.environ.get('GITHUB_REPOSITORY') or '').strip()
    return f'github.com/{repo}' if repo else repo


def main() -> int:
    """CLI: [--repo github.com/owner/name] <results.json|results.sarif> -> Markdown."""
    repo_display, argv = _split_repo_option(sys.argv[1:])
    if len(argv) != 1:
        msg = (
            'usage: scorecard_summary.py [--repo github.com/owner/name] '
            '<results.json|results.sarif>'
        )
        print(msg, file=sys.stderr)
        return 2
    path = Path(argv[0])
    if not path.is_file():
        print(f'Missing input file: {path}', file=sys.stderr)
        return 1
    if repo_display is None:
        repo_display = _default_repo_display()
    try:
        payload = _parse_input(path, repo_display)
    except (json.JSONDecodeError, ValueError, OSError, UnicodeError) as e:
        print(f'Invalid input: {e}', file=sys.stderr)
        return 1
    print(render_markdown(payload))
    return 0
