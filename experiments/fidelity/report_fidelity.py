"""Generate concept reports and paper summaries from aggregate fidelity metrics."""

import argparse
import csv
import math
from pathlib import Path


DATASETS = {
    "eicu-crd": "eICU-CRD",
    "mimic-iv": "MIMIC-IV",
    "hirid": "HiRID",
    "aumc": "AUMCdb",
    "eicu-demo": "eICU Demo",
}


def percent(numerator, denominator):
    return 100 * numerator / denominator if denominator else math.nan


def numeric(value):
    return float(value) if value else math.nan


def below(value, threshold):
    return math.isfinite(value) and value < threshold


def concordance_status(presence, mrd, threshold=1.0):
    values = (presence, mrd)

    if any(math.isfinite(v) and v >= threshold for v in values):
        return "REVIEW"

    if not all(math.isfinite(v) for v in values):
        return "UNDEFINED"

    return "PASS"


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate_report(metrics_paths, output, threshold=1.0):
    """Generate concept-level reports and dataset-level paper summaries."""
    rows = []

    for path in metrics_paths:
        with Path(path).open(newline="", encoding="utf-8") as stream:
            rows.extend(csv.DictReader(stream))

    if not rows:
        raise ValueError("No fidelity metrics found")

    keys = [(row["dataset"], row["concept"]) for row in rows]

    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate dataset/concept entries")

    reports = []

    for row in rows:
        presence = numeric(row["presence_disagreement_pct"])
        mrd = numeric(row["mrd_pct"])

        disagreement = percent(
            int(row["buckets_different"]),
            int(row["buckets_both_value"]),
        )

        reports.append({
            "dataset": row["dataset"],
            "concept": row["concept"],
            "value_disagreement_pct": disagreement,
            "presence_disagreement_pct": presence,
            "mrd_pct": mrd,
            "status": concordance_status(presence, mrd, threshold),
        })

    reports.sort(key=lambda row: (row["dataset"], row["concept"]))

    summaries = []

    for dataset, name in DATASETS.items():
        selected = [row for row in rows if row["dataset"] == dataset]
        evaluated = [row for row in reports if row["dataset"] == dataset]

        if not selected:
            continue

        shared = sum(int(row["buckets_both_value"]) for row in selected)
        total = sum(int(row["buckets_total"]) for row in selected)
        something = sum(int(row["buckets_something"]) for row in selected)

        one_sided = sum(
            int(row["buckets_weavehr_only"]) + int(row["buckets_ricu_only"])
            for row in selected
        )

        summaries.append({
            "Database": name,
            "Shared buckets": f"{shared:,} ({percent(shared, total):.2f}%)",
            "Presence dis. (%)": f"{percent(one_sided, something):.2f}",
            "Presence": sum(
                below(row["presence_disagreement_pct"], threshold)
                for row in evaluated
            ),
            "MRD": sum(
                below(row["mrd_pct"], threshold)
                for row in evaluated
            ),
            "Both": sum(row["status"] == "PASS" for row in evaluated),
        })

    output = Path(output)

    write_csv(output, reports)
    write_csv(output.parent / "paper-summary.csv", summaries)

    return reports, summaries


def main():
    parser = argparse.ArgumentParser(
        description="Generate aggregate fidelity reports"
    )
    parser.add_argument("--metrics", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=1.0)
    args = parser.parse_args()

    if not math.isfinite(args.threshold) or args.threshold <= 0:
        parser.error("--threshold must be positive and finite")

    _, summaries = generate_report(
        args.metrics,
        args.output,
        args.threshold,
    )

    for row in summaries:
        print(
            f"{row['Database']}: "
            f"Presence={row['Presence']}, "
            f"MRD={row['MRD']}, "
            f"Both={row['Both']}"
        )

    print(f"Concept report: {args.output}")
    print(f"Paper summary: {args.output.parent / 'paper-summary.csv'}")


if __name__ == "__main__":
    main()
