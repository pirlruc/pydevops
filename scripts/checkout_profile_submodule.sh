#!/usr/bin/env bash
# Check out the submodule that holds the caller's threshold profile
# (PDO-SCRIPTSFIT-001, PDO-MUTPROFILE-001). python-scripts.yml and
# python-mutation.yml run this file in the caller folder.
# Environment:
#   GUARDRAILS_TOKEN  read token of the submodule; empty does nothing
#   PROFILE           profile path, relative to the current folder (required)
# The token goes to git through its environment only: it is in no argument and
# in no configuration file.
set -euo pipefail

if [ -z "${GUARDRAILS_TOKEN:-}" ]; then
    exit 0
fi
: "${PROFILE:?PROFILE must name the threshold profile}"
root="$(git rev-parse --show-toplevel)"
profile="$(realpath -m --relative-to="${root}" -- "${PROFILE}")"

submodule=""
while read -r _ path; do
    case "${profile}" in
    "${path}"/*) submodule="${path}" ;;
    esac
done < <(git config --file "${root}/.gitmodules" --get-regexp '^submodule\..*\.path$' || true)
if [ -z "${submodule}" ]; then
    echo "::error::CI-022: a guardrails token was given, and '${profile}' is in no submodule"
    exit 1
fi

next="${GIT_CONFIG_COUNT:-0}"
basic="$(printf 'x-access-token:%s' "${GUARDRAILS_TOKEN}" | base64 | tr -d '\n')"
cd "${root}"
env "GIT_CONFIG_COUNT=$((next + 1))" \
    "GIT_CONFIG_KEY_${next}=http.https://github.com/.extraheader" \
    "GIT_CONFIG_VALUE_${next}=AUTHORIZATION: basic ${basic}" \
    git submodule update --init --depth 1 -- "${submodule}"
if [ ! -f "${profile}" ]; then
    echo "::error::CI-022: the profile '${profile}' is not in the submodule ${submodule}"
    exit 1
fi
