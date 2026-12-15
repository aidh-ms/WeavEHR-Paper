import sys
from pathlib import Path
import polars as pl

root = Path(sys.argv[1])
test = Path(sys.argv[2])
raw = Path.home() / "physionet.org/files/eicu-crd/2.0"

dyn = pl.read_parquet(
    root / "yaib-results/los/eicu-crd/dyn.parquet"
)

keys = ["stay_id", "time"]

def source(filename, offset, value, extra):
    lf = pl.scan_csv(
        raw / filename, infer_schema=False
    )
    lf = lf.rename({
        c: c.lower() for c in lf.collect_schema().names()
    })
    return lf.select(
        pl.col("patientunitstayid")
          .cast(pl.Int64).alias("stay_id"),
        (pl.col(offset).cast(pl.Int64, strict=False)
         // 60).alias("time"),
        pl.col(value).alias("text"),
        pl.col(offset).cast(pl.Int64).alias("offset"),
        *[pl.col(c) for c in extra]
    )

def numeric(expr):
    return expr.cast(
        pl.Float32, strict=False
    ).fill_nan(None)

def with_value(lf, expr):
    return lf.with_columns(
        numeric(expr).alias("value")
    ).filter(pl.col("value").is_not_null())

def limits(lf, low, high):
    return lf.filter(
        pl.col("value").is_between(low, high)
    )

def combine(*frames):
    return pl.concat([
        f.select(*keys, "offset", "value") for f in frames
    ])

def aggregate(lf, name, use_sum=False):
    v = pl.col("value")
    v = v.sum() if use_sum else v.median()
    return lf.group_by(keys).agg(
        v.cast(dyn.schema[name]).alias(name)
    ).collect(engine="streaming")

print("Loading laboratory events", flush=True)

lab = source(
    "lab.csv.gz",
    "labresultoffset",
    "labresult",
    ["labname", "labmeasurenameinterface",
     "labmeasurenamesystem", "labresulttext"]
).filter(
    pl.col("labname").is_in([
        "ionized calcium", "magnesium",
        "paO2", "FiO2"
    ])
)

lab = lab.with_columns(
    numeric(pl.col("text")).alias("value")
).collect().lazy()

def laboratory(name):
    return lab.filter(pl.col("labname") == name)

unit = (
    pl.col("labmeasurenameinterface")
    .str.to_lowercase().fill_null("")
)

cai = laboratory("ionized calcium")
mg = laboratory("magnesium")
po2 = laboratory("paO2")
fio_lab = laboratory("FiO2")
v = pl.col("value")

mg_native = mg.with_columns(
    pl.when(unit == "meq/l")
    .then(v * 1.215)
    .otherwise(v).alias("value")
)

mg_ricu = mg.with_columns(
    pl.when(unit == "meq/l")
    .then(v / 1.215)
    .otherwise(v).alias("value")
)

print("Loading respiratory events", flush=True)

resp = source(
    "respiratoryCharting.csv.gz",
    "respchartoffset",
    "respchartvalue",
    ["respchartvaluelabel"]
).filter(
    pl.col("respchartvaluelabel") == "FiO2"
).collect().lazy()

raw_numeric = numeric(pl.col("text"))
percent_numeric = numeric(
    pl.col("text").str.strip_chars(" %")
)

resp_native = with_value(
    resp,
    pl.when(raw_numeric.is_null())
    .then(percent_numeric)
    .when(raw_numeric.is_between(0.2, 1))
    .then(raw_numeric * 100)
    .otherwise(raw_numeric)
)

resp_ricu = with_value(resp, percent_numeric)

fio_lab_native = fio_lab.filter(
    ~unit.str.contains(
        r"^\s*(?:l\s*/\s*min|mm\s*(?:hg|\(hg\)))\s*$"
    )
).with_columns(
    pl.when(v.is_null())
    .then(numeric(pl.col("labresulttext").str.strip_chars(" %")))
    .when(v.is_between(0.2, 1))
    .then(v * 100)
    .otherwise(v).alias("value")
)

fio_lab_ricu = fio_lab.filter(
    ~unit.str.contains(r"mm\(hg\)")
)

print("Loading temperature events", flush=True)

monitor = source(
    "vitalPeriodic.csv.gz",
    "observationoffset",
    "temperature",
    []
)

monitor = with_value(
    monitor, pl.col("text")
).collect().lazy()

nurse = source(
    "nurseCharting.csv.gz",
    "nursingchartoffset",
    "nursingchartvalue",
    [
        "nursingchartcelltypecat",
        "nursingchartcelltypevallabel",
        "nursingchartcelltypevalname"
    ]
).filter(
    pl.col("nursingchartcelltypevalname").is_in([
        "Temperature (C)", "Temperature (F)"
    ])
)

nurse = with_value(
    nurse, pl.col("text")
).collect().lazy()

nurse_c = nurse.filter(
    pl.col("nursingchartcelltypevalname")
    == "Temperature (C)"
)

nurse_f = nurse.filter(
    pl.col("nursingchartcelltypevalname")
    == "Temperature (F)"
)

def convert_temperature(lf):
    return lf.with_columns(
        pl.when(v > 50)
        .then((v - 32) * 5 / 9)
        .otherwise(v).alias("value")
    )

temp_native = combine(
    convert_temperature(monitor),
    convert_temperature(nurse_c.filter(
        (pl.col("nursingchartcelltypecat") == "Vital Signs")
        & (
            pl.col("nursingchartcelltypevallabel")
            == "Temperature"
        )
    ))
)

temp_ricu = combine(
    monitor,
    nurse_c,
    nurse_f.with_columns(
        ((v - 32) * 5 / 9).alias("value")
    )
)

print("Loading urine events", flush=True)


urine = source(
    "intakeOutput.csv.gz",
    "intakeoutputoffset",
    "cellvaluenumeric",
    ["celllabel", "cellpath"]
)

label = pl.col("celllabel")
path = pl.col("cellpath")

native_pattern = (
    r"(?:\|Urine$|\|URINE CATHETER$|"
    r"\|(?i:[^|]*catheter[^|]+output[^|]*"
    r"|[^|]*output[^|]+catheter[^|]*)$)"
)

urine_native = with_value(
    urine.filter(path.str.contains(native_pattern)),
    pl.col("text")
).collect().lazy()

urine_ricu = with_value(
    urine.filter(
        label.is_in(["Urine", "URINE CATHETER"])
        | label.str.contains(
            r"(?i)catheter.+output|output.+catheter"
        )
    ),
    pl.col("text")
).collect().lazy()

specs = [
    (
        "calcium_ionized",
        cai, limits(cai, 0.5, 2), False
    ),
    (
        "magnesium",
        mg_native, limits(mg_ricu, 0.5, 5), False
    ),
    (
        "O2_partial_pressure",
        po2, limits(po2, 40, 600), False
    ),
    (
        "fraction_of_inspired_oxygen",
        combine(resp_native, fio_lab_native),
        limits(
            combine(resp_ricu, fio_lab_ricu),
            21, 100
        ),
        False
    ),
    (
        "temperature",
        temp_native, limits(temp_ricu, 32, 42), False
    ),
    (
        "urine_output",
        urine_native, limits(urine_ricu, 0, 2000), True
    ),
]

print("CALCIUM UNIT AUDIT", flush=True)

patients = pl.scan_csv(
    raw / "patient.csv.gz",
    infer_schema=False
).select(
    pl.col("patientunitstayid").cast(pl.Int64)
      .alias("stay_id"),
    "hospitalid"
)

calcium = cai.filter(v.is_not_null()).join(
    patients, on="stay_id"
)

def unit_stats(lf, groups):
    return lf.group_by(groups).agg(
        pl.len().alias("n"),
        v.median().alias("median"),
        v.quantile(0.25).alias("q25"),
        v.quantile(0.75).alias("q75"),
        v.is_between(0.5, 2).sum()
          .alias("within_ricu_range"),
        (v / 4.0078).is_between(0.5, 2).sum()
          .alias("within_range_after_conversion")
    ).sort("n", descending=True).collect()

units = [
    "labmeasurenamesystem",
    "labmeasurenameinterface"
]

summary = unit_stats(calcium, units)
print(summary)
summary.write_csv(test / "calcium_units.csv")

hospitals = unit_stats(
    calcium, ["hospitalid", *units]
)
hospitals.write_csv(
    test / "calcium_by_hospital.csv"
)

print(hospitals.head(30))

print("RECONSTRUCTING NATIVE ICU WINDOWS", flush=True)

base = (
    root / "project/datasets/eicu-crd/2.0"
    / "extraction/data/patient"
)

starts = pl.scan_parquet(
    base / "ICU_ADMISSION.parquet"
).group_by("subject_id", "stay_id").agg(
    pl.col("time").min().alias("start")
)

ends = pl.scan_parquet(
    base / "ICU_DISCHARGE.parquet"
).group_by("stay_id").agg(
    pl.col("time").max().alias("end")
)

stays = starts.join(ends, on="stay_id").collect()

origins = stays.select(
    pl.col("stay_id").alias("source_stay_id"),
    "subject_id",
    pl.col("start").alias("source_start")
)

targets = stays.join(
    dyn.select("stay_id").unique(),
    on="stay_id", how="semi"
)

def bucket(lf, name, use_sum, native_stay):
    rows = lf.select(
        "stay_id", "time", "offset", "value"
    ).drop_nulls("value")

    if native_stay:
        rows = (
            rows.drop("time")
            .rename({"stay_id": "source_stay_id"})
            .join(origins.lazy(), on="source_stay_id")
            .with_columns(
                event_time=pl.col("source_start")
                + pl.duration(minutes=pl.col("offset"))
            )
            .join(targets.lazy(), on="subject_id")
            .filter(
                pl.col("event_time").is_between(
                    "start", "end"
                )
            )
            .with_columns(
                time=(
                    (pl.col("event_time") - pl.col("start"))
                    .dt.total_microseconds()
                    // 3600000000
                )
            )
        )

    x = pl.col("value")
    agg = x.sum() if use_sum else x.median()

    return (
        rows.filter(pl.col("time").is_between(0, 168))
        .group_by(keys)
        .agg(agg.cast(dyn.schema[name]).alias(name))
        .collect(engine="streaming")
    )

variants = {
    "A_assignment_only": dyn.lazy(),
    "B_rules_only": dyn.lazy(),
}

controls = []

for name, native, adjusted, use_sum in specs:
    print("AUDITING:", name, flush=True)

    reconstruction = bucket(
        native, name, use_sum, True
    )

    check = dyn.select(
        *keys, pl.col(name).alias("original")
    ).join(reconstruction, on=keys, how="left")

    a = pl.col("original").fill_nan(None)
    b = pl.col(name).fill_nan(None)

    stats = check.select(
        (a.is_not_null() | b.is_not_null())
            .sum().alias("nonempty"),
        (a.is_not_null() != b.is_not_null())
            .sum().alias("presence_diff"),
        ((a-b).abs() > 1e-6 + 0.001*a.abs())
            .fill_null(False).sum().alias("value_diff")
    ).to_dicts()[0]

    controls.append({"concept": name, **stats})
    print("CONTROL:", stats, flush=True)

    for variant, events, native_stay in [
        ("A_assignment_only", native, False),
        ("B_rules_only", adjusted, True),
    ]:
        replacement = bucket(
            events, name, use_sum, native_stay
        )

        variants[variant] = (
            variants[variant].drop(name)
            .join(replacement.lazy(), on=keys, how="left")
        )

pl.DataFrame(controls).write_csv(
    test / "native_controls.csv"
)

for name, lf in variants.items():
    target = test / name / "yaib-results/los/eicu-crd"
    target.mkdir(parents=True, exist_ok=True)

    result = lf.select(dyn.columns).collect()
    assert result.height == dyn.height
    result.write_parquet(target / "dyn.parquet")

print("AUDIT_DATA_COMPLETE", flush=True)
