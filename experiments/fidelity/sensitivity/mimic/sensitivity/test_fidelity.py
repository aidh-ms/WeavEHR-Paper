from pathlib import Path
import sys
import polars as pl

root = Path(sys.argv[1])
test = Path(sys.argv[2])
raw = Path.home() / "physionet.org/files/mimiciv/3.1"

dyn = pl.read_parquet(
    root / "yaib-results/los/mimic-iv/dyn.parquet"
)

keys = ["stay_id", "time"]

stays = pl.read_csv(
    raw / "icu/icustays.csv.gz",
    try_parse_dates=True
).select(
    "subject_id",
    "stay_id",
    pl.col("hadm_id").alias("icu_hadm"),
    "intime",
    "outtime"
).join(
    dyn.select("stay_id").unique(),
    on="stay_id",
    how="semi"
)

def read_events(path, ids, value_col):
    return (
        pl.scan_csv(path, infer_schema=False)
        .filter(pl.col("itemid").is_in(
            [str(x) for x in ids]
        ))
        .select(
            pl.col("subject_id").cast(pl.Int64),
            pl.col("hadm_id").cast(pl.Int64),
            pl.col("itemid").cast(pl.Int64),
            pl.col("charttime").str.to_datetime(),
            pl.col(value_col)
              .cast(pl.Float64, strict=False)
              .fill_nan(None).alias("value")
        )
        .filter(pl.col("value").is_not_null())
        .collect(engine="streaming")
    )

def assign_stays(events):
    return (
        events.lazy().join(
            stays.lazy(), on="subject_id"
        )
        .filter(
            (pl.col("charttime") >= pl.col("intime"))
            & (pl.col("charttime") <= pl.col("outtime"))
        )
        .with_columns(
            time=(
                (pl.col("charttime") - pl.col("intime"))
                .dt.total_microseconds() // 3600000000
            )
        )
        .filter(pl.col("time").is_between(0, 168))
        .collect(engine="streaming")
    )

print("Loading laboratory events", flush=True)

labs = assign_stays(read_events(
    raw / "hosp/labevents.csv.gz",
    [50883, 50821, 50817],
    "valuenum"
))

print("Loading chart events", flush=True)

charts = assign_stays(read_events(
    raw / "icu/chartevents.csv.gz",
    [220277, 220227, 226253],
    "valuenum"
))

print("Loading output events", flush=True)

urine_ids = [
    226557, 226558, 226559, 226560,
    226561, 226563, 226564, 226565,
    226566, 226567, 226584
]

outputs = assign_stays(read_events(
    raw / "icu/outputevents.csv.gz",
    urine_ids + [227510],
    "value"
))

def select_ids(events, ids):
    return events.filter(pl.col("itemid").is_in(ids))

def limits(events, low, high):
    return events.filter(
        pl.col("value").is_between(low, high)
    )

def matching_admission(events):
    return events.filter(
        pl.col("hadm_id") == pl.col("icu_hadm")
    )

def aggregate(events, name, use_sum=False):
    v = pl.col("value")
    v = v.sum() if use_sum else v.median()
    return events.group_by(keys).agg(v.alias(name))

def control(name, reconstructed):
    c = dyn.select(
        *keys, pl.col(name).alias("original")
    ).join(reconstructed, on=keys, how="left")

    a = pl.col("original").fill_nan(None)
    b = pl.col(name).fill_nan(None)

    print("CONTROL:", name)
    print(c.select(
        (a.is_not_null() | b.is_not_null())
            .sum().alias("nonempty"),
        (a.is_not_null() != b.is_not_null())
            .sum().alias("presence_diff"),
        (
            (a-b).abs() > 1e-6 + 0.001*a.abs()
        ).fill_null(False).sum().alias("value_diff")
    ))

bili = select_ids(labs, [50883])
po2 = select_ids(labs, [50821])
spo2 = select_ids(charts, [220277])

all_o2 = pl.concat([
    charts,
    matching_admission(select_ids(labs, [50817]))
])

specs = [
    (
        "bilirubin_direct",
        limits(bili, 0, 50),
        limits(matching_admission(bili), 0, 50),
        False
    ),
    (
        "oxygen_saturation",
        spo2,
        limits(all_o2, 50, 100),
        False
    ),
    (
        "O2_partial_pressure",
        po2,
        limits(matching_admission(po2), 40, 600),
        False
    ),
    (
        "urine_output",
        select_ids(outputs, urine_ids),
        limits(outputs, 0, 2000),
        True
    ),
]

result = dyn

for name, native, adjusted, use_sum in specs:
    print("Testing:", name, flush=True)

    control(name, aggregate(native, name, use_sum))

    replacement = aggregate(adjusted, name, use_sum)

    result = result.drop(name).join(
        replacement, on=keys, how="left"
    )

assert result.height == dyn.height

target = test / "yaib-results/los/mimic-iv"
target.mkdir(parents=True, exist_ok=True)

result.select(dyn.columns).write_parquet(
    target / "dyn.parquet"
)

print("SENSITIVITY_DATA_COMPLETE", flush=True)
