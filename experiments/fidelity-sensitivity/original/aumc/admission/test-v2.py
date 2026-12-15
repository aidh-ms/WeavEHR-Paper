import sys
from pathlib import Path
import numpy as np
import polars as pl

native, prev, test = map(Path, sys.argv[1:])

sys.path.insert(0, str(Path.cwd()))

from src import conf
from src import weavehr as backend

conf["weavehr_project_path"] = str(native / "project")

original = pl.read_parquet(
    prev / "yaib-results/los/aumc/dyn.parquet"
)

keys = ["stay_id", "time"]
grid = original.select(keys)

specs = [
    ("band_form_neutrophils",
     [6796,11586], 1, None, None),
    ("mean_corpuscular_hemoglobin",
     [11679], .016113, 0, None),
    ("mean_corpuscular_volume",
     [9968], 1, 50, 150),
]

raw = (
    backend._scan(
        "aumc",
        events="NUMERIC",
        extension=["admissionid"],
    )
    .select(
        "subject_id",
        "time",
        "admissionid",
        "numeric_value",
        itemid=pl.col("code")
            .str.extract(r"^(\d+)(?:$|//)", 1)
            .cast(pl.Int64, strict=False),
    )
    .filter(
        pl.col("itemid").is_in(
            [6796,11586,11679,9968]
        )
    )
    .drop_nulls("numeric_value")
    .collect()
)

width = backend._width(None)
result = original.clone()
audit = []

def aggregate(rows):
    hourly = (
        rows.group_by(keys)
        .agg(pl.col("v").median())
        .collect()
        .cast({k: grid.schema[k] for k in keys})
    )

    return grid.join(
        hourly,
        on=keys,
        how="left",
        maintain_order="left",
    )["v"]

for name, ids, factor, lo, hi in specs:

    print("\nTESTING:", name, flush=True)

    rows = (
        raw.filter(pl.col("itemid").is_in(ids))
        .with_columns(
            v=pl.col("numeric_value") * factor
        )
    )

    if lo is not None:
        rows = rows.filter(pl.col("v") >= lo)

    if hi is not None:
        rows = rows.filter(pl.col("v") <= hi)

    assigned = backend._in_stays(
        rows.lazy(), "aumc", width
    ).collect()

    control = aggregate(assigned.lazy())
    expected = original[name]

    presence_errors = int(
        (control.is_null() != expected.is_null()).sum()
    )

    equal = np.isclose(
        control.to_numpy(),
        expected.to_numpy(),
        rtol=.001,
        atol=1e-6,
        equal_nan=True,
    )

    value_errors = int(
        ((~equal)
         & control.is_not_null().to_numpy()
         & expected.is_not_null().to_numpy()).sum()
    )

    print({
        "concept": name,
        "presence_errors": presence_errors,
        "value_errors": value_errors,
        "control_only": int(
            (control.is_not_null()
             & expected.is_null()).sum()
        ),
        "original_only": int(
            (control.is_null()
             & expected.is_not_null()).sum()
        ),
    }, flush=True)

    if presence_errors or value_errors:
        print("CONTROL FAILED:", name, flush=True)

        print("Extracted events by item:")
        print(rows.group_by("itemid").len())

        actual = backend._scan("aumc", name)

        print("Actual concept schema:")
        print(actual.collect_schema())

        direct = backend._in_stays(
            actual.select(
                "subject_id",
                "time",
                v=pl.col("numeric_value")
            ).drop_nulls("v"),
            "aumc",
            width,
        )

        direct_control = aggregate(direct)

        print("Direct concept presence errors:",
              int((direct_control.is_null()
                   != expected.is_null()).sum()))

        audit.append({
            "concept": name,
            "control_presence_errors": presence_errors,
            "control_value_errors": value_errors,
            "assigned_events": assigned.height,
            "cross_admission_events": None,
            "removed_buckets": None,
        })

        continue

    same_admission = assigned.filter(
        pl.col("admissionid") == pl.col("stay_id")
    )

    adjusted = aggregate(same_admission.lazy())

    info = {
        "concept": name,
        "control_presence_errors": presence_errors,
        "control_value_errors": value_errors,
        "assigned_events": assigned.height,
        "cross_admission_events":
            assigned.height - same_admission.height,
        "removed_buckets": int(
            (control.is_not_null()
             & adjusted.is_null()).sum()
        ),
    }

    print(info, flush=True)
    audit.append(info)

    result = result.with_columns(
        adjusted.cast(expected.dtype).alias(name)
    )

pl.DataFrame(audit).write_csv(
    test / "admission-audit.csv"
)

out = test / "yaib-results/los/aumc"
out.mkdir(parents=True, exist_ok=True)

result.write_parquet(out / "dyn.parquet")
