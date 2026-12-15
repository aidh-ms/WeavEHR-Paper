"""Run the sensitivity experiments and compare the results."""

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIDELITY = HERE.parent / "fidelity"
ORIGINAL = HERE / "original"
PROVENANCE = HERE / "provenance"
YAIB_REV = (PROVENANCE / "yaib-commit.txt").read_text().strip()
WEAVEHR_REV = (PROVENANCE / "weavehr-commit.txt").read_text().strip()
DATASETS = {
    "mimic-iv": ("miiv", "mimic-iv"),
    "eicu-crd": ("eicu", "eicu-crd"),
    "aumc": ("aumc", "aumc"),
}
NATIVE = {
    "mimic": ("mimic-iv", "3.1", "mimic/native", WEAVEHR_REV),
    "eicu": ("eicu-crd", "2.0", "eicu/native", WEAVEHR_REV),
    "aumc-1.0.2": ("aumc", "1.0.2", "aumc/native-1.0.2", "08f5da7a"),
    "aumc-1.5.0": ("aumc", "1.5.0", "aumc/native-1.5.0", WEAVEHR_REV),
}
ADJUST = {
    "mimic-sensitivity": ("mimic-iv", HERE / "runners/mimic.py"),
    "eicu-combined": ("eicu-crd", HERE / "runners/eicu.py"),
    "eicu-audit": ("eicu-crd", HERE / "runners/eicu_audit.py"),
    "aumc-rules": ("aumc", ORIGINAL / "aumc/rules/test.py"),
    "aumc-admission-v3": ("aumc", ORIGINAL / "aumc/admission/test.py"),
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(*args, cwd=ROOT, env=None, log=None):
    cmd = [str(x) for x in args]
    print("Running:", *cmd, flush=True)
    if log is None:
        subprocess.run(cmd, cwd=cwd, env=env, check=True)
        return
    with log.open("x") as stream:
        with subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors="replace",
        ) as process:
            for line in process.stdout:
                stream.write(line)
                stream.flush()
                print(line, end="", flush=True)
            status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, cmd)


def directory(path):
    path = Path(path).expanduser().resolve()
    if not path.is_dir():
        raise FileNotFoundError(path)
    return path


def new_output(path):
    path = Path(path).expanduser().resolve()
    if path == ROOT or path.is_relative_to(ROOT):
        raise ValueError("Keep outputs outside the repository")
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def revision(repo, expected):
    head = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    wanted = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", expected + "^{commit}"],
        text=True,
    ).strip()
    if head != wanted:
        raise ValueError(f"Expected {expected} in {repo}, found {head}")
    return head


def yaib_python(yaib):
    yaib = directory(yaib)
    revision(yaib, YAIB_REV)
    python = yaib / ".venv/bin/python"
    if not python.is_file():
        raise FileNotFoundError(python)
    # Local YAIB config changes are allowed, but not changes to the task code.
    run("git", "-C", yaib, "diff", "--quiet", "HEAD", "--",
        "Python/src", "Python/los.py")
    return yaib, python


