#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 7 ]]; then
    echo "Usage: $0 WEAVEHR YAIB DATASET VERSION RAW_DATA CONFIG_ROOT OUTPUT"
    exit 1
fi

W=$(realpath "$1")
Y=$(realpath "$2")
DATASET="$3"
VERSION="$4"
RAW=$(realpath "$5")
CONFIG=$(realpath "$6")
OUT=$(realpath -m "$7")

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

FIDELITY=$(cd "$SCRIPT_DIR/../.." && pwd)

test "$(git -C "$W" rev-parse HEAD)" = "$(cat "$FIDELITY/provenance/weavehr-commit.txt")"
test "$(git -C "$Y" rev-parse HEAD)" = "$(cat "$FIDELITY/provenance/yaib-commit.txt")"

test -d "$RAW"
test -d "$CONFIG"
test -x "$Y/.venv/bin/python"

# Never overwrite an existing experiment.
mkdir "$OUT"

cd "$W"
uv run --locked weavehr build \
    "$OUT/project" \
    "$DATASET/$VERSION=$RAW" \
    --config-root "$CONFIG" \
    2>&1 | tee "$OUT/build.log"

cd "$Y/Python"
"$Y/.venv/bin/python" "$SCRIPT_DIR/run_los.py" \
    "$DATASET" \
    "$OUT/project" \
    "$OUT/yaib-results" \
    2>&1 | tee "$OUT/yaib-los.log"

test -s "$OUT/yaib-results/los/$DATASET/dyn.parquet"
