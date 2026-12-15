# Fidelity evaluation

Here we describe how to reproduce the dynamic concept fidelity
evaluation from the WeavEHR preprint.

We ran the experiments on 10 December 2026. For AUMCdb we use the
ricu reference generated on 6 December 2026 with the timestamp fix.

## Scope

The evaluation compares native WeavEHR and ricu outputs
for 48 dynamic concepts across four ICU databases:

- MIMIC-IV
- eICU-CRD
- HiRID
- AmsterdamUMCdb (AUMCdb)

For AUMCdb we also compare the WeavEHR output for dataset version
1.0.2 against ricu, and compare the WeavEHR outputs for 1.0.2 and
1.5.0 directly.

For the main evaluation we use the native WeavEHR configs.
The sensitivity experiments for ricu compatibility and the older
outcome experiments are not part of this evaluation.

## Validation status

On 15 December 2026 we tested the CLI and the comparison notebook
using the original YAIB Parquet files.

- All six fidelity metrics CSV files were reproduced byte for byte.
- We checked the SHA-256 hashes of all input Parquet files and the
  comparison script against the original experiment.
- All 55 fidelity and outcome comparison tests passed.
- Both workflows generated the paper summary and heatmaps.
- The six CSV files from the notebook are byte-identical to the
  CLI results. We used the locked Python environment for the notebook.

The runners are based on the original experiment scripts. We checked
the format and code syntax of the WeavEHR and ricu notebooks as well,
but have not yet tested the new runners or these two notebooks starting
from the clinical datasets.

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
| `notebooks/` | Interactive reproduction workflow |

We kept the scripts for the outcome experiments, audits and
compatibility experiments. You do not need them for the dynamic
concept evaluation.

## Dataset versions

| Dataset | WeavEHR input and configuration | ricu reference |
|---|---|---|
| MIMIC-IV | 3.1, inheriting 2.2 mappings | Imported MIMIC-IV, 2.2 configuration |
| eICU-CRD | 2.0 | 2.0 |
| HiRID | 1.1.1 | 1.1.1 |
| AUMCdb | 1.5.0, AMSTEL OMOP export | Native 1.0.2 |
| AUMCdb, additional evaluation | Native 1.0.2 | Native 1.0.2 |

We still need to confirm which MIMIC-IV dataset version was
imported on the ricu side.

You need access to the clinical datasets yourself. The repository
does not contain clinical data or generated intermediate datasets.

## Software revisions

| Component | Revision |
|---|---|
| WeavEHR | `6fef8504daf5a3230777f7dbcb66482acdebd2ce` |
| YAIB-cohorts, WeavEHR backend | `569dba62b6cdb6f755990cfc7b51ecd5d3f8b866` |
| YAIB-cohorts, regular ricu backend | `8ed523c115cd3b4d7ef8a7ca32c9eeead838a7ce` |
| YAIB-cohorts, AUMCdb reference | `ee3bbb0b6dcbad874a0f1331658281aeff83cb61` |
| ricu, AUMCdb reference | `12544152f503876064232ee285c7b506f3c9b650` |
| Original comparison repository | `68dcf42eb9962dacc065a635fb6910b3bdc366b8` plus local changes |

We keep the original comparison script in this branch.
Its SHA-256 hash from the original experiment is:

    74a5ebe677c925907aaf521a5a7dd057217234f573ea95a2a66ba1d03c84142f

We checked all 31 tracked files in the R and ricu-extensions
directories of the saved AUMCdb reference runner against
YAIB-cohorts revision ee3bbb0.

For the regular ricu reference we recovered the YAIB-cohorts
checkout at revision 8ed523c with the data.table fix in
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

We use separate Python environments for the comparison and the
WeavEHR extraction.

### WeavEHR and YAIB-cohorts

Use separate checkouts of WeavEHR and YAIB-cohorts at the commits
listed above.

The upstream repositories are:

- https://github.com/aidh-ms/WeavEHR
- https://github.com/TobiasVeronaLaser/YAIB-cohorts

The WeavEHR build uses its own locked uv environment.

The native runner expects the YAIB Python environment at
`<YAIB>/.venv/bin/python`, with the pinned WeavEHR revision
installed.

The Python package versions from the original run are in
`provenance/python-requirements.txt`. We removed the local path
of the editable WeavEHR installation.

To set up the environment with Python 3.13.18:

```sh
uv venv --python 3.13.18 "$YAIB/.venv"

uv pip install \
    --python "$YAIB/.venv/bin/python" \
    -r experiments/fidelity/provenance/python-requirements.txt \
    -e "$WEAVEHR"
```

We have not yet tested this setup from a clean checkout.

### R and ricu

The R environment we recovered uses:

- R 4.3.3
- ricu 0.6.3
- data.table 1.18.4
- Arrow 24.0.0

See `provenance/r-environment-observed-20261215.txt`
for additional package versions.

These are the versions from the recovered environment, not a
verified lock of the original dependencies. We could not find
the exact commit used for the regular ricu installation.

For AUMCdb use ricu commit 12544152 in a separate R library.
This commit already includes the AUMCdb timestamp fix.

