#!/usr/bin/env bash
# Python gates of a repository of flat scripts (PDO-SCRIPTS-001). python-scripts.yml
# runs this file in the caller folder, and so can a local check (CI-008):
#
#   uv venv .gates && uv pip install --python .gates --require-hashes -r tools.txt
#   PATH="${PWD}/.gates/bin:${PATH}" DEVOPS=<pydevops checkout> \
#     bash <pydevops checkout>/scripts/python_scripts_gates.sh
#
# The tools come from PATH, and their configuration from the caller's pyproject.toml.
# Environment:
#   DEVOPS       pydevops checkout, for scripts_floors.py (required)
#   SCRIPTS      folder of the scripts (default scripts)
#   LINT_FOLDERS more folders for ruff and the format check, one per line
#   EXCLUDE      vendored module paths, one per line, left out of the docstring and
#                dead-code checks; coverage leaves them out through [tool.coverage.run]
#   PROFILE      Python profile thresholds (default docs/guardrails/python/profile.thresholds.yml)
#   RECORDED_MI  PATH=VALUE lines, a lower MI floor that a deviation records
#   BANDIT_REPORT  file for the bandit JSON report; empty writes none
#   DEVIATIONS   that record (default docs/guardrail-deviations.yml of the repository)
set -euo pipefail

: "${DEVOPS:?DEVOPS must name the pydevops checkout}"
scripts="${SCRIPTS:-scripts}"
scripts="${scripts#./}"
scripts="${scripts%/}"
profile="${PROFILE:-docs/guardrails/python/profile.thresholds.yml}"
if [ ! -d "${scripts}" ]; then
    echo "::error::CI-035: the scripts folder '${scripts}' does not exist"
    exit 1
fi
if [ ! -f "${profile}" ]; then
    echo "::error::CI-022: the profile '${profile}' does not exist"
    exit 1
fi
devops="$(cd -- "${DEVOPS}" && pwd)"
profile="$(cd -- "$(dirname -- "${profile}")" && pwd)/$(basename -- "${profile}")"

root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
deviations="${DEVIATIONS:-${root}/docs/guardrail-deviations.yml}"
case "${deviations}" in
/*) ;;
*) deviations="${PWD}/${deviations}" ;;
esac

work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

# Authored modules: every script and no test code (test_*.py, *_test.py, conftest.py), less
# the vendored ones.
printf '%s\n' "${EXCLUDE:-}" | sed -e '/^[[:space:]]*$/d' -e 's#^\./##' >"${work}/exclude"
bash "${devops}/scripts/authored_modules.sh" "${scripts}" "${work}/exclude" >"${work}/authored"
if [ ! -s "${work}/authored" ]; then
    echo "::error::CI-035: '${scripts}' has no authored module to check"
    exit 1
fi
floor="$(cd "${devops}" && python -c 'import sys
from pathlib import Path
from scripts.org_thresholds import require_python_floors
print(require_python_floors(Path(sys.argv[1]))["doc_coverage"])' "${profile}")"

lint=("${scripts}")
while IFS= read -r folder; do
    folder="${folder#./}"
    folder="${folder%/}"
    if [ -z "${folder}" ]; then
        continue
    fi
    if [ ! -d "${folder}" ]; then
        echo "::error::CI-035: the lint folder '${folder}' does not exist"
        exit 1
    fi
    lint+=("${folder}")
done <<<"${LINT_FOLDERS:-}"

echo "==> ruff (PY-QUAL-001, PY-DOC-002)"
ruff check "${lint[@]}"
ruff format --check "${lint[@]}"

echo "==> mypy (PY-RUN-005)"
mypy

echo "==> docstrings (PY-DOC-001, PY-DOC-002)"
xargs interrogate --quiet --fail-under "${floor}" <"${work}/authored"
xargs pydoclint --quiet <"${work}/authored"

echo "==> dead code and dependencies (PY-QUAL-003)"
xargs vulture --min-confidence 60 <"${work}/authored"
deptry "${scripts}"

echo "==> security lint (PY-SEC-002)"
if [ -n "${BANDIT_REPORT:-}" ]; then
    # The report holds every severity; the gate below decides.
    mkdir -p "$(dirname -- "${BANDIT_REPORT}")"
    bandit --quiet --recursive --exit-zero --format json --output "${BANDIT_REPORT}" "${scripts}"
fi
bandit --quiet --recursive -ll "${scripts}"

echo "==> tests, coverage and complexity of each module (PY-TEST-002, PY-CPLX-001, PY-CPLX-002)"
COVERAGE_FILE="${work}/coverage" python -m pytest -q -p no:cacheprovider \
    --cov --cov-branch --cov-report="json:${work}/coverage.json"
radon cc -j "${scripts}" >"${work}/cc.json"
radon mi -j "${scripts}" >"${work}/mi.json"
recorded=()
while IFS= read -r line; do
    if [ -n "${line}" ]; then
        recorded+=(--recorded-mi "${line}")
    fi
done <<<"${RECORDED_MI:-}"
(cd "${devops}" && python -m scripts.scripts_floors "${work}/coverage.json" \
    --cc "${work}/cc.json" --mi "${work}/mi.json" --profile "${profile}" \
    --authored "${work}/authored" --deviations "${deviations}" "${recorded[@]}")
echo "python scripts gates ok"
