#!/bin/sh
# Local CI (CI-008). Runs the gates of devops-ci.yml on this machine before a
# push. run-ops-local.sh runs the commondevops jobs with the version that the
# workflow pins, and names each job that only GitHub can run.
#
# Usage: sh scripts/check-ci-local.sh
set -eu
cd "$(dirname "$0")/.."

echo "==> agent instructions"
uv run --no-project --python 3.13 --with pyyaml==6.0.3 python \
    .github/scaffold/scripts/render-agent-instructions.py --check --budget
echo "==> one commondevops pin (CI-034)"
if [ "$(grep -rhoE 'pirlruc/commondevops/[^@]+@[0-9a-f]{40}' .github/workflows | sed 's/.*@//' | sort -u | wc -l)" -ne 1 ]; then
    echo "error: the workflows pin more than one commondevops version" >&2
    exit 1
fi
echo "==> submodule pins (SC-DEP-004)"
sh scripts/check-submodule-pins.sh
echo "==> vendored thresholds"
bash scripts/check-threshold-drift.sh

echo "==> hash locks install whole (CI-039)"
# A lock that misses a transitive pin fails only here or on the next schedule.
# mutmut is in the mutation group of uv.lock, which uv sync installs.
venv="$(mktemp -d)"
uv venv -q --python 3.13 "${venv}"
for lock in .github/dependencies/dast-python/requirements.txt .github/dependencies/cyclonedx/requirements.txt; do
    uv pip install -q --dry-run --python "${venv}/bin/python" --require-hashes -r "${lock}"
done
rm -rf "${venv}"

echo "==> scripts package (pytest, pylint, interrogate)"
uv sync --quiet --locked
uv run pytest -q
uv run pylint scripts
FAIL_UNDER="$(PYTHONPATH=. uv run python -c 'from pathlib import Path; from scripts.org_thresholds import load_python_floors; print(int(load_python_floors(Path("."))["doc_coverage"]))')"
uv run interrogate scripts --fail-under "${FAIL_UNDER}" --quiet
# Same caps as the ci-scripts Radon steps: CC at the self-CI cap, MI above the floor.
PYTHONPATH=. uv run python - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

from scripts.org_thresholds import load_python_floors, self_ci_max_cyclomatic

floors = load_python_floors(Path('.'))
cc_limit = self_ci_max_cyclomatic(floors)
mi_floor = floors['min_maintainability_index']
root = 'scripts/quality_gates'


def radon(kind: str) -> dict:
    return json.loads(subprocess.check_output(['uv', 'run', 'radon', kind, '-j', root], text=True))


bad = [f'{path}:{block["name"]} CC {block["complexity"]}'
       for path, blocks in radon('cc').items() if isinstance(blocks, list)
       for block in blocks if isinstance(block, dict) and block.get('complexity', 0) > cc_limit]
bad += [f'{path} MI {row["mi"]:.2f}' for path, row in radon('mi').items() if row['mi'] <= mi_floor]
for line in bad:
    print(f'FAIL: {line} (CC <= {cc_limit}, MI > {mi_floor})', file=sys.stderr)
sys.exit(1 if bad else 0)
PY
uv run python scripts/export_quality_tools_requirements.py
git diff --exit-code -- .github/dependencies/quality-tools/requirements.txt
uv run python scripts/github_actions_pins.py --check

echo "==> fixture tests"
(cd fixtures/quality && uv run --quiet --locked pytest -q)

# ci-scripts and threshold-drift ran above; the local runner has no token for
# the private guardrails. smoke runs python-quality in the private ci-python
# image: run scripts/check-consumer-quality.sh fixtures/quality for it.
sh scripts/run-ops-local.sh .github/workflows/devops-ci.yml --skip ci-scripts smoke threshold-drift
