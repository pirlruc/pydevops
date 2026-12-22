"""Map Scorecard SARIF 2.1.0 into the Scorecard-like summary payload."""

from __future__ import annotations

from typing import Any

from scripts.scorecard_sarif_message import _message_text, _score_and_reason
from scripts.scorecard_sarif_utils import (
    repo_uri_from_sarif_run,
    sarif_driver,
    snippet_from_sarif_result,
)


def _rule_name(rule: dict[str, Any]) -> str:
    """Resolve human-readable rule name from SARIF rule object."""
    name = rule.get('name')
    if isinstance(name, str) and name.strip():
        return name.strip()
    sd = rule.get('shortDescription')
    if isinstance(sd, dict):
        t = sd.get('text')
        if isinstance(t, str) and t.strip():
            return t.strip()
    rid = rule.get('id')
    return str(rid) if rid else '?'


def _sarif_result_to_check(
    res: dict[str, Any],
    rule_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Map one SARIF result entry into a Scorecard check row."""
    rid = str(res.get('ruleId', ''))
    score, reason = _score_and_reason(_message_text(res))
    rule = rule_by_id.get(rid, {})
    name = _rule_name(rule) if rule else rid or '?'
    return {
        'name': name,
        'score': score,
        'reason': reason,
        'snippet': snippet_from_sarif_result(res),
    }


def _first_run(sarif: dict[str, Any]) -> dict[str, Any]:
    """Return the first SARIF run or raise a controlled error."""
    runs = sarif.get('runs')
    if not isinstance(runs, list) or not runs:
        raise ValueError('SARIF has no runs')
    run0 = runs[0]
    if not isinstance(run0, dict):
        raise ValueError('Invalid SARIF run')
    return run0


def _rules_by_id(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index the driver rules of a run by id."""
    rules_raw = sarif_driver(run).get('rules')
    rules_list: list[Any] = rules_raw if isinstance(rules_raw, list) else []
    return {str(r['id']): r for r in rules_list if isinstance(r, dict) and r.get('id')}


def _repo_field(sarif_repo: str | None, repo_display: str | None) -> str | dict[str, str]:
    """Choose the repository label: SARIF metadata first, then the CLI value."""
    chosen = (sarif_repo or (repo_display or '').strip() or '').strip() or None
    if not chosen:
        return '—'
    return {'name': chosen, 'source': 'sarif' if sarif_repo else 'cli'}


def sarif_to_payload(sarif: dict[str, Any], repo_display: str | None) -> dict[str, Any]:
    """Build a Scorecard-like payload (repo + checks) from Scorecard SARIF 2.1.0."""
    run0 = _first_run(sarif)
    rule_by_id = _rules_by_id(run0)
    results_raw = run0.get('results')
    results: list[Any] = results_raw if isinstance(results_raw, list) else []
    checks = [_sarif_result_to_check(r, rule_by_id) for r in results if isinstance(r, dict)]
    checks.sort(key=lambda c: str(c.get('name', '')))
    return {'repo': _repo_field(repo_uri_from_sarif_run(run0), repo_display), 'checks': checks}
