"""WeavEHR on the common concept subset (one dataset per run: MIMIC-IV or eICU-CRD).

Runs the extraction step (all tables) and the concept step restricted to the
concepts in common_concepts.csv. Step timings are written to /output/steps.csv.
"""

import csv
import os
import time
from contextlib import contextmanager
from pathlib import Path

import yaml
from weavehr import ConceptStep, ExtractionStep, WeavEHRProject, concept_config_registry, load_configs

OUT = Path("/output")
DEMO = os.environ.get("DEMO") == "1"
# WeavEHR dataset config (name, version) per benchmark dataset and demo flag.
NAME, VERSION = {
    ("mimic-iv", False): ("mimic-iv", "3.1"),
    ("mimic-iv", True): ("mimic-iv-demo", "2.2"),
    ("eicu", False): ("eicu-crd", "2.0"),
    ("eicu", True): ("eicu-demo", "2.0"),
}[os.environ["DATASET"], DEMO]

steps = (OUT / "steps.csv").open("w")
steps.write("step,seconds,status\n")


@contextmanager
def timed(step: str):
    start, status = time.perf_counter(), "error"
    try:
        yield
        status = "ok"
    finally:
        seconds = time.perf_counter() - start
        steps.write(f"{step},{seconds:.3f},{status}\n")
        steps.flush()
        print(f"[{step}] {seconds:.1f}s {status}", flush=True)


def write_config(name: str, config: dict) -> Path:
    path = OUT / "work" / f"{name}.yml"
    path.write_text(yaml.safe_dump(config))
    return path


def restrict_registry(names: set[str]) -> set[str]:
    """Keep only the named concepts and the concepts they depend on.

    Derived concepts read other concepts as inputs (e.g. norepinephrine_rate
    reads vasopressor_infusion and patient_weight), so those inputs must stay
    in the registry even if they are not in the common concept list. The walk
    is transitive and covers the mappings of every dataset.

    Returns the identifiers of the concepts that were added as dependencies.
    """
    roots = {i for i, c in concept_config_registry.items() if c.name.lower() in names}
    assert len(roots) == len(names), "common concept missing from WeavEHR registry"

    needed: set[str] = set()
    todo = list(roots)
    while todo:
        identifier = todo.pop()
        if identifier in needed:
            continue
        concept = concept_config_registry.get(identifier)
        assert concept is not None, f"dependency {identifier} not found in WeavEHR registry"
        needed.add(identifier)
        todo += ConceptStep.concept_dependencies(concept.dataset_concepts)

    for identifier, _ in concept_config_registry.items():
        if identifier not in needed:
            concept_config_registry.unregister(identifier)
    return needed - roots


# Load the bundled configs plus the custom in_hospital_mortality concept (see
# configs/) and keep only the common concepts (plus their inputs) in the registry.
load_configs(custom_config_path=Path("/bench/configs"))
with open("/bench/common_concepts.csv") as f:
    common = {row["weavehr"].lower() for row in csv.DictReader(f)}
extra = restrict_registry(common)
print(f"[registry] {len(common)} common concepts + dependencies: {sorted(extra)}", flush=True)

extraction = write_config(
    "extraction",
    {
        "name": "Extraction",
        "version": "1.0.0",
        "config": {"data": [{"name": NAME, "version": VERSION, "path": "/input"}]},
    },
)
concept = write_config(
    "concept",
    {
        "name": "Concept",
        "version": "1.0.0",
        "config": {
            "extraction_step": "Extraction",
            "mapping_configs": [{"name": NAME, "version": VERSION}],
        },
    },
)

with WeavEHRProject(OUT / "data" / "project") as project:
    with timed("extraction"):
        ExtractionStep.load(project, extraction).run()
    with timed("concept"):
        ConceptStep.load(project, concept).run()
