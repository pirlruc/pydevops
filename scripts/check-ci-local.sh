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

echo "==> scripts package (pytest, coverage per module, ruff format, mypy, pylint, interrogate)"
uv sync --quiet --locked
cov="$(mktemp -d)"
uv run pytest -q --cov-report=json:"${cov}/coverage.json"
# Each authored module meets the statement and branch floors, not only the total.
{
    bash scripts/authored_modules.sh scripts scripts/vendored_modules.txt
    bash scripts/authored_modules.sh src scripts/vendored_modules.txt
} >"${cov}/authored.txt"
uv run python -m scripts.coverage_modules "${cov}/coverage.json" \
    --profile scripts/python.profile.thresholds.yml --authored "${cov}/authored.txt"
rm -rf "${cov}"
uv run ruff format --check scripts src tests --exclude "$(paste -sd, scripts/vendored_modules.txt)"
uv run mypy
uv run pylint scripts
FAIL_UNDER="$(PYTHONPATH=. uv run python -c 'from pathlib import Path; from scripts.org_thresholds import load_python_floors; print(int(load_python_floors(Path("."))["doc_coverage"]))')"
uv run interrogate scripts --fail-under "${FAIL_UNDER}" --quiet
# Same check as the ci-scripts Radon steps: every authored module, CC and MI floors.
uv run python -m scripts.radon_authored all
uv run python scripts/export_quality_tools_requirements.py
git diff --exit-code -- .github/dependencies/quality-tools/requirements.txt
uv run python -m scripts.github_actions_pins --check

echo "==> fixture tests"
(cd fixtures/quality && uv run --quiet --locked pytest -q)
# The database fixture needs its Compose file, as in python-mutation.yml.
(
    cd fixtures/database
    trap 'docker compose down --volumes' EXIT
    docker compose up --wait --detach
    uv run --quiet --locked pytest -q
)

# ci-scripts and threshold-drift ran above; the local runner has no token for
# the private guardrails. smoke runs python-quality in the private ci-python
# image: run scripts/check-consumer-quality.sh fixtures/quality for it.
sh scripts/run-ops-local.sh .github/workflows/devops-ci.yml --skip ci-scripts smoke threshold-drift