The source is available from:

https://github.com/TobiasVeronaLaser/ricu

The patch is also in `provenance/ricu-time-fix.patch`.
Do not apply it again when using the commit above.

## Jupyter notebook workflow

You can also run the experiments in Jupyter. The notebooks use the same
runners and comparison scripts as the CLI.

From the repository root:

```sh
uv sync --locked
uv run --locked jupyter lab
```

Select the Python kernel from the paper repository's `.venv` and open
`experiments/fidelity/notebooks/` in JupyterLab.

| Notebook | Purpose |
|---|---|
| `01_generate_weavehr_outputs.ipynb` | Prepare configurations and generate the five native outputs |
| `02_generate_ricu_reference.ipynb` | Generate the four ricu reference outputs |
| `03_compare_fidelity.ipynb` | Run all six comparisons and display paper summaries and heatmaps |

Set the absolute paths before running each notebook. Use the same software
commits, dataset versions, environments and data access rules as for the CLI.
Use the same experiment root for notebooks 01 and 02. If you already have the
YAIB outputs, you can start directly with notebook 03.

Run the extraction cells one at a time and keep the data and results outside
the repository. If a run fails, check the logs and use a new output directory
instead of overwriting the old one.

Do not commit notebook outputs, local paths or credentials. Use local copies
or environment variables where supported, and keep the tracked notebooks
without execution counts or outputs. See the validation status above for
which steps have been tested.

The command-line workflow remains available below.

## 1. Prepare the WeavEHR configurations

For MIMIC-IV, eICU-CRD, HiRID and AUMCdb 1.5.0 we checked all
1061 config files against the WeavEHR commit listed above.
No config changes are needed.

For AUMCdb 1.0.2 copy the WeavEHR configs into a separate directory
and add the 129 older config files from this repository.

```sh
mkdir "$AUMC_NATIVE_CONFIG"

cp -a "$WEAVEHR/configs/." "$AUMC_NATIVE_CONFIG/"

cp -a experiments/fidelity/configs/. "$AUMC_NATIVE_CONFIG/"
```

We left out the old Sepsis-3 mapping for AUMCdb 1.0.2 because its
transformer arguments do not work with this WeavEHR commit.
We do not need Sepsis-3 for the dynamic concept comparison.

For the original AUMCdb 1.0.2 run we used the source data converted
to UTF-8. We have not yet tested this preparation step starting
from the original download.

## 2. Generate native WeavEHR outputs

Set the following absolute paths before running:

- `WEAVEHR`: pinned WeavEHR checkout
- `YAIB`: pinned YAIB-cohorts Python checkout
- `RUNS`: new experiment output directory
- `AUMC_NATIVE_CONFIG`: prepared AUMCdb configuration root
- `RAW_*`: corresponding raw dataset directories

Set the YAIB backend to WeavEHR. The runner sets the project and
output paths.

Create the parent output directory:

```sh
mkdir "$RUNS"

F=experiments/fidelity
```

Run WeavEHR for all five dataset/config combinations:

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

Each run builds the WeavEHR project and then runs the YAIB LOS task.

## 3. Generate ricu reference outputs

Before running the reference scripts, import the datasets using
ricu with the corresponding configs and set up the R libraries.
For AUMCdb use the ricu commit with the timestamp fix and the
corresponding imported data.

Set `R_LIBS_USER` to the appropriate library before each run.

The runner copies the R scripts from the specified YAIB commit
into a new directory and applies the compatibility patch where
needed.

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

Before running the comparisons, link the three regular reference
outputs into one directory:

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

This generates:

- Per-concept fidelity metrics for all six comparisons.
- Cohort and bucket coverage reports.
- Information about the input files and comparison script.
- The four-database paper summary.
- Heatmaps in PDF and PNG format.

We keep the two additional AUMCdb comparisons separate so AUMCdb
only appears once in the main paper summary.

When comparing the two AUMCdb versions, we use 1.0.2 as the
reference and 1.5.0 as the comparison input. Both are WeavEHR
outputs, even though the columns are still named ricu/weavehr.

If the YAIB outputs already exist, you can use them directly
without running WeavEHR and ricu again.

## 5. Comparison method

We compare the hourly outputs of the YAIB LOS task. We use the
shared `(stay_id, time)` keys with hourly indices from 0 to 168.

Buckets outside the shared comparison grid are reported
separately in `coverage.csv`.

The comparison script accepts both the old YAIB variable names
and the WeavEHR concept names. We map the names of all 48 concepts
without changing the values, missing values or time alignment.
This mapping alone does not mean the concepts are clinically
equivalent.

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

A concept passes if both presence disagreement and MRD are
defined and below 1%. We also calculate value disagreement,
but it does not count towards this criterion.

For each dataset we calculate presence disagreement from the
sum of the bucket counts, not the mean of the concept percentages.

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

Only the software commits, patches and dependency information
needed to reproduce the experiments belong in `provenance/`.

## Historical experiments

The older outcome, compatibility and sensitivity experiments
are separate from the main dynamic concept evaluation. Do not
use their results instead of the native preprint results.
The old instructions are in the Git history.
