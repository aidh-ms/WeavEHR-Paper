# Fidelity sensitivity analysis

We use these experiments to check how differences in the
processing rules of WeavEHR and ricu affect the fidelity results.
These are the experiments from 5 and 6 December 2026, not the
native fidelity runs from 10 December.

The changes are only for the sensitivity analysis. We do not
use these rules to replace the native WeavEHR configs.

## Results

We use the same criterion as in `../fidelity/README.md`:
presence disagreement and MRD must both be below 1%.
Undefined values do not pass. We also report value disagreement,
bucket counts, coverage and shared bucket percentages.

| Dataset | Run | Presence | MRD | Both |
|---|---|---:|---:|---:|
| MIMIC-IV | Native | 46 | 48 | 46 |
| MIMIC-IV | Sensitivity | 48 | 48 | 48 |
| eICU-CRD | Native | 43 | 46 | 42 |
| eICU-CRD | Combined | 48 | 48 | 48 |
| eICU-CRD | Assignment only | 45 | 46 | 44 |
| eICU-CRD | Rules only | 48 | 48 | 48 |
| eICU-CRD | Calcium factor | 43 | 46 | 42 |
| AUMCdb 1.0.2 | Native | 31 | 44 | 30 |
| AUMCdb 1.5.0 | Native | 31 | 44 | 30 |
| AUMCdb 1.0.2 | Rules | 43 | 48 | 43 |
| AUMCdb 1.0.2 | Admission v2 | 43 | 48 | 43 |
| AUMCdb 1.0.2 | Admission v3 | 46 | 48 | 46 |

All counts are out of 48 concepts. We reproduced all twelve
comparisons using the original intermediate outputs.

The old README in `original/` uses an older criterion with
three metrics. Use the criterion above for this workflow.
We do not compare the sensitivity results directly against the
newer native runs because those used different configs and code.

## What we changed for each dataset

- MIMIC-IV: source selection, admission matching and limits for
  direct bilirubin, oxygen partial pressure, oxygen saturation
  and urine output.
- eICU-CRD: source selection, unit conversion and limits for
  ionized calcium, magnesium, oxygen partial pressure, FiO2,
  temperature and urine output. We also test stay assignment
  and the rules separately.
- AUMCdb: source selection, unit conversion and limits first,
  then admission matching for band neutrophils, MCH and MCV.
  Lymphocytes and neutrophils still fail the presence criterion.

For AUMCdb we use the last admission script (v3). The v2 output
has the same file hash as the rules-only output. We keep v1 and
v2 in `original/` to show the earlier attempts. The script for
creating the separate eICU calcium-factor output was not found
in the reviewed sources. We can compare its saved output, but
we cannot yet reproduce that step from scratch.

No HiRID sensitivity run was found in the reviewed sources.

## Files

- `run.py`: CLI for native runs, references, sensitivity and
  comparisons.
- `runners/`: copies of the MIMIC-IV and eICU sensitivity scripts
  with the raw data path passed as an argument.
- `original/`: archived scripts and configs. The original code
  is kept unchanged; the old shell scripts use local paths.
  Do not use them as the main entry point.
- `provenance/`: commits, config hashes and input file hashes.
- `notebooks/`: the same workflow using Jupyter.

The comparison code is shared with `../fidelity/`. Its hash
matches the hash recorded for all twelve original comparisons.
We checked all 1,042 YAML files for MIMIC-IV and all 1,042 for
eICU against the local config hashes. The AUMCdb configs are
from the old branch but have not been independently checked
against the original local config trees.

## Environment

From the paper repository root:

```sh
uv sync --locked
S=experiments/fidelity-sensitivity
uv run --locked python "$S/run.py" --help
```

The original comparison used Python 3.13.18 and Polars 2.2.0.
We use the locked paper environment for the comparisons, as in
the native fidelity experiment.

The native extraction and sensitivity scripts need separate
WeavEHR and YAIB checkouts. Use these revisions:

