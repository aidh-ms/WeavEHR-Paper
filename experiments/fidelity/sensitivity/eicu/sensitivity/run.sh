#!/usr/bin/env bash
set -euo pipefail

TEST=$(cd "$(dirname "$0")" && pwd)
EICU=$(dirname "$TEST")

export PYTHON="$HOME/workspace/YAIB-cohorts-review-28/.venv/bin/python"
export THRESHOLD=1

"$PYTHON" -u "$TEST/test_fidelity.py" "$EICU" "$TEST"

bash "$HOME/workspace/WeavEHR-Paper/experiments/fidelity/run_fidelity.sh" \
  "$HOME/output/yaib-cohorts-reference" \
  "$TEST/yaib-results" \
  "$TEST/metrics" \
  eicu-crd

echo "SENSITIVITY_FIDELITY_COMPLETE"
