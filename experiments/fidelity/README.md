# Fidelity evaluation

This directory contains the code and instructions for reproducing
the dynamic concept fidelity evaluation used in the WeavEHR preprint.

The evaluated experiment was conducted on 10 December 2026.
The AUMCdb ricu reference was generated on 6 December 2026
using a corrected timestamp calculation.

## Scope

The evaluation compares native WeavEHR and ricu outputs
for 48 dynamic concepts across four ICU databases:

- MIMIC-IV
- eICU-CRD
- HiRID
- AmsterdamUMCdb (AUMCdb)

Two additional comparisons evaluate AUMCdb 1.0.2 against
the ricu reference and compare WeavEHR's AUMCdb 1.0.2
and 1.5.0 outputs directly.

The primary evaluation uses native WeavEHR configurations.
Reference-compatible sensitivity experiments and historical
outcome experiments are not part of the primary evaluation.

## Validation status

On 15 December 2026:

- All six fidelity metrics CSV files were reproduced byte
  for byte using the original intermediate Parquet files.
- All input Parquet SHA-256 hashes were verified.
- The comparison script matched the SHA-256 hash recorded
  during the original experiment.
- All 55 fidelity and outcome comparison tests passed.
- The dataset-level summary and heatmaps were generated.

The portable upstream runners have been reconstructed
from the original experiment scripts.

End-to-end reproduction from the raw clinical datasets
using these portable runners has not yet been verified.

## Repository structure

| Path | Purpose |
|---|---|
| `compare_fidelity.py` | Dynamic concept comparison |
| `report_fidelity.py` | Concept reports and paper summaries |
| `plot_fidelity.py` | Fidelity heatmaps |
| `run_fidelity.sh` | Single dataset comparison |
| `runners/native/run_dynamic.sh` | WeavEHR build and YAIB LOS |
| `runners/reference/run_dynamic.sh` | ricu reference generation |
| `runners/run_preprint_comparisons.sh` | All six comparisons |
| `configs/` | Historical AUMCdb configuration overlay |
| `provenance/` | Software revisions, dependencies and patches |

Additional outcome, audit, compatibility and historical
runners are retained for traceability. They are not required
for the dynamic concept evaluation described here.

## Dataset versions

| Dataset | WeavEHR input and configuration | ricu reference |
|---|---|---|
| MIMIC-IV | 3.1, inheriting 2.2 mappings | Imported MIMIC-IV, 2.2 configuration |
| eICU-CRD | 2.0 | 2.0 |
| HiRID | 1.1.1 | 1.1.1 |
| AUMCdb | 1.5.0, AMSTEL OMOP export | Native 1.0.2 |
| AUMCdb, additional evaluation | Native 1.0.2 | Native 1.0.2 |

The exact imported MIMIC-IV release on the ricu side
requires independent confirmation.

Access to the clinical datasets must be obtained independently.
No clinical data or generated intermediate datasets are
distributed with this repository.

## Software revisions

| Component | Revision |
|---|---|
| WeavEHR | `6fef8504daf5a3230777f7dbcb66482acdebd2ce` |
| YAIB-cohorts, WeavEHR backend | `569dba62b6cdb6f755990cfc7b51ecd5d3f8b866` |
| YAIB-cohorts, regular ricu backend | `8ed523c115cd3b4d7ef8a7ca32c9eeead838a7ce` |
| YAIB-cohorts, AUMCdb reference | `ee3bbb0b6dcbad874a0f1331658281aeff83cb61` |
| ricu, AUMCdb reference | `12544152f503876064232ee285c7b506f3c9b650` |
| Original comparison repository | `68dcf42eb9962dacc065a635fb6910b3bdc366b8` plus local changes |

The original comparison script is preserved in this branch.
Its recorded SHA-256 hash is:

    74a5ebe677c925907aaf521a5a7dd057217234f573ea95a2a66ba1d03c84142f

The archived AUMCdb reference runner was verified against
all 31 tracked files in the R and ricu-extensions directories
of YAIB-cohorts revision ee3bbb0.

The recovered regular ricu checkout uses revision 8ed523c
with the data.table compatibility patch included in
`provenance/yaib-ricu-obs-time.patch`.

## Dependencies

### Comparison environment

From the repository root:

```sh
uv sync --locked
```

The original comparison used Python 3.13.18 and Polars 2.2.0.
The reproduction check used Python 3.14.6 and Polars 2.1.0
and produced identical fidelity metrics.

The comparison environment is separate from the upstream
WeavEHR extraction environment.

### WeavEHR and YAIB-cohorts

Use separate checkouts at the revisions specified above.

The upstream repositories are:

- https://github.com/aidh-ms/WeavEHR
- https://github.com/TobiasVeronaLaser/YAIB-cohorts

