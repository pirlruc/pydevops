#!/usr/bin/env bash
# Run quality tools against the app checkout; write artifacts under QUALITY_OUTPUT_DIR.
# QUALITY_PHASES: static, security, test, or "all" (default) for everything.
# List inputs split on commas, spaces, and line breaks alike (PDO-LISTALL-001).
set -euo pipefail

# split_list VALUE: print each entry of VALUE on its own line. A here-string
# read stops at the first line break, so it cannot read a list (CI-035).
split_list() {
    printf '%s\n' "$1" | tr ', \t\r' '[\n*4]' | sed '/^$/d'
}

# Helpers next to this script, resolved before the cd below.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${APP_DIR:-.}"
DEVOPS_DIR="${DEVOPS_DIR:-.devops}"
cd "$APP_DIR"
# The image PATH does not include the DevOps or app virtualenvs. Radon, grype,
# and mypy are installed there by uv sync.
if [[ -d "${DEVOPS_DIR}/.venv/bin" ]]; then
    PATH="${DEVOPS_DIR}/.venv/bin:${PATH}"
fi
if [[ -d .venv/bin ]]; then
    PATH=".venv/bin:${PATH}"
fi
export PATH
OUT="${QUALITY_OUTPUT_DIR:-quality-output}"
# Resolve relative output dir against the app root (after cd) so writes match mkdir.
if [[ "$OUT" != /* ]]; then
    OUT="$(pwd)/$OUT"
fi
mkdir -p "$OUT"

# High strictness: omit artifact files when a required tool is missing so gates fail closed.
# Low/Medium: some missing CLIs still write minimal placeholders ({}, [], etc.) so downstream
# parsers get valid JSON; security tools (bandit, pip-audit, grype, syft, jscpd without npx)
# omit files instead of success-shaped payloads. High also omits pydoclint.txt when pydoclint is
# missing (required in HIGH_REQUIRED_FILES). See each section below.
_high=0
case "$(echo "${STRICTNESS_LEVEL:-Medium}" | tr '[:upper:]' '[:lower:]')" in
high) _high=1 ;;
esac

# When the DevOps repo is checked out into .devops/, exclude it from app scans
# Match .devops anywhere. A leading ^ misses the absolute path pylint records.
IGNORE_PYLINT="${IGNORE_PYLINT:-\\.devops}"
# scripts/** is the top-level tooling directory. A package named scripts is scanned.
RUFF_EXCL="${RUFF_EXCLUDE:-.devops,.git,.venv,__pycache__,htmlcov,dist,build,scripts/**,.github}"
PYTEST_IGNORE="${PYTEST_IGNORE:-.devops}"
mapfile -t RUFF_EXCL_ITEMS < <(split_list "$RUFF_EXCL")
RUFF_EXCLUDE_ARGS=()
for _pat in "${RUFF_EXCL_ITEMS[@]}"; do
    RUFF_EXCLUDE_ARGS+=(--exclude "$_pat")
done

# GENERATED_PATHS is comma-separated, relative to the app root. Those trees
# are generated. Hand-written code is not a generated path.
GEN_PATHS=()
GEN_RE=""
GEN_RADON=""
if [[ -n "${GENERATED_PATHS:-}" ]]; then
    mapfile -t _gen_items < <(split_list "${GENERATED_PATHS}")
    for _gen in "${_gen_items[@]}"; do
        _gen="${_gen#"${_gen%%[![:space:]]*}"}"
        _gen="${_gen%"${_gen##*[![:space:]]}"}"
        _gen="${_gen#./}"
        _gen="${_gen%/}"
        if [[ -z "${_gen}" ]]; then
            continue
        fi
        case "${_gen}" in
        /* | *..* | *,*)
            echo "generated path must be a relative path: ${_gen}" >&2
            exit 1
            ;;
        esac
        GEN_PATHS+=("${_gen}")
        # shellcheck disable=SC2016
        _esc="$(printf '%s' "${_gen}" | sed -e 's/[.[\*^$()+?{|\\]/\\&/g')"
        if [[ -n "${GEN_RE}" ]]; then
            GEN_RE="${GEN_RE}|"
        fi
        GEN_RE="${GEN_RE}^(\\./)?${_esc}(/|$)"
        if [[ -n "${GEN_RADON}" ]]; then
            GEN_RADON="${GEN_RADON},"
        fi
        GEN_RADON="${GEN_RADON}${_gen}/*"
        RUFF_EXCLUDE_ARGS+=(--exclude "${_gen}")
    done
fi
# Dependencies, build output, submodules and virtual environments are not the
# caller's code. Every static tool leaves them out (PDO-BUG-02).
TREES_TXT="$(bash "${SCRIPT_DIR}/third_party_trees.sh" .)"
TREES=()
if [[ -n "${TREES_TXT}" ]]; then
    mapfile -t TREES <<<"${TREES_TXT}"
fi
TREE_RE=""
for _tree in "${TREES[@]}"; do
    # Escape what a regular expression reads. A $ closes the class, so the
    # pattern holds nothing that looks like an expansion.
    _esc="$(printf '%s' "${_tree}" | sed -e 's/[.[\*^()+?{|$]/\\&/g')"
    TREE_RE="${TREE_RE:+${TREE_RE}|}^(\./)?${_esc}(/|$)"
    RUFF_EXCLUDE_ARGS+=(--exclude "${_tree}")
done
ROOT_SCRIPTS_RE='^(\./)?scripts(/|$)'
IGNORE_PATHS="${IGNORE_PYLINT}|${ROOT_SCRIPTS_RE}"
if [[ -n "${GEN_RE}" ]]; then
    IGNORE_PATHS="${IGNORE_PATHS}|${GEN_RE}"
fi
if [[ -n "${TREE_RE}" ]]; then
    IGNORE_PATHS="${IGNORE_PATHS}|${TREE_RE}"
fi
RADON_EXCLUDE=".venv,scripts/*"
if [[ -n "${GEN_RADON}" ]]; then
    RADON_EXCLUDE="${RADON_EXCLUDE},${GEN_RADON}"
fi
for _tree in "${TREES[@]}"; do
    RADON_EXCLUDE="${RADON_EXCLUDE},${_tree}/*,./${_tree}/*"
done

QUALITY_PHASES_RAW="${QUALITY_PHASES:-all}"
mapfile -t _parts < <(split_list "${QUALITY_PHASES_RAW}" | tr '[:upper:]' '[:lower:]')

want_static=0
want_security=0
want_test=0
if [[ "${#_parts[@]}" -eq 0 ]]; then
    _parts=(all)
fi
for p in "${_parts[@]}"; do
    case "${p}" in
    all)
        want_static=1
        want_security=1
        want_test=1
        ;;
    static) want_static=1 ;;
    security) want_security=1 ;;
    test) want_test=1 ;;
    *)
        echo "unknown quality phase: ${p}" >&2
        exit 1
        ;;
    esac
done

if [[ "${want_static}" == "1" ]]; then
    # CLOC (SLOC / comment lines for metrics)
    if command -v cloc >/dev/null 2>&1; then
        cloc_args=(--json --out="$OUT/cloc.json" --include-lang=Python "--exclude-dir=.devops,.git,.venv,dist,build,htmlcov")
        if [[ -n "${TREE_RE}" ]]; then
            cloc_args+=(--fullpath "--not-match-d=${TREE_RE}")
        fi
        cloc . "${cloc_args[@]}" || true
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/cloc.json"
        else
            echo '{}' >"$OUT/cloc.json"
        fi
    fi

    # Ruff (optional; workflow may run Ruff with QaaS docstring config and set SKIP_RUFF_IN_BUNDLE=1)
    if [[ "${SKIP_RUFF_IN_BUNDLE:-0}" == "1" ]]; then
        :
    elif command -v ruff >/dev/null 2>&1; then
        ruff check . "${RUFF_EXCLUDE_ARGS[@]}" --output-format=json >"$OUT/ruff.json" 2>"$OUT/ruff.stderr" || true
        _fmt=0
        ruff format --check . "${RUFF_EXCLUDE_ARGS[@]}" >"$OUT/ruff_format.txt" 2>&1 || _fmt=$?
        echo "${_fmt}" >"$OUT/ruff_format.exit"
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/ruff.json" "$OUT/ruff_format.txt" "$OUT/ruff_format.exit"
        else
            echo '[]' >"$OUT/ruff.json"
            : >"$OUT/ruff_format.txt"
            echo 0 >"$OUT/ruff_format.exit"
        fi
    fi

    # Pylint (JSON + score line for quality_gates)
    echo "quality: pylint"
    if command -v pylint >/dev/null 2>&1; then
        # src/ and tests/ go on PYTHONPATH, as pytest puts them on sys.path, so
        # `import conftest` in a test is not an import-error that inflates the
        # issues-per-KLoC gate (PDO-LINT-001). An inherited PYTHONPATH is kept.
        pylint_pythonpath="${PYTHONPATH:-}"
        for _dir in tests src; do
            if [[ -d "$_dir" ]]; then
                pylint_pythonpath="${_dir}${pylint_pythonpath:+:${pylint_pythonpath}}"
            fi
        done
        # --ignore matches a directory name anywhere. Top-level scripts/ is a
        # path regex so a package named scripts is still scanned.
        PYTHONPATH="${pylint_pythonpath}" pylint . --ignore=".devops,build,.gradle,.venv,.github" --ignore-paths="$IGNORE_PATHS" --output-format=json --exit-zero >"$OUT/pylint.json" 2>"$OUT/pylint.stderr" || true
        PYTHONPATH="${pylint_pythonpath}" pylint . --ignore=".devops,build,.gradle,.venv,.github" --ignore-paths="$IGNORE_PATHS" --exit-zero 2>&1 | tee "$OUT/pylint_full.txt" >/dev/null || true
        if grep -oE 'rated at [0-9.]+/10' "$OUT/pylint_full.txt" | tail -1 >"$OUT/pylint_score.txt" 2>/dev/null; then
            :
        else
            echo "rated at 0/10" >"$OUT/pylint_score.txt"
        fi
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/pylint.json" "$OUT/pylint_score.txt"
        else
            echo '[]' >"$OUT/pylint.json"
            echo "rated at 0/10" >"$OUT/pylint_score.txt"
        fi
    fi

    if command -v pylint-json2html >/dev/null 2>&1 && [[ -s "$OUT/pylint.json" ]]; then
        pylint-json2html -f "$OUT/pylint.json" -o "$OUT/pylint_report.html" 2>/dev/null || true
    fi

    # Mypy is blocking (PDO-STRICT-001). MYPY_STRICT=1 adds --strict.
    # PACKAGE_MODE=scripts has nothing to typecheck as a package (PDO-PYPROJECT-001).
    mypy_rc=0
    if [[ "${PACKAGE_MODE:-app}" == "scripts" ]]; then
        echo "PACKAGE_MODE=scripts; skipping mypy" >"$OUT/mypy.txt"
    elif command -v mypy >/dev/null 2>&1; then
        mkdir -p "$OUT/mypy-reports/lineprecision" "$OUT/mypy-reports/anyexprs"
        mypy_exclude='(\.devops|\.venv)'
        if [[ -n "${GEN_RE}" ]]; then
            mypy_exclude="${mypy_exclude}|${GEN_RE}"
        fi
        if [[ -n "${TREE_RE}" ]]; then
            mypy_exclude="${mypy_exclude}|${TREE_RE}"
        fi
        mypy_args=(. --exclude "${mypy_exclude}" --show-error-codes
            --lineprecision-report "$OUT/mypy-reports/lineprecision"
            --any-exprs-report "$OUT/mypy-reports/anyexprs")
        if [[ "${MYPY_STRICT:-0}" == "1" ]]; then
            mypy_args+=(--strict)
        fi
        mypy "${mypy_args[@]}" >"$OUT/mypy.txt" 2>&1 || mypy_rc=$?
    else
        echo "mypy not installed" >"$OUT/mypy.txt"
        if [[ "${_high}" == "1" ]]; then
            rm -rf "$OUT/mypy-reports"
        fi
    fi

    # pydoclint
    echo "quality: pydoclint"
    if command -v pydoclint >/dev/null 2>&1; then
        pydoc_exclude='\.venv'
        if [[ -n "${GEN_RE}" ]]; then
            pydoc_exclude="${pydoc_exclude}|${GEN_RE}"
        fi
        if [[ -n "${TREE_RE}" ]]; then
            pydoc_exclude="${pydoc_exclude}|${TREE_RE}"
        fi
        # shellcheck disable=SC2086
        pydoclint . --exclude "${pydoc_exclude}" ${PYDOCLINT_FLAGS:-} >"$OUT/pydoclint.txt" 2>&1 || true
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/pydoclint.txt"
        else
            echo "pydoclint not installed" >"$OUT/pydoclint.txt"
        fi
    fi

    # Interrogate (docstring coverage)
    echo "quality: interrogate"
    if command -v interrogate >/dev/null 2>&1; then
        interrogate_cmd=(interrogate . -vv)
        for _gen in "${TREES[@]}" "${GEN_PATHS[@]}"; do
            interrogate_cmd+=(-e "${_gen}")
        done
        "${interrogate_cmd[@]}" >"$OUT/interrogate.txt" 2>&1 || true
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/interrogate.txt"
        else
            echo "interrogate not installed" >"$OUT/interrogate.txt"
        fi
    fi

    # jscpd. Prefer the image binary. npx can sit on the network with no log.
    echo "quality: jscpd"
    # One --ignore: a repeated flag keeps only its last value (PDO-BUG-02).
    jscpd_ignore="**/.devops/**,**/.github/scaffold/**"
    for _tree in "${TREES[@]}" "${GEN_PATHS[@]}"; do
        jscpd_ignore="${jscpd_ignore},${_tree}/**,${PWD}/${_tree}/**"
    done
    if command -v jscpd >/dev/null 2>&1; then
        jscpd . --reporters json --output "$OUT" --format python \
            --ignore "${jscpd_ignore}" \
            --min-lines 5 --min-tokens 50 2>"$OUT/jscpd.stderr" || true
    elif command -v npx >/dev/null 2>&1; then
        JSCPD_PREFIX="${DEVOPS_DIR}/.github/dependencies/jscpd"
        if [[ -f "${JSCPD_PREFIX}/package.json" ]]; then
            JSCPD_VER=$(
                python3 -c "import json, re, sys; v=json.load(open(sys.argv[1]))['dependencies']['jscpd']; m=re.search(r'(\d+\.\d+\.\d+)', str(v)); print(m.group(1) if m else str(v).strip())" "${JSCPD_PREFIX}/package.json" 2>/dev/null || true
            )
            [[ -z "${JSCPD_VER}" ]] && JSCPD_VER="5.3.2"
            npx --yes "jscpd@${JSCPD_VER}" . --reporters json --output "$OUT" --format python --ignore "${jscpd_ignore}" --min-lines 5 --min-tokens 50 2>"$OUT/jscpd.stderr" || true
        else
            npx --yes jscpd@5.3.2 . --reporters json --output "$OUT" --format python --ignore "${jscpd_ignore}" --min-lines 5 --min-tokens 50 2>"$OUT/jscpd.stderr" || true
        fi
        if [[ -f "$OUT/jscpd-report.json" ]]; then
            :
        elif [[ -f jscpd-report.json ]]; then
            mv jscpd-report.json "$OUT/" 2>/dev/null || true
        fi
        if [[ ! -f "$OUT/jscpd-report.json" ]]; then
            echo "jscpd did not produce ${OUT}/jscpd-report.json (see ${OUT}/jscpd.stderr)" >&2
        fi
    else
        rm -f "$OUT/jscpd-report.json"
    fi

    # Radon
    echo "quality: radon"
    if command -v radon >/dev/null 2>&1; then
        # -i replaces the default hidden-directory ignore, so .* stays listed.
        # scripts/* is the top-level directory. A package named scripts is scanned.
        radon cc -j . -i '.*' --exclude "${RADON_EXCLUDE}" >"$OUT/radon_cc.json" 2>"$OUT/radon_cc.stderr" || true
        radon mi -j . -i '.*' --exclude "${RADON_EXCLUDE}" >"$OUT/radon_mi.json" 2>"$OUT/radon_mi.stderr" || true
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/radon_cc.json" "$OUT/radon_mi.json"
        else
            echo '{}' >"$OUT/radon_cc.json"
            echo '{}' >"$OUT/radon_mi.json"
        fi
    fi
fi

run_consumer_pip_audit() {
    if [[ -f uv.lock ]]; then
        uv export --frozen --format requirements-txt --no-emit-project >"$OUT/audit-requirements.txt"
        pip-audit --disable-pip --require-hashes -r "$OUT/audit-requirements.txt" \
            --format json --output "$OUT/pip_audit.json" \
            >"$OUT/pip_audit.stdout" 2>"$OUT/pip_audit.stderr" || true
        return 0
    fi
    shopt -s nullglob
    local reqs=(requirements*.txt)
    shopt -u nullglob
    if [[ ${#reqs[@]} -gt 0 ]]; then
        local args=()
        local req
        for req in "${reqs[@]}"; do
            args+=(-r "$req")
        done
        pip-audit "${args[@]}" --format json --output "$OUT/pip_audit.json" \
            >"$OUT/pip_audit.stdout" 2>"$OUT/pip_audit.stderr" || true
        return 0
    fi
    pip-audit --format json --output "$OUT/pip_audit.json" \
        >"$OUT/pip_audit.stdout" 2>"$OUT/pip_audit.stderr" || true
}

if [[ "${want_security}" == "1" ]]; then
    # Dependency health: uv lockfile consistency (with deptry below for unused/missing deps)
    if command -v uv >/dev/null 2>&1 && [[ -f pyproject.toml ]]; then
        if [[ -f uv.lock ]]; then
            (uv lock --check >"$OUT/uv_lock_check.txt" 2>&1) || true
        else
            echo "No uv.lock in app root; skipped uv lock --check" >"$OUT/uv_lock_check.txt"
        fi
    else
        echo "uv or pyproject.toml missing; skipped uv lock --check" >"$OUT/uv_lock_check.txt"
    fi

    # Bandit. A [tool.bandit] table is the consumer's exclude list. Without
    # -c, bandit scans tests and the gate counts assert_used.
    if command -v bandit >/dev/null 2>&1; then
        bandit_config=()
        if [[ -f pyproject.toml ]] && grep -q '^\[tool\.bandit\]' pyproject.toml; then
            bandit_config=(-c pyproject.toml)
        fi
        # site-packages are not the caller's code. Scaffold copies are not either.
        bandit_skip="./.devops,./.venv,./.github/scaffold"
        for _gen in "${TREES[@]}" "${GEN_PATHS[@]}"; do
            bandit_skip="${bandit_skip},./${_gen}"
        done
        bandit -q "${bandit_config[@]}" -r . -x "${bandit_skip}" \
            -f json -o "$OUT/bandit.json" 2>"$OUT/bandit.stderr" || true
    else
        rm -f "$OUT/bandit.json"
    fi

    # deptry. With VULTURE_DEPTRY_GATE the JSON report is gated (PY-QUAL-003).
    # Without the tool the JSON is not written, so the gate fails closed.
    rm -f "$OUT/deptry.json"
    if [[ "${QUALITY_UV_WORKSPACE:-false}" == "true" ]]; then
        # A workspace root has no one dependency list, so each member is checked.
        python3 "${SCRIPT_DIR}/workspace_deptry.py" --output "$OUT/deptry.json" >"$OUT/deptry.txt" 2>&1 || true
    elif command -v deptry >/dev/null 2>&1; then
        deptry_args=(. --json-output "$OUT/deptry.json")
        if [[ -n "${TREE_RE}" ]]; then
            deptry_args+=(--extend-exclude "${TREE_RE}")
        fi
        deptry "${deptry_args[@]}" >"$OUT/deptry.txt" 2>&1 || true
    else
        echo "deptry not installed" >"$OUT/deptry.txt"
    fi

    # vulture. [tool.vulture] in the caller's pyproject.toml sets the
    # confidence, the paths, and an allow list. Exit 3 means dead code found.
    rm -f "$OUT/vulture.txt" "$OUT/vulture.exit"
    if [[ "${VULTURE_DEPTRY_GATE:-false}" == "true" ]] && command -v vulture >/dev/null 2>&1; then
        vulture_exclude=".devops,.venv,.github,build,dist"
        for _gen in "${GEN_PATHS[@]}"; do
            vulture_exclude="${vulture_exclude},${_gen}"
        done
        # vulture matches absolute paths.
        for _tree in "${TREES[@]}"; do
            vulture_exclude="${vulture_exclude},${PWD}/${_tree}/*"
        done
        vulture_rc=0
        vulture . --exclude "${vulture_exclude}" >"$OUT/vulture.txt" 2>&1 || vulture_rc=$?
        echo "${vulture_rc}" >"$OUT/vulture.exit"
    fi

    # pip-audit. A lockfile is the consumer. The tool environment is the fallback.
    if command -v pip-audit >/dev/null 2>&1; then
        run_consumer_pip_audit
    else
        rm -f "$OUT/pip_audit.json"
    fi

    # Syft SBOMs
    if command -v syft >/dev/null 2>&1; then
        syft scan dir:. -o cyclonedx-json="$OUT/sbom-cdx.json" 2>"$OUT/syft.stderr" || true
        syft scan dir:. -o spdx-json="$OUT/sbom-spdx.json" 2>>"$OUT/syft.stderr" || true
    else
        rm -f "$OUT/sbom-cdx.json" "$OUT/sbom-spdx.json"
    fi

    # Grype (SBOM)
    if command -v grype >/dev/null 2>&1 && [[ -f "$OUT/sbom-cdx.json" ]]; then
        grype "sbom:$OUT/sbom-cdx.json" -o json >"$OUT/grype.json" 2>"$OUT/grype.stderr" || true
    else
        rm -f "$OUT/grype.json"
    fi
fi

if [[ "${want_test}" == "1" && "${PACKAGE_MODE:-app}" == "scripts" ]]; then
    echo "PACKAGE_MODE=scripts; skipping pytest and coverage" >"$OUT/pytest.txt"
elif [[ "${want_test}" == "1" ]]; then
    # Pytest + coverage (expects deps installed in app venv)
    if [[ -x .venv/bin/pytest ]]; then
        pytest_bin=(.venv/bin/pytest)
    elif command -v pytest >/dev/null 2>&1; then
        pytest_bin=(pytest)
    else
        pytest_bin=()
    fi
    # coverage.py lists unimported files only below a package directory, and
    # src/ has none. Measuring src makes a module no test imports count as
    # missed instead of vanishing from the report (PDO-COVSRC-001, CI-035).
    cov_source=.
    if [[ -d src ]]; then
        cov_source=src
    fi
    # A Hypothesis profile must exist in tests/conftest.py and set
    # derandomize, or the gate fails (PY-TEST-004). The check runs with the
    # caller's Python, next to pytest.
    hypothesis_args=()
    rm -f "$OUT/hypothesis_profile.txt" "$OUT/hypothesis_profile.stderr"
    if [[ -n "${HYPOTHESIS_PROFILE:-}" && ${#pytest_bin[@]} -gt 0 ]]; then
        hypothesis_python="$(dirname "$(command -v "${pytest_bin[0]}")")/python"
        if [[ ! -x "${hypothesis_python}" ]]; then
            hypothesis_python=python3
        fi
        "${hypothesis_python}" "${SCRIPT_DIR}/hypothesis_profile_check.py" "${HYPOTHESIS_PROFILE}" tests \
            >"$OUT/hypothesis_profile.txt" 2>"$OUT/hypothesis_profile.stderr" || true
        hypothesis_args=(--hypothesis-profile="${HYPOTHESIS_PROFILE}")
    fi
    if [[ ${#pytest_bin[@]} -gt 0 ]]; then
        _py_rc=0
        "${pytest_bin[@]}" \
            "${hypothesis_args[@]}" \
            --ignore="$PYTEST_IGNORE" \
            --cov="${cov_source}" \
            --cov-branch \
            --cov-report=term-missing \
            --cov-report=html:"$OUT/htmlcov" \
            --cov-report=json:"$OUT/coverage.json" \
            -q \
            >"$OUT/pytest.txt" 2>&1 || _py_rc=$?
        printf "%s\n" "$_py_rc" >"$OUT/pytest_exit_code.txt"
    else
        if [[ "${_high}" == "1" ]]; then
            rm -f "$OUT/coverage.json" "$OUT/pytest.txt" "$OUT/pytest_exit_code.txt"
        else
            echo '{"totals":{"percent_covered":0,"percent_branches_covered":0}}' >"$OUT/coverage.json"
            echo "pytest not installed" >"$OUT/pytest.txt"
        fi
    fi
fi

if [[ "${mypy_rc:-0}" != 0 ]]; then
    echo "mypy failed with status ${mypy_rc}" >&2
    exit "${mypy_rc}"
fi

echo "ci_run_quality.sh finished (phases=${QUALITY_PHASES_RAW}); outputs in $OUT"
