#!/usr/bin/env bash
set -euo pipefail

AUDIT=$(cd "$(dirname "$0")" && pwd)
EICU=$(dirname "$AUDIT")

export PYTHON="$HOME/workspace/YAIB-cohorts-review-28/.venv/bin/python"
export THRESHOLD=1

"$PYTHON" -u "$AUDIT/audit.py" "$EICU" "$AUDIT"

for V in A_assignment_only B_rules_only; do
    bash "$HOME/workspace/WeavEHR-Paper/experiments/fidelity/run_fidelity.sh" \
      "$HOME/output/yaib-cohorts-reference" \
      "$AUDIT/$V/yaib-results" \
      "$AUDIT/$V/metrics" \
      eicu-crd
done

echo "FINAL_AUDIT_COMPLETE"