| Component | Commit |
|---|---|
| WeavEHR (MIMIC-IV, eICU, AUMCdb 1.5.0) | `e265a794310b061298dc6f84afe0ec334f25d3a5` |
| WeavEHR (AUMCdb 1.0.2) | `08f5da7a` |
| YAIB-cohorts Python | `1ba7de0178f20bfcc9bb5a7b7201f7805c94c130` |
| Original paper checkout | `32a1ac7819bf25aa5e1aeb41e1386b5690acee00` plus local changes |
| Archived sensitivity branch | `7279dc5584d2470e290acc86feab043c8d6b2407` |
| ricu AUMCdb fix | `12544152f503876064232ee285c7b506f3c9b650` |

The WeavEHR and YAIB commits for MIMIC-IV/eICU are also in the
saved run metadata (YAIB in eICU). The AUMCdb WeavEHR revisions
are from the archived README. The exact AUMCdb 1.0.2 full SHA,
local config hashes and historical Python extraction environment
still need to be checked. Do not use the newer WeavEHR/YAIB
revisions from the primary fidelity run instead.

Prepare YAIB's `.venv` for the pinned checkout and configure
it for the WeavEHR backend. Use the matching WeavEHR version
in that environment. If the two WeavEHR versions require
separate YAIB environments, use a separate YAIB checkout for
each (both at the YAIB revision above).

The archived native configs already contain the local config
changes, including the MIMIC-IV direct bilirubin limits. Do
not apply the saved MIMIC patch a second time.

The R environment and reference runner are described in
`../fidelity/README.md`. The saved comparisons use the same
regular references and the corrected AUMCdb reference as the
primary experiment. To generate them again, use the reference
runner and compare the resulting hashes to `historical-runs.json`.
The exact regular ricu source commit remains unknown.

## 1. Compare existing results

If the original intermediate outputs are still available, we
can skip extraction and sensitivity generation. The manifest
in `provenance/historical-runs.json` contains the input paths
relative to an output root, the file hashes and expected counts.
For the original layout:

```sh
OUT="$HOME/output/weavehr-paper/sensitivity-check-$(date +%Y%m%d-%H%M%S)"
uv run --locked python "$S/run.py" compare \
    --input-root "$HOME/output" --output "$OUT" --verify-history
```

This checks both input hashes and compares all twelve new
metrics CSVs byte for byte with the saved metrics. Without
`--verify-history`, the input hashes and expected counts are
still checked but the old CSVs are not needed.

For a different layout, make a copy of the JSON manifest
outside the repository and change the paths. Absolute paths
are also supported. Use `--manifest` to pass the copy.
Do not change the stored hashes to make a run pass.

The output includes each run's metrics, coverage, provenance,
concept report and paper summary. `sensitivity-summary.csv`
contains the rows for all runs. The three heatmaps (PDF and
PNG) are grouped by dataset and show the different runs.

## 2. Generate native outputs

Set `RUNS` to a new directory outside the repository. Set the
raw data paths and the separate pinned WeavEHR and YAIB
checkouts first. Use MIMIC-IV 3.1, eICU 2.0, AUMCdb 1.0.2 and
1.5.0, as in the original runs. AUMCdb 1.0.2 needs the same
UTF-8-normalised input used for the native experiment; preparing
it again has not been validated.

```sh
uv run --locked python "$S/run.py" native --dataset mimic \
    --weavehr "$W" --yaib "$Y" --raw "$RAW_MIMIC" \
    --output "$RUNS/mimic-native"
uv run --locked python "$S/run.py" native --dataset eicu \
    --weavehr "$W" --yaib "$Y" --raw "$RAW_EICU" \
    --output "$RUNS/eicu-native"
uv run --locked python "$S/run.py" native --dataset aumc-1.0.2 \
    --weavehr "$W_AUMC_102" --yaib "$Y_AUMC_102" --raw "$RAW_AUMC_102" \
    --output "$RUNS/aumc-native-1.0.2"
uv run --locked python "$S/run.py" native --dataset aumc-1.5.0 \
    --weavehr "$W" --yaib "$Y" --raw "$RAW_AUMC_150" \
    --output "$RUNS/aumc-native-1.5.0"
```

## 3. Generate ricu references

Set `REFS` to a new directory and use a YAIB Git checkout
`Y_REF` containing the R revisions from the primary fidelity
README. Use already imported ricu data and the corresponding
R libraries. The AUMCdb library must contain the patched ricu.