def check_parquet(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(path)
    return path


def native(args):
    dataset, version, original, commit = NATIVE[args.dataset]
    weavehr = directory(args.weavehr)
    actual = revision(weavehr, commit)
    run("git", "-C", weavehr, "diff", "--quiet", "HEAD")
    yaib, python = yaib_python(args.yaib)
    raw = directory(args.raw)
    configs = ORIGINAL / original / "configs"
    # The archived configs include the local changes used for this run.
    out = new_output(args.output)
    out.mkdir()
    (out / "weavehr-commit.txt").write_text(actual + "\n")
    (out / "yaib-commit.txt").write_text(YAIB_REV + "\n")
    run("uv", "run", "--locked", "weavehr", "build", out / "project",
        f"{dataset}/{version}={raw}", "--config-root", configs,
        cwd=weavehr, log=out / "build.log")
    run(python, "-u", ORIGINAL / original / "run_los.py", out,
        cwd=yaib / "Python", log=out / "yaib.log")
    check_parquet(out / "yaib-results/los" / dataset / "dyn.parquet")


def reference(args):
    yaib = directory(args.yaib)
    data = directory(args.data)
    libs = [str(directory(p)) for p in args.r_library]
    out = new_output(args.output)
    run("bash", FIDELITY / "runners/reference/run_dynamic.sh",
        yaib, args.dataset, data, out,
        env={**os.environ, "R_LIBS_USER": os.pathsep.join(libs)})


def adjust(args):
    dataset, script = ADJUST[args.stage]
    yaib, python = yaib_python(args.yaib)
    native_run = directory(args.native)
    check_parquet(native_run / "yaib-results/los" / dataset / "dyn.parquet")
    out = new_output(args.output)
    if dataset == "aumc":
        directory(native_run / "project")
        if args.stage == "aumc-admission-v3":
            if not args.rules:
                raise ValueError("Set --rules to the AUMC rules run")
            prev = directory(args.rules)
            check_parquet(prev / "yaib-results/los/aumc/dyn.parquet")
            cmd = [native_run, prev, out]
        else:
            cmd = [native_run, out]
    else:
        if not args.raw:
            raise ValueError("Set --raw to the dataset directory")
        cmd = [native_run, out, directory(args.raw)]
        if args.stage == "eicu-audit":
            directory(native_run / "project")
    out.mkdir()
    run(python, "-u", script, *cmd, cwd=yaib / "Python",
        log=out / "sensitivity.log")
    targets = [out]
    if args.stage == "eicu-audit":
        targets = [out / v for v in ("A_assignment_only", "B_rules_only")]
    for target in targets:
        check_parquet(target / "yaib-results/los" / dataset / "dyn.parquet")


def load_cases(manifest, input_root):
    cases = json.loads(Path(manifest).read_text())
    if not isinstance(cases, list) or not cases:
        raise ValueError("The manifest must contain a list of runs")
    seen = set()
    for case in cases:
        name, dataset = case["name"], case["dataset"]
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name) or name in seen:
            raise ValueError(f"Invalid or duplicate run name: {name}")
        seen.add(name)
        for key, alias in zip(("reference", "weavehr"), DATASETS[dataset]):
            path = input_root / Path(case[key]).expanduser()
            if path.parts[-3:] != ("los", alias, "dyn.parquet"):
                raise ValueError(f"Wrong input path for {name}: {path}")
            check_parquet(path)
            expected = case.get(f"{key}_sha256")
            if expected and sha256(path) != expected:
                raise ValueError(f"Input hash differs: {path}")
            case[key] = str(path)
    return cases


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def compare(args):
    input_root = directory(args.input_root)
    expected_script = (PROVENANCE / "comparison-sha256.txt").read_text().strip()
    if sha256(FIDELITY / "compare_fidelity.py") != expected_script:
        raise ValueError("The original comparison script has changed")
    cases = load_cases(args.manifest, input_root)
    if args.verify_history:
        for case in cases:
            old = input_root / case["original_metrics"]
            if not old.is_file():
                raise FileNotFoundError(old)
    out = new_output(args.output)
    out.mkdir()
    summaries = []
    failures = []
    for case in cases:
        target = out / case["name"]
        run("bash", FIDELITY / "run_fidelity.sh",
            Path(case["reference"]).parents[2],
            Path(case["weavehr"]).parents[2], target, case["dataset"],
            env={**os.environ, "PYTHON": sys.executable, "THRESHOLD": "1",
                 "MPLBACKEND": "Agg"})
        rows = read_csv(target / "paper-summary.csv")
        if len(rows) != 1:
            raise ValueError(f"Expected one dataset: {target}")
        if len(read_csv(target / "fidelity_metrics.csv")) != 48:
            raise ValueError(f"Expected 48 concepts: {target}")
        row = rows[0]
        summaries.append({"Run": case["name"], **row})
        for key, expected in case.get("expected", {}).items():
            if int(row[key]) != expected:
                failures.append(f"{case['name']}: {key} != {expected}")
        if args.verify_history:
            old = input_root / case["original_metrics"]
            if sha256(old) != sha256(target / "fidelity_metrics.csv"):
                failures.append(f"{case['name']}: CSV differs from original")
            else:
                print(f"PASS: {case['name']} — byte-identical", flush=True)
    write_csv(out / "sensitivity-summary.csv", summaries)
    (out / "run-manifest.json").write_text(json.dumps(cases, indent=2) + "\n")
    if failures:
        raise ValueError("\n".join(failures))
    plot(cases, out)
    print("Results:", out)


