# The test suite, built by Stage 3 and run (port.json, step "test"). First argument: the
# optimisation level, 2 by default; a second names another entry file to build and run instead,
# such as proofs/parser-check.cinch.
set -eo pipefail
. .portkit/env.sh
stage3 "${2:-main.cinch}" "${1:-2}" --run 2>&1 | tail -n 60
