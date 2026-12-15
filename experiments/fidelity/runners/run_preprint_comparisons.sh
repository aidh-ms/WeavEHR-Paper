#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
    echo "Usage: $0 RICU_REFERENCE AUMC_REFERENCE WEAVEHR_RUNS OUTPUT"
    exit 1
fi

RICU=$(realpath "$1")
AUMC_RICU=$(realpath "$2")
RUNS=$(realpath "$3")
OUT=$(realpath -m "$4")

FIDELITY=$(cd "$(dirname "$0")/.." && pwd)

export PYTHON="${PYTHON:-python3}"
export THRESHOLD=1
export MPLBACKEND="${MPLBACKEND:-Agg}"

# Use a new directory for each comparison run.
mkdir "$OUT"

compare() {
    bash "$FIDELITY/run_fidelity.sh" "$@"
}

compare "$RICU" \
    "$RUNS/mimic-iv/yaib-results" \
    "$OUT/mimic-iv" mimic-iv

compare "$RICU" \
    "$RUNS/eicu/yaib-results" \
    "$OUT/eicu" eicu-crd

compare "$RICU" \
    "$RUNS/hirid/yaib-results" \
    "$OUT/hirid" hirid

compare "$AUMC_RICU" \
    "$RUNS/aumc/yaib-results" \
    "$OUT/aumc" aumc

compare "$AUMC_RICU" \
    "$RUNS/aumc-1.0.2/yaib-results" \
    "$OUT/aumc-1.0.2" aumc

compare "$RUNS/aumc-1.0.2/yaib-results" \
    "$RUNS/aumc/yaib-results" \
    "$OUT/aumc-version-comparison" aumc

# Only include one comparison per database in the main paper table.
"$PYTHON" "$FIDELITY/report_fidelity.py" \
    --metrics \
        "$OUT/mimic-iv/fidelity_metrics.csv" \
        "$OUT/eicu/fidelity_metrics.csv" \
        "$OUT/hirid/fidelity_metrics.csv" \
        "$OUT/aumc/fidelity_metrics.csv" \
    --output "$OUT/concept_report.csv" \
    --threshold "$THRESHOLD"

"$PYTHON" "$FIDELITY/plot_fidelity.py" \
    --report "$OUT/concept_report.csv" \
    --output "$OUT/figures"

cat "$OUT/paper-summary.csv"
