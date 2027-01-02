"""One quality comment per call, updated in place (PDO-AUDIT22-001-T7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import pr_comment_markdown

WORKFLOW = Path(__file__).resolve().parent.parent / '.github' / 'workflows' / 'python-quality.yml'


def test_the_marker_is_the_first_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The workflow finds its comment by this line; ``--`` would close the HTML comment."""
    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_path))
    monkeypatch.setenv('QUALITY_COMMENT_KEY', 'app/x-->y')
    assert pr_comment_markdown.main() == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert first == '<!-- pydevops-quality app/x__y -->'


def test_the_workflow_updates_the_comment_with_the_marker() -> None:
    """The comment job updates the comment that starts with the marker line."""
    text = WORKFLOW.read_text(encoding='utf-8')
    assert 'QUALITY_COMMENT_KEY: ${{ inputs.working_directory }}' in text
    assert 'github.paginate(github.rest.issues.listComments' in text
    assert 'github.rest.issues.updateComment(' in text
