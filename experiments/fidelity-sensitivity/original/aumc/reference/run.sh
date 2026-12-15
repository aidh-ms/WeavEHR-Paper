#!/usr/bin/env bash
set -euo pipefail

RUN=$(cd "$(dirname "$0")" && pwd)

FIX="$HOME/output/weavehr-paper/fidelity-aumc-1.0.2-ricu-fix51"
P="$HOME/workspace/WeavEHR-Paper"
Y="$HOME/workspace/YAIB-cohorts-review-28"

MAIN=$(cat ~/.aumc-main-fidelity-run)
NATIVE=$(cat ~/.aumc-same-version-run)

export RENV_CONFIG_AUTOLOADER_ENABLED=FALSE
export R_LIBS_USER="$FIX/R-library:$HOME/R/x86_64-pc-linux-gnu-library/4.3"

echo "========== RICU PACKAGE =========="

Rscript --vanilla -e '
p <- find.package("ricu")
cat("Package:", p, "\n")
cat("Version:", as.character(packageVersion("ricu")), "\n")
stopifnot(startsWith(
  p,
  strsplit(Sys.getenv("R_LIBS_USER"), ":")[[1]][1]
))
'

echo "========== RICU BASE COHORT =========="

cd "$RUN/reference-runner/R"

Rscript --vanilla -e \
    "Sys.unsetenv('RICU_CONFIG_PATH'); source('base_cohort.R')" \
    --src aumc \
    2>&1 | tee "$RUN/logs/ricu-base.log"

test -s "$RUN/yaib-ricu/base/aumc/dyn.parquet"

echo "========== RICU LOS =========="

Rscript --vanilla -e \
    "Sys.unsetenv('RICU_CONFIG_PATH'); source('los.R')" \
    --src aumc \
    2>&1 | tee "$RUN/logs/ricu-los.log"

test -s "$RUN/yaib-ricu/los/aumc/dyn.parquet"

echo "RICU_FIX51_FRESH_COMPLETE"

echo "========== REFERENCE HASHES =========="

sha256sum \
    "$FIX/yaib-ricu/los/aumc/dyn.parquet" \
    "$RUN/yaib-ricu/los/aumc/dyn.parquet" \
    | tee "$RUN/provenance/reference-hashes.txt"

export PYTHON="$Y/.venv/bin/python"
export THRESHOLD=1

echo "========== CROSS VERSION FIDELITY =========="

bash "$P/experiments/fidelity/run_fidelity.sh" \
    "$RUN/yaib-ricu" \
    "$MAIN/yaib-results" \
    "$RUN/cross-version" \
    aumc

echo "========== SAME VERSION FIDELITY =========="

bash "$P/experiments/fidelity/run_fidelity.sh" \
    "$RUN/yaib-ricu" \
    "$NATIVE/yaib-results" \
    "$RUN/same-version" \
    aumc

echo "AUMC_FRESH_FIX51_FIDELITY_COMPLETE"
date
