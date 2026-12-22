#!/usr/bin/env bash
# Print the authored modules of a scripts folder, one path per line (PDO-SCRIPTS-001).
# A module is authored when it is not test code (test_*.py, *_test.py, conftest.py:
# pytest fixtures are used by name, so vulture would flag them) and not vendored.
#   usage: authored_modules.sh SCRIPTS_DIR [EXCLUDE_FILE]
# EXCLUDE_FILE holds one vendored path per line.
set -euo pipefail

scripts="${1:?usage: authored_modules.sh SCRIPTS_DIR [EXCLUDE_FILE]}"
exclude="${2:-/dev/null}"
find "${scripts}" -name '*.py' ! -name 'test_*.py' ! -name '*_test.py' ! -name 'conftest.py' | sort |
    { grep -vxF -f "${exclude}" || true; }
