#!/usr/bin/env bash
set -euo pipefail

TEST=$(cd "$(dirname "$0")" && pwd)
AUMC=$(cat ~/.aumc-same-version-run)
REF=$(cat ~/.aumc-fix51-fresh-run)

Y="$HOME/workspace/YAIB-cohorts-review-28"
P="$HOME/workspace/WeavEHR-Paper"

cd "$Y/Python"

"$Y/.venv/bin/python" -u \
    "$TEST/test.py" "$AUMC" "$TEST"

export PYTHON="$Y/.venv/bin/python"
export THRESHOLD=1

bash "$P/experiments/fidelity/run_fidelity.sh" \
    "$REF/yaib-ricu" \
    "$TEST/yaib-results" \
    "$TEST/metrics" \
    aumc

echo "AUMC_RULES_SENSITIVITY_COMPLETE"