The WeavEHR build uses its own locked uv environment.

The native runner expects the YAIB Python environment at
`<YAIB>/.venv/bin/python`, with the pinned WeavEHR revision
installed.

The original Python package versions are recorded in
`provenance/python-requirements.txt`. The machine-specific
editable WeavEHR installation path has been removed.

An environment can be prepared using Python 3.13.18:

```sh
uv venv --python 3.13.18 "$YAIB/.venv"

uv pip install \
    --python "$YAIB/.venv/bin/python" \
    -r experiments/fidelity/provenance/python-requirements.txt \
    -e "$WEAVEHR"
```

This reconstructed installation procedure has not yet been
validated from a clean checkout.

### R and ricu

The recovered R environment uses:

- R 4.3.3
- ricu 0.6.3
- data.table 1.18.4
- Arrow 24.0.0

See `provenance/r-environment-observed-20261215.txt`
for additional package versions.

These versions describe the recovered environment, rather
than a verified historical dependency lock.

The exact historical source revision of the regular ricu
installation could not be established.

For AUMCdb, install ricu from the explicitly pinned revision
12544152 in a separate R library. This revision includes the
AUMCdb timestamp fix.

The source is available from:

https://github.com/TobiasVeronaLaser/ricu

The original patch is also retained in
`provenance/ricu-time-fix.patch`.

Do not apply the patch again when installing the already
patched revision.

## 1. Prepare the WeavEHR configurations

The configuration trees used for MIMIC-IV, eICU-CRD, HiRID
and AUMCdb 1.5.0 were verified against all 1061 configuration
files at the pinned WeavEHR revision.

No additional configuration changes are required.

For native AUMCdb 1.0.2, create a separate configuration
root by combining the pinned configuration tree with the
129 historical configuration files provided here.

```sh
mkdir "$AUMC_NATIVE_CONFIG"

cp -a "$WEAVEHR/configs/." "$AUMC_NATIVE_CONFIG/"

cp -a experiments/fidelity/configs/. "$AUMC_NATIVE_CONFIG/"
```

The AUMCdb 1.0.2 overlay excludes the historical Sepsis-3
mapping because its transformer arguments are incompatible
with the evaluated WeavEHR revision.

Sepsis-3 is not required for the dynamic concept comparison.

The native AUMCdb input used in the original experiment
was a UTF-8-normalised representation of the source data.
Reconstructing that input preparation step from the original
download has not been validated.

## 2. Generate native WeavEHR outputs

Set the following absolute paths before running:

- `WEAVEHR`: pinned WeavEHR checkout
- `YAIB`: pinned YAIB-cohorts Python checkout
- `RUNS`: new experiment output directory
- `AUMC_NATIVE_CONFIG`: prepared AUMCdb configuration root
- `RAW_*`: corresponding raw dataset directories

Configure the YAIB checkout for the WeavEHR backend.
The runner supplies the project and output paths directly.

Create the parent output directory:

```sh
mkdir "$RUNS"

F=experiments/fidelity
```

Run the five native extractions:

```sh
bash "$F/runners/native/run_dynamic.sh" \
    "$WEAVEHR" "$YAIB" mimic-iv 3.1 \
    "$RAW_MIMIC" "$WEAVEHR/configs" "$RUNS/mimic-iv"

bash "$F/runners/native/run_dynamic.sh" \
    "$WEAVEHR" "$YAIB" eicu-crd 2.0 \
    "$RAW_EICU" "$WEAVEHR/configs" "$RUNS/eicu"

bash "$F/runners/native/run_dynamic.sh" \
    "$WEAVEHR" "$YAIB" hirid 1.1.1 \
    "$RAW_HIRID" "$WEAVEHR/configs" "$RUNS/hirid"

bash "$F/runners/native/run_dynamic.sh" \
    "$WEAVEHR" "$YAIB" aumc 1.5.0 \
    "$RAW_AUMC_150" "$WEAVEHR/configs" "$RUNS/aumc"

bash "$F/runners/native/run_dynamic.sh" \
    "$WEAVEHR" "$YAIB" aumc 1.0.2 \
    "$RAW_AUMC_102" "$AUMC_NATIVE_CONFIG" "$RUNS/aumc-1.0.2"
```

Each run performs the WeavEHR build followed by the
YAIB length-of-stay task.

## 3. Generate ricu reference outputs

The reference runner requires an already imported ricu
dataset and the appropriate R package library.

Use ricu's import facilities to prepare the clinical data
according to the selected ricu configuration.

The native AUMCdb reference must use the corrected ricu
revision and its corresponding imported data.

Set `R_LIBS_USER` to the appropriate library before each run.

