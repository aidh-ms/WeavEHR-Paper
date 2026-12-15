#!/usr/bin/env bash
set -euo pipefail

EICU=$(cd "$(dirname "$0")" && pwd)

W="$HOME/workspace/WeavEHR"
Y="$HOME/workspace/YAIB-cohorts-review-28"
P="$HOME/workspace/WeavEHR-Paper"

RAW="$HOME/physionet.org/files/eicu-crd/2.0"
RICU="$HOME/output/yaib-cohorts-reference"

trap 'echo "FAILED at line $LINENO"' ERR

echo "========== WEAVEHR BUILD =========="
date

cd "$W"

/usr/bin/time -v uv run --locked weavehr build \
  "$EICU/project" \
  "eicu-crd/2.0=$RAW" \
  --config-root "$EICU/configs" \
  2>&1 | tee "$EICU/build.log"

echo "WEAVEHR_BUILD_COMPLETE"

echo "========== YAIB LOS =========="
date

cd "$Y/Python"

"$Y/.venv/bin/python" -u \
  "$EICU/run_los.py" "$EICU" \
  2>&1 | tee "$EICU/yaib-los.log"

test -s "$EICU/yaib-results/los/eicu-crd/dyn.parquet"

echo "========== DYNAMIC FIDELITY =========="
date

export PYTHON="$Y/.venv/bin/python"
export THRESHOLD=1

bash "$P/experiments/fidelity/run_fidelity.sh" \
  "$RICU" \
  "$EICU/yaib-results" \
  "$EICU/metrics" \
  eicu-crd \
  2>&1 | tee "$EICU/fidelity.log"

echo "========== CONCEPT REPORT =========="

cat "$EICU/metrics/concept_report.csv"

echo "========== FLAGGED CONCEPTS =========="

awk -F, 'NR==1 || $NF!="PASS"' \
  "$EICU/metrics/concept_report.csv"

echo "========== TOTAL =========="

awk -F, 'NR>1 {print $NF}' \
  "$EICU/metrics/concept_report.csv" |
  sort | uniq -c

date
echo "EICU_FIDELITY_COMPLETE"
