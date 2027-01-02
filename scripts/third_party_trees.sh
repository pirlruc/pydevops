#!/usr/bin/env bash
# Print the folders of a project that hold no authored code of it, one per line,
# relative to the project folder given (default .). The static tools leave them
# out (PDO-BUG-02): the DevOps checkout, build output, installed dependencies,
# the guardrails pack, every virtual environment (pyvenv.cfg) and every nested
# git checkout, which an initialized submodule is. Vendored code that is none of
# these goes in the generated_paths input.
set -euo pipefail

cd "${1:-.}"
{
    for tree in .devops .venv .git .github build dist htmlcov node_modules docs/guardrails; do
        if [[ -d "${tree}" ]]; then
            printf '%s\n' "${tree}"
        fi
    done
    find . -mindepth 2 \
        \( -path ./.git -o -path ./.devops -o -path ./.venv -o -name node_modules \) -prune -o \
        \( -name .git -o -name pyvenv.cfg \) -printf '%h\n' -prune |
        sed 's#^\./##'
} | LC_ALL=C sort -u