The reference runner extracts the pinned YAIB R scripts
into a new directory and applies the regular reference
compatibility patch where required.

```sh
bash "$F/runners/reference/run_dynamic.sh" \
    "$YAIB" miiv "$RICU_DATA" "$REF_MIMIC"

bash "$F/runners/reference/run_dynamic.sh" \
    "$YAIB" eicu "$RICU_DATA" "$REF_EICU"

bash "$F/runners/reference/run_dynamic.sh" \
    "$YAIB" hirid "$RICU_DATA" "$REF_HIRID"
```

For AUMCdb, select the patched ricu installation:

```sh
R_LIBS_USER="$AUMC_R_LIBRARY:$REGULAR_R_LIBRARY" \
bash "$F/runners/reference/run_dynamic.sh" \
    "$YAIB" aumc "$RICU_AUMC_DATA" "$REF_AUMC"
```

The runner records the selected R environment and reference
file hash in the output directory.

Before running the comparison suite, combine the three
regular reference outputs in one directory:

```sh
mkdir -p "$RICU_REFERENCE/los"

ln -s "$REF_MIMIC/yaib-results/los/miiv" \
    "$RICU_REFERENCE/los/miiv"

ln -s "$REF_EICU/yaib-results/los/eicu" \
    "$RICU_REFERENCE/los/eicu"

ln -s "$REF_HIRID/yaib-results/los/hirid" \
    "$RICU_REFERENCE/los/hirid"
```

The AUMCdb reference is used separately.

## 4. Run all fidelity comparisons

From the paper repository root:

```sh
PYTHON="$PWD/.venv/bin/python" \
bash experiments/fidelity/runners/run_preprint_comparisons.sh \
    "$RICU_REFERENCE" \
    "$REF_AUMC/yaib-results" \
    "$RUNS" \
    "$COMPARISON_OUTPUT"
```

The output directory must not already exist.

The suite produces:

- Per-concept fidelity metrics for all six comparisons.
- Cohort and bucket coverage reports.
- Input and comparison-script provenance.
- The four-database paper summary.
- Heatmaps in PDF and PNG format.

The two additional AUMCdb comparisons are reported separately
to avoid duplicate dataset identifiers in the main summary.

In the direct AUMCdb version comparison, version 1.0.2
occupies the comparator's reference input and version 1.5.0
occupies its comparison input. Both inputs are WeavEHR
outputs, despite the historical ricu/weavehr column names.

Existing intermediate YAIB outputs can also be supplied
directly to the comparison suite, bypassing upstream
extraction and reference generation.

## 5. Comparison method

The comparison operates on the hourly outputs of the YAIB
length-of-stay task.

The comparison population consists of shared `(stay_id, time)`
keys, with hourly indices from 0 to 168.

Buckets outside the shared comparison grid are reported
separately in `coverage.csv`.

The comparator accepts both historical YAIB variable names
and native WeavEHR concept names.

An explicit mapping resolves all 48 variables without
modifying their values, missingness or time alignment.
Name resolution does not establish clinical equivalence.

### Metrics

Let W denote WeavEHR and R denote the reference.

- Shared buckets: buckets containing values in both inputs.
- Shared bucket percentage: shared buckets divided by all
  concept-hour buckets in the shared comparison grid,
  including buckets where both values are missing.
- Presence disagreement: buckets with a value in exactly
  one input divided by buckets with a value in either input.
- Mean relative difference (MRD): mean absolute relative
  difference over shared non-missing values where R is nonzero.
- Value disagreement: fraction of shared non-missing values
  outside the numerical tolerance.

The numerical tolerance is:

    abs(R - W) <= 1e-6 + 1e-3 * abs(W)

MRD excludes reference values equal to zero.

A concept passes the primary fidelity criterion only when
both presence disagreement and MRD are defined and strictly
below 1%.

Value disagreement is retained as a diagnostic metric but
is not part of the primary concordance criterion.

Dataset-level presence disagreement is calculated from
summed bucket counts, rather than averaging the individual
concept percentages.

## 6. Tests

```sh
uv run --locked pytest \
    tests/test_fidelity_comparison.py \
    tests/test_outcome_comparison.py \
    --no-cov -q \
    -o cache_dir=.pytest_cache
```

The tests use synthetic data and do not require access to
the clinical datasets.

## Data handling

Keep clinical datasets, imported ricu caches, WeavEHR
projects, generated Parquet files, metrics, logs, figures
and run-specific provenance outside version control.

The version-controlled provenance directory contains only
software revisions, patches and dependency information
required for reproduction.

## Historical experiments

Earlier outcome, compatibility and sensitivity experiments
are distinct from the primary dynamic concept evaluation.

Their results must not be substituted for the native
preprint results.

Historical experiment instructions are retained in the
repository history.

