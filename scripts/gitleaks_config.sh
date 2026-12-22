#!/usr/bin/env bash
# Print the Gitleaks settings file for a scan of the repository root
# (PDO-SECRETS-001). A .gitleaks.toml in the project's working directory wins,
# then the one in the repository root. With neither, print nothing: Gitleaks
# uses its built-in rules. The choice is logged on stderr. No symbolic link
# from the working directory to the root file is needed.
# Usage: gitleaks_config.sh <repository root> [working directory]
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
    echo "usage: $0 <repository root> [working directory]" >&2
    exit 2
fi
root="$1"
workdir="${2:-.}"

case "/${workdir}/" in
*/../*)
    echo "gitleaks settings: working directory '${workdir}' leaves the repository" >&2
    exit 2
    ;;
esac
if [[ "${workdir}" == /* ]]; then
    echo "gitleaks settings: working directory '${workdir}' must be relative" >&2
    exit 2
fi

for candidate in "${root}/${workdir}/.gitleaks.toml" "${root}/.gitleaks.toml"; do
    if [[ -f "${candidate}" ]]; then
        echo "gitleaks settings: ${candidate}" >&2
        printf '%s\n' "${candidate}"
        exit 0
    fi
done
echo "gitleaks settings: built-in rules (no .gitleaks.toml in '${workdir}' or the repository root)" >&2