```sh
for DATASET in miiv eicu; do
    uv run --locked python "$S/run.py" reference --dataset "$DATASET" \
        --yaib "$Y_REF" --data "$RICU_DATA" \
        --r-library "$REGULAR_R_LIBRARY" --output "$REFS/$DATASET"
done
uv run --locked python "$S/run.py" reference --dataset aumc \
    --yaib "$Y_REF" --data "$RICU_AUMC_DATA" \
    --r-library "$AUMC_R_LIBRARY" --r-library "$REGULAR_R_LIBRARY" \
    --output "$REFS/aumc"
```

## 4. Run the sensitivity experiments

The scripts take the native output and replace the selected
concept columns. They keep the native time grid. AUMCdb uses
the original extracted WeavEHR project as well as the native
YAIB output. The eICU audit also needs the native project.

```sh
uv run --locked python "$S/run.py" adjust --stage mimic-sensitivity \
    --yaib "$Y" --native "$RUNS/mimic-native" --raw "$RAW_MIMIC" \
    --output "$RUNS/mimic-sensitivity"
uv run --locked python "$S/run.py" adjust --stage eicu-combined \
    --yaib "$Y" --native "$RUNS/eicu-native" --raw "$RAW_EICU" \
    --output "$RUNS/eicu-combined"
uv run --locked python "$S/run.py" adjust --stage eicu-audit \
    --yaib "$Y" --native "$RUNS/eicu-native" --raw "$RAW_EICU" \
    --output "$RUNS/eicu-audit"
uv run --locked python "$S/run.py" adjust --stage aumc-rules \
    --yaib "$Y_AUMC_102" --native "$RUNS/aumc-native-1.0.2" \
    --output "$RUNS/aumc-rules"
uv run --locked python "$S/run.py" adjust --stage aumc-admission-v3 \
    --yaib "$Y_AUMC_102" --native "$RUNS/aumc-native-1.0.2" \
    --rules "$RUNS/aumc-rules" --output "$RUNS/aumc-admission-v3"
```

The scripts also save the native controls and audit reports
where the original experiment did so. Keep these files locally.

## 5. Compare the new outputs

```sh
uv run --locked python "$S/run.py" fresh-manifest \
    --runs "$RUNS" --references "$REFS" --output "$RUNS/inputs.json"
uv run --locked python "$S/run.py" compare \
    --input-root "$RUNS" --manifest "$RUNS/inputs.json" \
    --output "$RUNS/comparison"
```

This includes ten runs. The earlier admission v2 and the
separate calcium-factor experiment are not regenerated by this
workflow. We check the counts against the historical results.
For byte-level validation of regenerated inputs and metrics,
use the original manifest with adjusted paths and original
hashes. The fresh manifest does not prove byte-identical data.

## Jupyter notebooks

```sh
uv run --locked jupyter lab
```

Use the Python kernel from the paper repository's `.venv`.
Open the notebooks in `experiments/fidelity-sensitivity/notebooks/`.
Set the paths before running the cells. Use notebook 04 alone
if the original intermediate outputs are available.
The notebooks run the same CLI code.

## Tests

```sh
uv run --locked pytest "$S/tests/test_workflow.py" --no-cov -q \
    -o cache_dir=.pytest_cache
```

These tests check the config hashes, manifest, input checks and
CLI workflow using small test files. They do not use clinical
data or run the actual fidelity calculation.

## Validation and data handling

The comparison hash and archived MIMIC-IV/eICU configs were
checked. The scripts and notebook syntax were checked locally.
On 15 December 2026 we tested the CLI and comparison notebook
using the original YAIB outputs.

- All twelve metrics CSV files match the original files byte
  for byte.
- The CLI and notebook produce the same sensitivity summary.
- Both generate nine PDF and nine PNG figures.
- All 64 fidelity, outcome and workflow tests passed.

We have not yet tested the full workflow from raw data or
the setup of a new R or YAIB environment. The exact scope and
wording in the current Overleaf manuscript still need to be
checked against these runs.

Keep raw data, imported data, projects, generated Parquet files,
results, logs and executed notebooks outside Git. Existing run
directories are not overwritten. If a run fails, check the logs
and use a new directory when trying again.
