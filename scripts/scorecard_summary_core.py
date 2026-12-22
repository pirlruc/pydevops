"""Core Scorecard JSON/SARIF parsing and markdown rendering."""

from __future__ import annotations

from typing import Any

from scripts.scorecard_scores import _checks, _needs_action, _overall_score
from scripts.scorecard_table import checks_table_block, fmt_score


def render_markdown(data: dict[str, Any], reason_max: int = 100) -> str:
    """Build Markdown table and verdict from Scorecard JSON or SARIF-derived payload."""
    checks = _checks(data)
    checks.sort(key=lambda c: str(c.get('name', '')))
    overall = _overall_score(data, checks)
    repo = data.get('repo')
    repo_name = '—'
    source = ''
    if isinstance(repo, dict):
        repo_name = str(repo.get('name', '—'))
        source = str(repo.get('source', 'cli'))
    elif isinstance(repo, str):
        repo_name = repo

    sarif_note = ''
    if source == 'sarif':
        sarif_note = (
            ' _(URI from Scorecard SARIF metadata — the **GitHub repository** analyzed; '
            'not a dependency package or the `ossf/scorecard-action` line in your workflow)_'
        )

    lines: list[str] = [
        '## OpenSSF Scorecard summary',
        '',
        f'- **Repository analyzed:** `{repo_name}`{sarif_note}',
        f'- **Aggregate score (0–10, higher is better):** {fmt_score(overall)}',
        '',
        '### Checks',
        '',
    ]
    table_caption: str | None = None
    if repo_name != '—':
        table_caption = f'Scope: GitHub repository `{repo_name}` (OpenSSF Scorecard target)'
    lines.extend(checks_table_block(checks, reason_max, repo_caption=table_caption))
    lines.append('')
    action = _needs_action(checks, overall)
    if action:
        verdict = (
            '**Action needed:** review checks with score below 6 or aggregate below 6, '
            'and address Scorecard documentation for those rules.'
        )
    else:
        verdict = (
            '**No immediate action required:** aggregate and per-check scores are at or above the '
            'review threshold (6/10). Re-run periodically as the repo changes.'
        )
    lines.extend(['', '### Verdict', '', verdict, ''])
    return '\n'.join(lines)


