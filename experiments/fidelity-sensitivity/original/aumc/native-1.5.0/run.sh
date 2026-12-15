#!/usr/bin/env bash
set -euo pipefail

RUN=$(cd "$(dirname "$0")" && pwd)

W="$HOME/workspace/WeavEHR"
Y="$HOME/workspace/YAIB-cohorts-review-28"
P="$HOME/workspace/WeavEHR-Paper"
RAW="$HOME/physionet.org/files/aumcdb/1.5.0"

echo "========== WEAVEHR BUILD =========="
date

cd "$W"

/usr/bin/time -v \
    uv run --locked weavehr build \
    "$RUN/project" \
    "aumc/1.5.0=$RAW" \
    --config-root "$RUN/configs" \
    2>&1 | tee "$RUN/build.log"

echo "WEAVEHR_BUILD_COMPLETE"

echo "========== YAIB LOS =========="
date

cd "$Y/Python"

"$Y/.venv/bin/python" -u \
    "$RUN/run_los.py" "$RUN" \
    2>&1 | tee "$RUN/yaib.log"

test -f "$RUN/yaib-results/los/aumc/dyn.parquet"

echo "========== DYNAMIC FIDELITY =========="
date

export PYTHON="$Y/.venv/bin/python"
export THRESHOLD=1

bash "$P/experiments/fidelity/run_fidelity.sh" \
    "$HOME/output/yaib-cohorts-reference" \
    "$RUN/yaib-results" \
    "$RUN/metrics" \
    aumc \
    2>&1 | tee "$RUN/fidelity.log"

echo "AUMC_FIDELITY_COMPLETE"
date
