# Dynamic fidelity sensitivity experiments

Experimental reproduction of differences between native
WeavEHR and ricu/YAIB processing rules, 5-6 December 2026.

These experiments are diagnostic and are not intended
to replace native WeavEHR mappings.

## Results

| Dataset | Native | Sensitivity |
| --- | ---: | ---: |
| MIMIC-IV | 44/48 | 48/48 |
| eICU-CRD | 42/48 | 48/48 |
| AUMCdb 1.0.2 | 29/48 | 46/48 |
| AUMCdb 1.5.0 | 29/48 | Not performed |

Agreement requires presence disagreement, value disagreement
and mean relative difference to satisfy the 1% criterion.

## Experiment stages

- MIMIC-IV: alignment of source selection, admission
  association and physiological range handling.
- eICU-CRD: alignment of source selection, unit conversion,
  range handling and assessment of ICU stay assignment.
- AUMCdb: alignment of source selection, conversion factors
  and range handling (43/48), followed by admission
  assignment alignment (46/48).

Lymphocyte and neutrophil percentage derivations were
not reproduced in the AUMCdb sensitivity experiments.

The direct comparison between WeavEHR outputs for
AUMCdb 1.0.2 and 1.5.0 achieved 48/48 agreement.

## Software versions

- WeavEHR: e265a794310b061298dc6f84afe0ec334f25d3a5
- WeavEHR AUMCdb 1.0.2: 08f5da7a with local config changes
- YAIB-cohorts: 1ba7de0178f20bfcc9bb5a7b7201f7805c94c130
- WeavEHR-Paper base: 32a1ac7819bf25aa5e1aeb41e1386b5690acee00
- ricu AUMCdb timestamp fix: 12544152f503876064232ee285c7b506f3c9b650

The local fidelity comparison changes and experiment-specific
YAML configurations are preserved alongside these scripts.

## Reproduction status

The scripts are preserved from the original experiments.
They require the corresponding software checkouts, local
Python and R environments, credentialed source datasets,
WeavEHR projects and ricu reference outputs.

The original launch scripts contain machine-specific paths.
These must be adapted before running on another machine.
The AUMCdb reference experiment requires the patched ricu
installation and its imported dataset cache.

The archived scripts have not yet been rerun from this branch.

No patient-level data or generated datasets are included.

This branch is for experimental reproducibility and is
not intended to be merged into the native implementation.
