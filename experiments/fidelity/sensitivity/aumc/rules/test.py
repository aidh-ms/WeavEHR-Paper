import sys
from pathlib import Path
import numpy as np
import polars as pl

native, test = map(Path, sys.argv[1:])

sys.path.insert(0, str(Path.cwd()))

from src import conf
from src import weavehr as backend

conf["weavehr_project_path"] = str(native / "project")

original = pl.read_parquet(
    native / "yaib-results/los/aumc/dyn.parquet"
)

keys = ["stay_id", "time"]
grid = original.select(keys)

# concept, native IDs, RICU IDs,
# native factor, RICU factor, RICU min/max

specs = [
    ("bilirubin_direct",
     [18361], [6812], .058467, 1, 0, 50),
    ("calcium_ionized",
     [8915,9560,9561,10267],
     [6815,8915,9560,9561,10267], 1,1,.5,2),
    ("creatine_kinase_MB",
     [10413], [6824], 1,.2,0,None),
    ("chloride",
     [6819,9558,9930,14413], [9930], 1,1,80,130),
    ("fibrinogen",
     [9989,10175], [6776,9989,10175],
     100,100,0,1500),
    ("fraction_of_inspired_oxygen",
     [8869,9664,12279,16245], [12279],
     1,1,21,100),
    ("prothrombin_time_international_normalized_ratio",
     [11893,11894], [11893], 1,1,None,None),
    ("mean_corpuscular_hemoglobin",
     [6782,11679], [11679], .016113,.016113,0,None),
    ("mean_corpuscular_hemoglobin_concentration",
     [6783,11910,18666], [18666], 1.611,1.611,20,50),
    ("mean_corpuscular_volume",
     [6784,9968], [9968], 1,1,50,150),
    ("methemoglobin",
     [7004,11692,14412], [11692], 1,1,0,100),
    ("CO2_partial_pressure",
     [6846,9990,21213], [6846,9990,21213],
     1,1,10,150),
    ("O2_partial_pressure",
     [7433,9996,21214], [7433,9996,21214],
     1,1,40,600),
    ("partial_thromboplastin_time",
     [6771,11944,11945,17982], [17982],
     1,1,0,None),
    ("temperature",
     [8658,13058,13060,13061,13062,13952,14047,16110],
     [8658,8659,8662,11889,13058,13059,
      13060,13061,13062,13063,13952,16110],
     1,1,32,42),
    ("troponin_t",
     [8115,10407], [10407], 1,1,0,None),
]

ids = sorted({
    i for s in specs for i in s[1] + s[2]
})

raw = (
    backend._scan("aumc", events="NUMERIC")
    .select(
        "subject_id",
        "time",
        "numeric_value",
        itemid=pl.col("code")
            .str.extract(r"(?:^|//)(\d+)(?:$|//)", 1)
            .cast(pl.Int64, strict=False),
    )
    .filter(pl.col("itemid").is_in(ids))
    .drop_nulls("numeric_value")
    .collect()
)

assert raw.height > 0, "No matching extracted events"

print("Selected raw events:", raw.height, flush=True)

width = backend._width(None)

def aggregate(rows, value, lower=None, upper=None):
    rows = rows.with_columns(value.alias("v"))

    if lower is not None:
        rows = rows.filter(pl.col("v") >= lower)

    if upper is not None:
        rows = rows.filter(pl.col("v") <= upper)

    hourly = (
        backend._in_stays(rows.lazy(), "aumc", width)
        .group_by(keys)
        .agg(pl.col("v").median())
        .collect()
        .cast({
            k: grid.schema[k] for k in keys
        })
    )

    return grid.join(
        hourly,
        on=keys,
        how="left",
        maintain_order="left",
    )["v"]

result = original.clone()
controls = []

for name, nids, rids, nf, rf, lo, hi in specs:

    print("Testing:", name, flush=True)

    value = pl.col("numeric_value") * nf

    if name in [
        "CO2_partial_pressure",
        "O2_partial_pressure",
    ]:
        value = (
            pl.when(pl.col("itemid").is_in([21213,21214]))
            .then(pl.col("numeric_value") * 7.50062)
            .otherwise(pl.col("numeric_value"))
        )

    control = aggregate(
        raw.filter(pl.col("itemid").is_in(nids)),
        value.cast(pl.Float32),
    )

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

    valid = presence_errors == 0 and value_errors == 0

    controls.append({
        "concept": name,
        "presence_errors": presence_errors,
        "value_errors": value_errors,
        "control_pass": valid,
    })

    print(controls[-1], flush=True)

    if not valid:
        print("SKIPPED: native control failed", flush=True)
        continue

    adjusted = aggregate(
        raw.filter(pl.col("itemid").is_in(rids)),
        pl.col("numeric_value") * rf,
        lo,
        hi,
    )

    result = result.with_columns(
        adjusted.cast(expected.dtype).alias(name)
    )

pl.DataFrame(controls).write_csv(
    test / "native-controls.csv"
)

out = test / "yaib-results/los/aumc"
out.mkdir(parents=True, exist_ok=True)

result.write_parquet(out / "dyn.parquet")

print("SENSITIVITY_DATA_COMPLETE", flush=True)
