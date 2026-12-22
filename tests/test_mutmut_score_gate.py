"""Tests for scripts.mutmut_score_gate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import mutmut_score_gate as msg


@pytest.fixture(autouse=True)
def _profile_floor_zero(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give every test a profile, so none depends on the guardrails checkout."""
    profile = tmp_path / 'default-profile.thresholds.yml'
    profile.write_text('mutation_score_min: 0\n', encoding='utf-8')
    monkeypatch.setenv('MUTMUT_PROFILE', str(profile))


def test_gate_passes_at_threshold(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Score exactly at minimum passes."""
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': 85, 'survived': 15}), encoding='utf-8')
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(p))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '85')
    assert msg.main() == 0


def test_gate_fails_below_threshold(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Score below minimum fails."""
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': 84, 'survived': 16}), encoding='utf-8')
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(p))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '85')
    assert msg.main() == 1


def test_gate_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(tmp_path / 'nope.json'))
    assert msg.main() == 1


def test_gate_zero_denominator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': 0, 'survived': 0}), encoding='utf-8')
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(p))
    assert msg.main() == 1


def test_gate_invalid_min_score_not_a_number(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': 90, 'survived': 10}), encoding='utf-8')
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(p))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', 'not-a-float')
    assert msg.main() == 1
    err = capsys.readouterr().err
    assert 'MUTMUT_MIN_SCORE must be a number' in err


def test_gate_min_score_out_of_range(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': 90, 'survived': 10}), encoding='utf-8')
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(p))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '101')
    assert msg.main() == 1
    err = capsys.readouterr().err
    assert 'between 0 and 100' in err


def _stats(tmp_path: Path, killed: int, survived: int) -> Path:
    p = tmp_path / 'stats.json'
    p.write_text(json.dumps({'killed': killed, 'survived': survived}), encoding='utf-8')
    return p


def _profile(tmp_path: Path, body: str) -> Path:
    p = tmp_path / 'profile.thresholds.yml'
    p.write_text(body, encoding='utf-8')
    return p


def test_gate_reads_floor_from_profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without MUTMUT_MIN_SCORE the caller profile sets the floor (PDO-MUT-001)."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 85, 15)))
    monkeypatch.setenv(
        'MUTMUT_PROFILE', str(_profile(tmp_path, 'mutation_score_min: 90  # PY-TEST-005\n'))
    )
    monkeypatch.delenv('MUTMUT_MIN_SCORE', raising=False)
    assert msg.main() == 1


def test_gate_passes_at_profile_floor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A score equal to the profile floor passes."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 70, 30)))
    monkeypatch.setenv('MUTMUT_PROFILE', str(_profile(tmp_path, 'mutation_score_min: 70\n')))
    monkeypatch.delenv('MUTMUT_MIN_SCORE', raising=False)
    assert msg.main() == 0


def test_gate_missing_profile_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing profile file fails, even with a stricter override."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 99, 1)))
    monkeypatch.setenv('MUTMUT_PROFILE', str(tmp_path / 'absent.yml'))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '90')
    assert msg.main() == 1
    assert 'absent.yml' in capsys.readouterr().err


def test_gate_profile_without_key_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A profile without mutation_score_min fails closed."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 99, 1)))
    monkeypatch.setenv(
        'MUTMUT_PROFILE', str(_profile(tmp_path, 'statement_coverage: 95\nmutation_score_min:\n'))
    )
    monkeypatch.delenv('MUTMUT_MIN_SCORE', raising=False)
    assert msg.main() == 1
    assert 'mutation_score_min' in capsys.readouterr().err


def test_gate_override_cannot_lower_profile(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """MUTMUT_MIN_SCORE below the profile floor fails: it would lower a gate."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 99, 1)))
    monkeypatch.setenv('MUTMUT_PROFILE', str(_profile(tmp_path, 'mutation_score_min: 70\n')))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '60')
    assert msg.main() == 1
    assert 'below the profile floor' in capsys.readouterr().err


def test_gate_stricter_override_applies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A stricter MUTMUT_MIN_SCORE replaces the profile floor."""
    monkeypatch.setenv('MUTMUT_CICD_STATS', str(_stats(tmp_path, 80, 20)))
    monkeypatch.setenv('MUTMUT_PROFILE', str(_profile(tmp_path, 'mutation_score_min: 70\n')))
    monkeypatch.setenv('MUTMUT_MIN_SCORE', '85')
    assert msg.main() == 1
