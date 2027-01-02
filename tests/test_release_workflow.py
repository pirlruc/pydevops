"""python-release.yml checks, signs and verifies what it publishes (PDO-BUG-04, SC-SIGN-001)."""

import hashlib
import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github' / 'workflows'


def _jobs() -> dict[str, Any]:
    return dict(
        yaml.safe_load((WORKFLOWS / 'python-release.yml').read_text(encoding='utf-8'))['jobs']
    )


def _script(job: str) -> str:
    return '\n'.join(str(step.get('run', '')) for step in _jobs()[job]['steps'])


def test_build_checks_the_tag_version_and_the_metadata_from_the_lock() -> None:
    """The version and twine checks run, and the project syncs from its lock."""
    script = _script('build')
    assert 'python -m scripts.package_check' in script
    assert '--expected "${TAG#v}"' in script
    assert 'uv sync --locked ' in script


def test_the_build_job_cannot_write() -> None:
    """The job that runs the caller's build backend has a read token (CI-025)."""
    assert _jobs()['build']['permissions'] == {'contents': 'read'}


def test_publish_signs_and_attests_with_the_commondevops_pin() -> None:
    """Signing, attestation and verification are the shared release workflow's (SC-SIGN-004)."""
    publish = _jobs()['publish']
    other = (WORKFLOWS / 'devops-ci.yml').read_text(encoding='utf-8')
    path, pin = publish['uses'].split('@')
    assert path == 'pirlruc/commondevops/.github/workflows/common-release-sign.yml'
    assert pin in other
    assert publish['needs'] == 'build'
    assert publish['with']['tag'] == '${{ github.ref_name }}'
    assert publish['with']['release_artifact'] == '${{ needs.build.outputs.artifact_name }}'
    assert publish['permissions'] == {
        'contents': 'write',
        'id-token': 'write',
        'attestations': 'write',
    }


def test_the_jobs_after_publish_run_only_when_it_succeeded() -> None:
    """publish is skippable, so each job behind it names its result (CI-071)."""
    for job in ('install-line', 'install-verify'):
        assert _jobs()[job]['needs'] == 'publish'
        assert _jobs()[job]['if'] == "${{ !cancelled() && needs.publish.result == 'success' }}"


def test_the_install_line_reads_a_sha256sum_sidecar(tmp_path: Path) -> None:
    """The published sidecar is `<hash>  <name>`; the install line takes the hash alone."""
    wheel = 'pkg-1.0.0-py3-none-any.whl'
    digest = hashlib.sha256(b'wheel').hexdigest()
    (tmp_path / 'sidecar').write_text(f'{digest}  {wheel}\n', encoding='utf-8')
    gh = tmp_path / 'gh'
    gh.write_text(
        '#!/bin/sh\n'
        'case "$2" in\n'
        f'download) cp "{tmp_path}/sidecar" "$7/{wheel}.sha256" ;;\n'
        'view) echo notes ;;\n'
        f'edit) cp "$5" "{tmp_path}/notes" ;;\n'
        'esac\n',
        encoding='utf-8',
    )
    gh.chmod(0o755)
    env = os.environ.copy()
    env.update({'PATH': f'{tmp_path}:/usr/bin:/bin', 'TAG': '1.0.0', 'GITHUB_REPOSITORY': 'o/r'})
    subprocess.run(['/bin/bash', '-c', _script('install-line')], check=True, env=env, cwd=tmp_path)
    assert f'{wheel}#sha256={digest}"' in (tmp_path / 'notes').read_text(encoding='utf-8')
