#!/bin/sh
# Fail if vendored Python / CI / supply-chain thresholds drift from the
# pinned guardrails submodule. POSIX sh (CI-022 / CI-035).
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Every line of the profile without its comment and without blank lines, so a
# block list and a nested value count. A '#' starts a comment only at the start of
# a line or after a space, and never inside a quoted value. A quote opens a value
# only after a space, '[', '{' or ',', so an apostrophe in a word does not.
extract() {
    awk '
    {
        quote = ""
        out = $0
        for (i = 1; i <= length($0); i++) {
            c = substr($0, i, 1)
            prev = i > 1 ? substr($0, i - 1, 1) : " "
            if (quote != "") {
                if (c == quote) quote = ""
            } else if ((c == "\"" || c == sq) && index(" \t[{,", prev)) {
                quote = c
            } else if (c == "#" && (prev == " " || prev == "\t")) {
                out = substr($0, 1, i - 1)
                break
            }
        }
        sub(/[ \t\r]+$/, "", out)
        if (out != "") print out
    }' sq="'" "$1"
}

check_pair() {
    vended="$1"
    upstream="$2"
    label="$3"
    if [ ! -f "${vended}" ]; then
        echo "error: missing ${vended}" >&2
        return 1
    fi
    if [ ! -f "${upstream}" ]; then
        echo "error: guardrails submodule missing at ${upstream} (CI-022 / CI-035)" >&2
        return 1
    fi
    tmp_u="$(mktemp)"
    tmp_v="$(mktemp)"
    extract "${upstream}" >"${tmp_u}"
    extract "${vended}" >"${tmp_v}"
    if ! diff -u "${tmp_u}" "${tmp_v}"; then
        rm -f "${tmp_u}" "${tmp_v}"
        echo "error: ${label} drifted from ${upstream}" >&2
        return 1
    fi
    rm -f "${tmp_u}" "${tmp_v}"
    echo "Thresholds in sync: ${label}"
}

check_pair \
    "${ROOT}/scripts/python.profile.thresholds.yml" \
    "${ROOT}/docs/guardrails/python/profile.thresholds.yml" \
    "scripts/python.profile.thresholds.yml"
check_pair \
    "${ROOT}/scripts/ci.profile.thresholds.yml" \
    "${ROOT}/docs/guardrails/ci/profile.thresholds.yml" \
    "scripts/ci.profile.thresholds.yml"
check_pair \
    "${ROOT}/scripts/supply-chain.profile.thresholds.yml" \
    "${ROOT}/docs/guardrails/supply-chain/profile.thresholds.yml" \
    "scripts/supply-chain.profile.thresholds.yml"
