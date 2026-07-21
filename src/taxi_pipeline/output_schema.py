"""Builds the final analysis-ready table: joins zone names for pickup/dropoff,
derives a handful of fields useful for downstream analysis."""

import pandas as pd


AIRPORT_ZONE_NAMES = {"JFK Airport", "LaGuardia Airport", "Newark Airport"}


def build_output(cleaned: pd.DataFrame, zones: pd.DataFrame) -> pd.DataFrame:
    df = cleaned.copy()

    zones_small = zones[["LocationID", "Borough", "Zone"]].rename(
        columns={"Borough": "borough", "Zone": "zone"}
    )

    df = df.merge(
        zones_small.rename(columns={"borough": "pickup_borough", "zone": "pickup_zone"}),
        left_on="PULocationID", right_on="LocationID", how="left",
    ).drop(columns=["LocationID"])

    df = df.merge(
        zones_small.rename(columns={"borough": "dropoff_borough", "zone": "dropoff_zone"}),
        left_on="DOLocationID", right_on="LocationID", how="left",
    ).drop(columns=["LocationID"])

    # derived fields
    df["trip_duration_min"] = (
        df["dropoff_datetime"] - df["pickup_datetime"]
    ).dt.total_seconds() / 60

    df["pickup_hour"] = df["pickup_datetime"].dt.hour
    df["pickup_dayofweek"] = df["pickup_datetime"].dt.day_name()
    df["is_weekend"] = df["pickup_datetime"].dt.dayofweek >= 5

    df["fare_per_mile"] = df["fare_amount"] / df["trip_distance"].replace(0, pd.NA)

    df["is_airport_trip"] = df["pickup_zone"].isin(AIRPORT_ZONE_NAMES) | df["dropoff_zone"].isin(
        AIRPORT_ZONE_NAMES
    )

    # Diagnostic key, NOT the idempotency mechanism (see report.py for that).
    # Widened beyond vendor+pickup+PU/DO zone because at real volume (10M+ rows)
    # those five fields alone collide often enough to silently merge distinct
    # trips -- adding dropoff_datetime, distance, and fare makes accidental
    # collisions rare, though TLC data has no true primary key so this can
    # never be a hard guarantee. Used to flag likely-duplicate trips for
    # review, not to decide what gets written to output.
    df["trip_id"] = (
        df["source_month"].astype(str)
        + "_"
        + df["VendorID"].astype(str)
        + "_"
        + df["pickup_datetime"].astype(str)
        + "_"
        + df["dropoff_datetime"].astype(str)
        + "_"
        + df["PULocationID"].astype(str)
        + "_"
        + df["DOLocationID"].astype(str)
        + "_"
        + df["trip_distance"].astype(str)
        + "_"
        + df["fare_amount"].astype(str)
    )

    return df