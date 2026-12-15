import importlib.util
import json
from argparse import Namespace
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "sensitivity_workflow", Path(__file__).resolve().parents[1] / "run.py"
)
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


def test_original_manifest():
    cases = json.loads(
        (workflow.PROVENANCE / "historical-runs.json").read_text()
    )
    assert len(cases) == 12
    assert len({c["name"] for c in cases}) == 12
    assert all(len(c["reference_sha256"]) == 64 for c in cases)
    assert all(len(c["weavehr_sha256"]) == 64 for c in cases)
    assert all(c["expected"]["Both"] <= c["expected"]["Presence"]
               for c in cases)
    assert all(c["expected"]["Both"] <= c["expected"]["MRD"]
               for c in cases)


def test_archived_configs():
    for dataset in ("mimic", "eicu"):
        config = workflow.ORIGINAL / dataset / "native/configs"
        expected = json.loads(
            (workflow.PROVENANCE / f"{dataset}-config-hashes.json").read_text()
        )
        actual = {
            str(p.relative_to(config)): workflow.sha256(p)
            for p in config.rglob("*") if p.is_file()
            and p.suffix in (".yaml", ".yml")
        }
        assert len(actual) == 1042
        assert actual == expected


def test_comparison_hash():
    expected = (workflow.PROVENANCE / "comparison-sha256.txt").read_text().strip()
    assert workflow.sha256(workflow.FIDELITY / "compare_fidelity.py") == expected


def test_input_hash(tmp_path):
    r = tmp_path / "reference/los/miiv/dyn.parquet"
    w = tmp_path / "native/los/mimic-iv/dyn.parquet"
    for p in (r, w):
        p.parent.mkdir(parents=True)
        p.write_bytes(b"test input")
    cases = [{"name": "test", "dataset": "mimic-iv",
              "reference": str(r.relative_to(tmp_path)),
              "weavehr": str(w.relative_to(tmp_path)),
              "reference_sha256": workflow.sha256(r),
              "weavehr_sha256": workflow.sha256(w)}]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(cases))
    loaded = workflow.load_cases(manifest, tmp_path)
    assert loaded[0]["reference"] == str(r)
    w.write_bytes(b"different input")
    with pytest.raises(ValueError, match="Input hash differs"):
        workflow.load_cases(manifest, tmp_path)


def test_output_protection(tmp_path):
    with pytest.raises(FileExistsError):
        workflow.new_output(tmp_path)
    with pytest.raises(ValueError, match="outside the repository"):
        workflow.new_output(workflow.ROOT / "new-output")


def test_fresh_manifest(tmp_path):
    runs = tmp_path / "runs"
    refs = tmp_path / "references"
    runs.mkdir()
    refs.mkdir()
    output = tmp_path / "inputs.json"
    workflow.fresh_manifest(Namespace(runs=runs, references=refs, output=output))
    cases = json.loads(output.read_text())
    assert len(cases) == 10
    assert {c["name"] for c in cases} == {
        c["name"] for c in json.loads(
            (workflow.PROVENANCE / "historical-runs.json").read_text()
        )
    } - {"eicu-calcium-factor", "aumc-admission-v2"}
    for c in cases:
        assert "expected" in c


def test_compare_workflow(tmp_path, monkeypatch):
    # Test the runner without clinical data or the actual comparator.
    r = tmp_path / "reference/los/miiv/dyn.parquet"
    w = tmp_path / "native/los/mimic-iv/dyn.parquet"
    for p in (r, w):
        p.parent.mkdir(parents=True)
        p.write_bytes(b"test input")
    old = tmp_path / "old.csv"
    old.write_text("concept\n" + "".join(f"c{i}\n" for i in range(48)))
    cases = [{"name": "test", "dataset": "mimic-iv",
              "reference": str(r), "weavehr": str(w),
              "original_metrics": str(old), "expected": {"Both": 48}}]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(cases))
    called = []

    def fake_run(*args, **kwargs):
        assert args[2] == r.parents[2]
        assert args[3] == w.parents[2]
        assert kwargs["env"]["THRESHOLD"] == "1"
        target = args[4]
        target.mkdir()
        (target / "fidelity_metrics.csv").write_bytes(old.read_bytes())
        (target / "paper-summary.csv").write_text("Database,Both\nMIMIC-IV,48\n")

    monkeypatch.setattr(workflow, "run", fake_run)
    monkeypatch.setattr(workflow, "plot", lambda cases, out: called.append(out))
    output = tmp_path / "new"
    workflow.compare(Namespace(input_root=tmp_path, manifest=manifest,
                               verify_history=True, output=output))
    assert called == [output]
    assert (output / "sensitivity-summary.csv").read_text() == (
        "Run,Database,Both\ntest,MIMIC-IV,48\n"
    )


def test_historical_run_names(tmp_path, monkeypatch):
    manifest = workflow.PROVENANCE / "historical-runs.json"
    cases = json.loads(manifest.read_text())
    hashes = {
        tmp_path / case[key]: case[f"{key}_sha256"]
        for case in cases for key in ("reference", "weavehr")
    }

    # Check all original run names without reading clinical data.
    monkeypatch.setattr(workflow, "check_parquet", lambda path: path)
    monkeypatch.setattr(workflow, "sha256", hashes.__getitem__)

    loaded = workflow.load_cases(manifest, tmp_path)
    assert [c["name"] for c in loaded] == [c["name"] for c in cases]


def test_plot_metric_types(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    import polars as pl

    metrics = [
        "value_disagreement_pct",
        "presence_disagreement_pct",
        "mrd_pct",
    ]
    cases = []

    for name, value in [
        ("native", "nan"),
        ("sensitivity", "0.5"),
    ]:
        cases.append({"name": name, "dataset": "aumc"})
        target = tmp_path / name
        target.mkdir()

        header = ",".join(["dataset", "concept", *metrics])
        row = ",".join(["aumc", "test", *([value] * 3)])

        (target / "concept_report.csv").write_text(
            header + "\n" + row + "\n"
        )

    called = []

    def check_plot(data, metric, output):
        assert data.schema[metric] == pl.Float64
        assert data[metric].to_list() == [None, 0.5]
        called.append(metric)

    figures = SimpleNamespace(
        DATASETS={},
        METRICS=metrics,
        plot_heatmap=check_plot,
    )

    monkeypatch.setitem(sys.modules, "plot_fidelity", figures)

    workflow.plot(cases, tmp_path)

    assert called == metrics
