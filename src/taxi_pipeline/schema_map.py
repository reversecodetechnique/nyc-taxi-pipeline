"""
Canonical schema for yellow taxi trips + logic to harmonize any given month's
raw columns into it. TLC has renamed/added columns over the years:
  - pickup/dropoff datetime columns are named tpep_pickup_datetime /
    tpep_dropoff_datetime for yellow cabs across all known years, but we still
    guard against variants defensively.
  - congestion_surcharge: absent pre ~2019-01/02, present after.
  - airport_fee / Airport_fee: absent pre-2021, casing changed between 2021 and
    2023 vintage files.
  - store_and_fwd_flag, improvement_surcharge: present in all three target years
    but we still guard for absence.

Strategy: define CANONICAL_COLUMNS with an expected dtype. For each raw
dataframe, rename known synonyms to canonical names (case-insensitive match),
then add any missing canonical columns as all-null, then cast dtypes. This
means a new month with a slightly different column set never crashes ingest --
it just produces nulls in whatever columns it lacks, which the profiler will
then surface honestly.
"""

import pandas as pd

# canonical_name -> pandas dtype target
CANONICAL_COLUMNS = {
    "VendorID": "Int64",
    "pickup_datetime": "datetime64[ns]",
    "dropoff_datetime": "datetime64[ns]",
    "passenger_count": "Int64",
    "trip_distance": "float64",
    "RatecodeID": "Int64",
    "store_and_fwd_flag": "string",
    "PULocationID": "Int64",
    "DOLocationID": "Int64",
    "payment_type": "Int64",
    "fare_amount": "float64",
    "extra": "float64",
    "mta_tax": "float64",
    "tip_amount": "float64",
    "tolls_amount": "float64",
    "improvement_surcharge": "float64",
    "total_amount": "float64",
    "congestion_surcharge": "float64",
    "airport_fee": "float64",
}

# raw_name (any case) -> canonical name. Extend this as new vintages surface
# new spellings -- this is the ONLY place that should need editing for a
# rename-only schema change.
SYNONYMS = {
    "tpep_pickup_datetime": "pickup_datetime",
    "tpep_dropoff_datetime": "dropoff_datetime",
    "lpep_pickup_datetime": "pickup_datetime",   # in case a green-cab file sneaks in
    "lpep_dropoff_datetime": "dropoff_datetime",
    "airport_fee": "airport_fee",
    "Airport_fee": "airport_fee",
}


def harmonize_schema(df: pd.DataFrame, source_label: str) -> pd.DataFrame:
    """Map a raw month's dataframe onto CANONICAL_COLUMNS. Never raises on
    missing/extra columns -- missing canonical columns become null, extra raw
    columns are dropped (but the caller should log which were dropped)."""

    df = df.copy()

    # build a case-insensitive lookup of this file's actual columns
    lower_to_actual = {c.lower(): c for c in df.columns}

    rename_map = {}
    for raw_syn, canon in SYNONYMS.items():
        actual = lower_to_actual.get(raw_syn.lower())
        if actual is not None:
            rename_map[actual] = canon
    df = df.rename(columns=rename_map)

    # also catch canonical names that already match case-insensitively
    # (e.g. a file that already says "PULocationID" verbatim)
    lower_to_actual = {c.lower(): c for c in df.columns}
    for canon in CANONICAL_COLUMNS:
        actual = lower_to_actual.get(canon.lower())
        if actual is not None and actual != canon:
            df = df.rename(columns={actual: canon})

    present = set(df.columns)
    canonical_set = set(CANONICAL_COLUMNS)

    extra_cols = sorted(present - canonical_set)
    missing_cols = sorted(canonical_set - present)

    for col in missing_cols:
        df[col] = pd.NA

    df = df[list(CANONICAL_COLUMNS.keys())]

    for col, dtype in CANONICAL_COLUMNS.items():
        try:
            if dtype == "datetime64[ns]":
                df[col] = pd.to_datetime(df[col], errors="coerce")
            else:
                df[col] = df[col].astype(dtype)
        except (ValueError, TypeError):
            # last resort: coerce numerics, leave strings as-is
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["source_month"] = source_label
    if extra_cols or missing_cols:
        df.attrs.setdefault("schema_notes", []).append(
            {"source_month": source_label, "extra_cols_dropped": extra_cols,
             "missing_cols_nulled": missing_cols}
        )
    return df
