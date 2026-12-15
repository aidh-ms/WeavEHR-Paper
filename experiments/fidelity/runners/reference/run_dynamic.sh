#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
    echo "Usage: $0 YAIB DATASET RICU_DATA OUTPUT"
    echo "Datasets: miiv, eicu, hirid, aumc"
    exit 1
fi

YAIB=$(realpath "$1")
DATASET="$2"
DATA=$(realpath "$3")
OUT=$(realpath -m "$4")

FIDELITY=$(cd "$(dirname "$0")/../.." && pwd)
PROVENANCE="$FIDELITY/provenance"

case "$DATASET" in
    aumc)
        REV=$(cat "$PROVENANCE/yaib-ricu-aumc-commit.txt")
        ;;
    miiv|eicu|hirid)
        REV=$(cat "$PROVENANCE/yaib-ricu-commit.txt")
        ;;
    *)
        echo "Unsupported dataset: $DATASET"
        exit 1
        ;;
esac

test -d "$DATA"
git -C "$YAIB" cat-file -e "$REV^{commit}"

# Use a new directory for each reference run.
mkdir "$OUT"
mkdir "$OUT/runner"

git -C "$YAIB" archive "$REV" R ricu-extensions \
    | tar -xf - -C "$OUT/runner"

if [[ "$DATASET" != aumc ]]; then
    (
        cd "$OUT/runner"
        git apply --check "$PROVENANCE/yaib-ricu-obs-time.patch"
        git apply "$PROVENANCE/yaib-ricu-obs-time.patch"
    )
fi

python3 - "$OUT/runner" "$DATA" "$OUT" <<'PY'
import json
import sys
from pathlib import Path

runner, data, output = sys.argv[1:]

config = {
    "ricu_data_path": data,
    "out_dir": str(Path(output) / "yaib-results"),
    "backend": "ricu",
    "weavehr_project_path": "../../weavehr-projects/{src}",
}

for path in [
    Path(runner) / "config.yaml",
    Path(runner) / "R/config.yaml",
]:
    path.write_text(json.dumps(config, indent=2) + "\n")
PY

export RENV_CONFIG_AUTOLOADER_ENABLED=FALSE

cd "$OUT/runner/R"

Rscript --vanilla -e '
    Sys.unsetenv("RICU_CONFIG_PATH")
    cat(R.version.string, "\n")
    print(packageDescription("ricu"))
    print(installed.packages()[, c("Package", "Version")])
' > "$OUT/r-environment.txt"

printf '%s\n' "$REV" > "$OUT/yaib-commit.txt"

Rscript --vanilla -e \
    'Sys.unsetenv("RICU_CONFIG_PATH"); source("base_cohort.R")' \
    --src "$DATASET" \
    2>&1 | tee "$OUT/base-cohort.log"

Rscript --vanilla -e \
    'Sys.unsetenv("RICU_CONFIG_PATH"); source("los.R")' \
    --src "$DATASET" \
    2>&1 | tee "$OUT/los.log"

RESULT="$OUT/yaib-results/los/$DATASET/dyn.parquet"

test -s "$RESULT"
sha256sum "$RESULT" > "$OUT/reference-hash.txt"
