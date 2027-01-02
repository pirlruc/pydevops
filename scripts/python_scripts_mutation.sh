#!/usr/bin/env bash
# Mutation score of a repository of flat scripts (PDO-SCRIPTS-001, PY-TEST-005).
# The scheduled mode of python-scripts.yml runs this file in the caller folder,
# with mutmut and pytest on PATH. It is not a pull-request gate.
#
# mutmut names a module after its path and drops only a leading src/. The tests
# import names relative to the scripts folder, so the authored modules are staged
# under src/ and the tests (test_*.py, *_test.py) and conftest.py under tests/,
# each at its path below the scripts folder, in a temporary folder.
# Environment:
#   DEVOPS            pydevops checkout, for mutmut_score_gate.py (required)
#   SCRIPTS           folder of the scripts (default scripts)
#   EXCLUDE           vendored module paths, one per line; not staged
#   MUTATION_EXCLUDE  module or test paths, one per line, that mutmut cannot run,
#                     such as a module that the tests load by its file path
#   ALSO_COPY         paths, one per line, that the tests read, copied unchanged
#   PROFILE           profile with mutation_score_min
#                     (default docs/guardrails/python/profile.thresholds.yml)
#   MUTMUT_STATS_OUT  where to keep mutmut-cicd-stats.json (default the caller folder)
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

work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT
mkdir "${work}/src" "${work}/tests"

lines() {
    printf '%s\n' "$1" | sed -e '/^[[:space:]]*$/d' -e 's#^\./##'
}
lines "${EXCLUDE:-}" >"${work}/skip"
lines "${MUTATION_EXCLUDE:-}" >>"${work}/skip"

find "${scripts}" -name '*.py' | sort | { grep -vxF -f "${work}/skip" || true; } >"${work}/staged"
while IFS= read -r path; do
    case "$(basename -- "${path}")" in
    test_*.py | *_test.py | conftest.py) tree=tests ;;
    *) tree=src ;;
    esac
    target="${work}/${tree}/${path#"${scripts}/"}"
    mkdir -p "$(dirname -- "${target}")"
    cp -- "${path}" "${target}"
done <"${work}/staged"
if [ -z "$(ls -A "${work}/src")" ] || [ -z "$(ls -A "${work}/tests")" ]; then
    echo "::error::CI-035: '${scripts}' has no module or no test to mutate"
    exit 1
fi

copies=""
while IFS= read -r path; do
    case "${path}" in
    /* | *..* | *'"'*)
        echo "::error::also_copy entries are relative paths inside the caller: '${path}'"
        exit 1
        ;;
    esac
    mkdir -p "${work}/$(dirname -- "${path}")"
    cp -R -- "${path}" "${work}/${path}"
    # mutmut 3.10.0 copies an also_copy file into mutants/ with shutil.copy2 and
    # does not make its folder, so the folder is made here (PDO-ALSOCOPY-001).
    # The fix is on mutmut's main branch and in no release yet (3.10.0 is the
    # latest on 2027-01-02); remove this once the caller locks a release with it.
    mkdir -p "${work}/mutants/$(dirname -- "${path}")"
    copies="${copies:+${copies}, }\"${path}\""
done < <(lines "${ALSO_COPY:-}")

cat >"${work}/pyproject.toml" <<TOML
[tool.mutmut]
source_paths = ["src"]
pytest_add_cli_args_test_selection = ["tests"]
also_copy = [${copies}]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
TOML

echo "==> mutmut on $(find "${work}/src" -name '*.py' | wc -l) modules (PY-TEST-005)"
(cd "${work}" && mutmut run >"${work}/mutmut.log" 2>&1) || {
    tail -n 40 "${work}/mutmut.log" >&2
    echo "::error::mutmut did not finish"
    exit 1
}
(cd "${work}" && mutmut export-cicd-stats)
cp "${work}/mutants/mutmut-cicd-stats.json" "${MUTMUT_STATS_OUT:-mutmut-cicd-stats.json}"
(cd "${devops}" && MUTMUT_PROFILE="${profile}" \
    MUTMUT_CICD_STATS="${work}/mutants/mutmut-cicd-stats.json" python -m scripts.mutmut_score_gate)