def plot(cases, out):
    # Use the same heatmap code, with experiment names instead of databases.
    os.environ.setdefault("MPLBACKEND", "Agg")
    sys.path.insert(0, str(FIDELITY))
    import polars as pl
    import plot_fidelity as figures

    labels = {
        "mimic-native": "Native", "mimic-sensitivity": "Sensitivity",
        "eicu-native": "Native", "eicu-combined": "Combined",
        "eicu-assignment-only": "Assignment\nonly",
        "eicu-rules-only": "Rules\nonly",
        "eicu-calcium-factor": "Calcium\nfactor",
        "aumc-native-1.0.2": "Native\n1.0.2",
        "aumc-native-1.5.0": "Native\n1.5.0",
        "aumc-rules": "Rules", "aumc-admission-v2": "Admission\nv2",
        "aumc-admission-v3": "Admission\nv3",
    }
    for dataset in dict.fromkeys(c["dataset"] for c in cases):
        selected = [c for c in cases if c["dataset"] == dataset]
        frames = [
            pl.read_csv(
                out / c["name"] / "concept_report.csv",
                schema_overrides={
                    metric: pl.Float64 for metric in figures.METRICS
                },
                null_values=["nan", "NaN"],
            )
            .with_columns(pl.lit(c["name"]).alias("dataset"))
            for c in selected
        ]
        data = pl.concat(frames)
        dest = out / "figures" / dataset
        dest.mkdir(parents=True)
        old = figures.DATASETS
        figures.DATASETS = {
            c["name"]: labels.get(c["name"], c["name"]) for c in selected
        }
        try:
            for metric in figures.METRICS:
                figures.plot_heatmap(data, metric, dest)
        finally:
            figures.DATASETS = old


def fresh_manifest(args):
    runs = directory(args.runs)
    refs = directory(args.references)
    out = new_output(args.output)
    stages = [
        ("mimic-native", "mimic-iv", "mimic-native"),
        ("mimic-sensitivity", "mimic-iv", "mimic-sensitivity"),
        ("eicu-native", "eicu-crd", "eicu-native"),
        ("eicu-combined", "eicu-crd", "eicu-combined"),
        ("eicu-assignment-only", "eicu-crd", "eicu-audit/A_assignment_only"),
        ("eicu-rules-only", "eicu-crd", "eicu-audit/B_rules_only"),
        ("aumc-native-1.0.2", "aumc", "aumc-native-1.0.2"),
        ("aumc-native-1.5.0", "aumc", "aumc-native-1.5.0"),
        ("aumc-rules", "aumc", "aumc-rules"),
        ("aumc-admission-v3", "aumc", "aumc-admission-v3"),
    ]
    records = []
    expected = {c["name"]: c["expected"] for c in json.loads(
        (PROVENANCE / "historical-runs.json").read_text()
    )}
    for name, dataset, sub in stages:
        r, w = DATASETS[dataset]
        records.append({"name": name, "dataset": dataset,
                        "reference": str(refs / r / "yaib-results/los" / r / "dyn.parquet"),
                        "weavehr": str(runs / sub / "yaib-results/los" / w / "dyn.parquet"),
                        "expected": expected[name]})
    with out.open("x") as stream:
        json.dump(records, stream, indent=2)
        stream.write("\n")
    print("Manifest:", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("native")
    p.add_argument("--dataset", choices=NATIVE, required=True)
    for name in ("weavehr", "yaib", "raw", "output"):
        p.add_argument("--" + name, required=True)
    p.set_defaults(func=native)
    p = sub.add_parser("reference")
    p.add_argument("--dataset", choices=("miiv", "eicu", "aumc"), required=True)
    for name in ("yaib", "data", "output"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--r-library", action="append", required=True)
    p.set_defaults(func=reference)
    p = sub.add_parser("adjust")
    p.add_argument("--stage", choices=ADJUST, required=True)
    for name in ("yaib", "native", "output"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--raw")
    p.add_argument("--rules")
    p.set_defaults(func=adjust)
    p = sub.add_parser("compare")
    p.add_argument("--input-root", required=True)
    p.add_argument("--manifest", default=PROVENANCE / "historical-runs.json")
    p.add_argument("--output", required=True)
    p.add_argument("--verify-history", action="store_true")
    p.set_defaults(func=compare)
    p = sub.add_parser("fresh-manifest")
    for name in ("runs", "references", "output"):
        p.add_argument("--" + name, required=True)
    p.set_defaults(func=fresh_manifest)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
