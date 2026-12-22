"""SARIF utility helpers for scorecard summary parsing."""

from __future__ import annotations

from typing import Any


def _snippet_from_one_location(loc: object) -> str:
    """Extract trimmed ``physicalLocation.region.snippet.text`` from one SARIF location."""
    node: object = loc
    for key in ('physicalLocation', 'region', 'snippet'):
        node = node.get(key) if isinstance(node, dict) else None
    text = node.get('text') if isinstance(node, dict) else None
    return text.strip() if isinstance(text, str) else ''


def snippet_from_sarif_result(res: dict[str, Any]) -> str:
    """First non-empty ``locations[].physicalLocation`` snippet text."""
    locs = res.get('locations')
    snippets = (_snippet_from_one_location(loc) for loc in locs) if isinstance(locs, list) else ()
    return next((text for text in snippets if text), '')


_PROVENANCE_KEYS = ('repositoryUri', 'repositoryURL', 'uri', 'url', 'repositoryUrl')
_PROPERTY_KEYS = ('repositoryUri', 'repository', 'repo', 'repositoryURL')


def _first_text(mapping: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    """Return the first non-blank string value among ``keys``, stripped."""
    for key in keys:
        val = mapping.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _first_text_in_items(items: object, keys: tuple[str, ...]) -> str | None:
    """Return the first non-blank string under ``keys`` in a list of objects."""
    if not isinstance(items, list):
        return None
    for item in items:
        if isinstance(item, dict) and (got := _first_text(item, keys)):
            return got
    return None


def _uri_from_provenance(run: dict[str, Any]) -> str | None:
    """Repository URI from ``versionControlProvenance`` entries."""
    return _first_text_in_items(run.get('versionControlProvenance'), _PROVENANCE_KEYS)


def _uri_from_properties(run: dict[str, Any]) -> str | None:
    """Repository URI from the run ``properties`` object."""
    props = run.get('properties')
    return _first_text(props, _PROPERTY_KEYS) if isinstance(props, dict) else None


def _uri_from_invocations(run: dict[str, Any]) -> str | None:
    """Repository URI from an invocation ``workingDirectory`` object."""
    inv = run.get('invocations')
    if not isinstance(inv, list):
        return None
    dirs = [i.get('workingDirectory') for i in inv if isinstance(i, dict)]
    return _first_text_in_items(dirs, ('uri',))


def repo_uri_from_sarif_run(run: dict[str, Any]) -> str | None:
    """Best-effort repository URI embedded in Scorecard SARIF."""
    for finder in (_uri_from_provenance, _uri_from_properties, _uri_from_invocations):
        got = finder(run)
        if got:
            return got
    return None


def sarif_driver(run: dict[str, Any]) -> dict[str, Any]:
    """Return the SARIF tool.driver object or raise a controlled error."""
    tool = run.get('tool')
    if tool is None:
        return {}
    if not isinstance(tool, dict):
        raise ValueError('Invalid SARIF run: tool must be an object')
    driver = tool.get('driver')
    if driver is None:
        return {}
    if not isinstance(driver, dict):
        raise ValueError('Invalid SARIF run: tool.driver must be an object')
    return driver
