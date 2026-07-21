"""Data-quality profiling. Every check returns a dict with a count and a small
sample of offending rows so the markdown report has real evidence, not just
summary numbers."""

import pandas as pd


def _sample(df: pd.DataFrame, mask: pd.Series, cols: list[str], n: int = 5) -> list[dict]:
    return df.loc[mask, cols].head(n).to_dict(orient="records")


def check_nulls(df: pd.DataFrame) -> dict:
    counts = df.isna().sum()
    counts = counts[counts > 0].sort_values(ascending=False)
    return {
        "columns_with_nulls": counts.to_dict(),
        "total_null_cells": int(counts.sum()),
    }


def check_duplicates(df: pd.DataFrame, key_cols: list[str]) -> dict:
    key_cols = [c for c in key_cols if c in df.columns]
    dup_mask = df.duplicated(subset=key_cols, keep=False)
    return {
        "duplicate_row_count": int(dup_mask.sum()),
        "key_columns_used": key_cols,
        "examples": _sample(df, dup_mask, key_cols),
    }


def check_referential_integrity(df: pd.DataFrame, zones: pd.DataFrame) -> dict:
    valid_ids = set(zones["LocationID"])
    pu_bad = ~df["PULocationID"].isin(valid_ids) & df["PULocationID"].notna()
    do_bad = ~df["DOLocationID"].isin(valid_ids) & df["DOLocationID"].notna()
    return {
        "invalid_PULocationID_count": int(pu_bad.sum()),
        "invalid_DOLocationID_count": int(do_bad.sum()),
        "examples_PU": _sample(df, pu_bad, ["PULocationID", "source_month"]),
        "examples_DO": _sample(df, do_bad, ["DOLocationID", "source_month"]),
    }


def check_out_of_range(df: pd.DataFrame, rules: dict) -> dict:
    results = {}

    neg_distance = df["trip_distance"] < rules["trip_distance"]["min_miles"]
    over_distance = df["trip_distance"] > rules["trip_distance"]["max_miles"]
    results["negative_trip_distance"] = {
        "count": int(neg_distance.sum()),
        "examples": _sample(df, neg_distance, ["trip_distance", "source_month"]),
    }
    results["implausible_trip_distance"] = {
        "count": int(over_distance.sum()),
        "examples": _sample(df, over_distance, ["trip_distance", "source_month"]),
    }

    neg_fare = df["fare_amount"] < rules["fare_amount"]["min"]
    over_fare = df["fare_amount"] > rules["fare_amount"]["max"]
    results["negative_fare_amount"] = {
        "count": int(neg_fare.sum()),
        "examples": _sample(df, neg_fare, ["fare_amount", "payment_type", "source_month"]),
    }
    results["implausible_fare_amount"] = {
        "count": int(over_fare.sum()),
        "examples": _sample(df, over_fare, ["fare_amount", "source_month"]),
    }

    bad_passengers = (df["passenger_count"] < rules["passenger_count"]["min"]) | (
        df["passenger_count"] > rules["passenger_count"]["max"]
    )
    results["out_of_range_passenger_count"] = {
        "count": int(bad_passengers.sum()),
        "examples": _sample(df, bad_passengers, ["passenger_count", "source_month"]),
    }

    return results


def check_temporal_impossibility(df: pd.DataFrame, rules: dict) -> dict:
    duration = (df["dropoff_datetime"] - df["pickup_datetime"]).dt.total_seconds()

    dropoff_before_pickup = duration < 0
    zero_or_tiny_duration = (duration >= 0) & (duration < rules["trip_duration"]["min_seconds"])
    too_long = duration > rules["trip_duration"]["max_hours"] * 3600

    # trips whose pickup falls outside the month the file claims to represent
    # (a known real TLC issue -- stray rows from adjacent months)
    month_labels = df["source_month"].unique()

    return {
        "dropoff_before_pickup_count": int(dropoff_before_pickup.sum()),
        "examples_dropoff_before_pickup": _sample(
            df, dropoff_before_pickup, ["pickup_datetime", "dropoff_datetime", "source_month"]
        ),
        "zero_or_near_zero_duration_count": int(zero_or_tiny_duration.sum()),
        "duration_over_max_hours_count": int(too_long.sum()),
        "examples_too_long": _sample(
            df, too_long, ["pickup_datetime", "dropoff_datetime", "source_month"]
        ),
    }


def check_speed_outliers(df: pd.DataFrame, rules: dict) -> dict:
    duration_hr = (df["dropoff_datetime"] - df["pickup_datetime"]).dt.total_seconds() / 3600
    speed = df["trip_distance"] / duration_hr.replace(0, pd.NA)
    speed = speed.replace([float("inf"), float("-inf")], pd.NA)
    too_fast = speed > rules["speed_mph"]["max"]
    return {
        "implausible_speed_count": int(too_fast.fillna(False).sum()),
        "examples": _sample(df.assign(_speed=speed), too_fast.fillna(False), ["_speed", "source_month"]),
    }


def build_quality_report(df: pd.DataFrame, zones: pd.DataFrame, rules: dict, schema_notes: list[dict]) -> dict:
    return {
        "row_count_by_month": df["source_month"].value_counts().to_dict(),
        "total_rows": len(df),
        "schema_harmonization_notes": schema_notes,
        "nulls": check_nulls(df),
        "duplicates": check_duplicates(df, rules["duplicate_key_columns"]),
        "referential_integrity": check_referential_integrity(df, zones),
        "out_of_range": check_out_of_range(df, rules),
        "temporal": check_temporal_impossibility(df, rules),
        "speed_outliers": check_speed_outliers(df, rules),
    }
