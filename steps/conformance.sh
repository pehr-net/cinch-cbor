# testee.cinch, built by Stage 3, judged by RFC 8949's own examples and by cbor2 (port.json, step
# "conformance"; conformance/judge.py says what is asked of each input). The result is left in
# PORT_OUT for the driver to bring back, faults included. Arguments: the optimisation level (2)
# and how many inputs to generate (20000). The fetch step must have run on this machine.
set -eo pipefail
. .portkit/env.sh
RFC=$(upstream rfc8949)
wheels_venv
rm -f "$PROGRAMS/testee"
stage3 testee.cinch "${1:-2}" 2>&1 | tail -n 20
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
"$VENV/bin/python" -I conformance/judge.py write "$RFC" "$WORK/cases" "${2:-20000}"
"$PROGRAMS/testee" < "$WORK/cases" > "$WORK/answers"
"$VENV/bin/python" -I conformance/judge.py judge "$RFC" "$WORK/cases" "$WORK/answers" "$PORT_OUT/result.json"
