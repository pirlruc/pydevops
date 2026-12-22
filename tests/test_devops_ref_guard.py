"""The devops_ref guard accepts only a commit SHA or a release tag (CI-034)."""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = (
    "python-quality.yml",
    "python-mutation.yml",
    "python-package.yml",
    "python-release.yml",
    "python-scripts.yml",
)
START = "# >>> devops_ref guard"
END = "# <<< devops_ref guard"
SHA = "2cef48cc06decc1db67de76ef291d346b800fbef"


def _guard(name: str) -> str:
    """Return the dedented guard block of one workflow."""
    lines = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith(START)]
    ends = [i for i, line in enumerate(lines) if line.strip() == END]
    assert len(starts) == 1 and len(ends) == 1, f"{name}: expected one guard block"
    block = lines[starts[0] : ends[0] + 1]
    indent = len(block[0]) - len(block[0].lstrip())
    return "\n".join(line[indent:] for line in block) + "\n"


def test_every_copy_is_the_same() -> None:
    """Every workflow carries the same guard text."""
    assert len({_guard(name) for name in WORKFLOWS}) == 1


@pytest.mark.parametrize(
    ("ref", "accepted"),
    [
        (SHA, True),
        ("3.15.0", True),
        ("main", False),
        ("feature-x", False),
        (SHA[:39], False),
        (SHA.upper(), False),
        (SHA + "0", False),
        ("3.15.0-rc1", False),
        ("v3.15.0", False),
        ("refs/heads/main", False),
        ("", False),
    ],
)
def test_guard_accepts_only_a_sha_or_a_tag(ref: str, accepted: bool) -> None:
    """The guard exits 0 for a full SHA or a release tag and 1 otherwise."""
    result = subprocess.run(
        ["/bin/bash", "-euo", "pipefail", "-c", _guard(WORKFLOWS[0])],
        env={"PATH": "/usr/bin:/bin", "ref": ref},
        check=False,
        capture_output=True,
        text=True,
    )
    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    if not accepted:
        assert "CI-034" in result.stdout
