"""Generates small synthetic parquet files that mimic real TLC messiness,
so the pipeline can be validated without network access to cloudfront.net.
This is ONLY for local testing -- the real pipeline reads the actual URLs
in config/sources.yaml."""

import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_DIR.mkdir(exist_ok=True)

N = 5000


def make_month(label: str, year: int, month: int, include_airport_fee: bool, include_congestion: bool):
    start = pd.Timestamp(year=year, month=month, day=1)
    pickup = start + pd.to_timedelta(rng.integers(0, 28 * 24 * 60, N), unit="m")
    duration_min = rng.exponential(15, N)
    dropoff = pickup + pd.to_timedelta(duration_min, unit="m")

    df = pd.DataFrame({
        "VendorID": rng.choice([1, 2], N),
        "tpep_pickup_datetime": pickup,
        "tpep_dropoff_datetime": dropoff,
        "passenger_count": rng.choice([1, 1, 1, 2, 3, 4, 0], N),
        "trip_distance": np.round(rng.exponential(3, N), 2),
        "RatecodeID": rng.choice([1, 1, 1, 2, 99], N),
        "store_and_fwd_flag": rng.choice(["N", "Y"], N),
        "PULocationID": rng.integers(1, 266, N),
        "DOLocationID": rng.integers(1, 266, N),
        "payment_type": rng.choice([1, 2, 1, 1, 6], N),
        "fare_amount": np.round(rng.exponential(12, N), 2),
        "extra": 0.5,
        "mta_tax": 0.5,
        "tip_amount": np.round(rng.exponential(2, N), 2),
        "tolls_amount": 0.0,
        "improvement_surcharge": 0.3,
    })
    df["total_amount"] = df["fare_amount"] + df["extra"] + df["mta_tax"] + df["tip_amount"] + df["improvement_surcharge"]

    if include_congestion:
        df["congestion_surcharge"] = rng.choice([0, 2.5], N)
    if include_airport_fee:
        col = "airport_fee" if year >= 2023 else "Airport_fee"
        df[col] = rng.choice([0, 1.25], N)

    # --- inject realistic messiness ---
    # 1. some nulls in passenger_count
    idx = rng.choice(N, 50, replace=False)
    df.loc[idx, "passenger_count"] = np.nan

    # 2. some invalid location IDs (out of zone lookup range 1-265)
    idx = rng.choice(N, 20, replace=False)
    df.loc[idx, "PULocationID"] = 999

    # 3. negative fares (refunds/reversals)
    idx = rng.choice(N, 15, replace=False)
    df.loc[idx, "fare_amount"] = -abs(df.loc[idx, "fare_amount"])

    # 4. temporally impossible: dropoff before pickup
    idx = rng.choice(N, 10, replace=False)
    df.loc[idx, "tpep_dropoff_datetime"] = df.loc[idx, "tpep_pickup_datetime"] - pd.Timedelta(minutes=5)

    # 5. implausible distance
    idx = rng.choice(N, 8, replace=False)
    df.loc[idx, "trip_distance"] = rng.uniform(500, 1000, 8)

    # 6. exact duplicates
    dup_rows = df.sample(12, random_state=1)
    df = pd.concat([df, dup_rows], ignore_index=True)

    # 7. negative distance
    idx = rng.choice(len(df), 6, replace=False)
    df.loc[idx, "trip_distance"] = -abs(df.loc[idx, "trip_distance"])

    df.to_parquet(FIXTURE_DIR / f"yellow_tripdata_{label}.parquet")
    print(f"wrote {label}: {len(df)} rows, columns={list(df.columns)}")


def make_zone_lookup():
    zones = pd.DataFrame({
        "LocationID": range(1, 266),
        "Borough": rng.choice(["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island", "EWR"], 265),
        "Zone": [f"Zone_{i}" for i in range(1, 266)],
        "service_zone": rng.choice(["Yellow Zone", "Boro Zone", "Airports"], 265),
    })
    # make a couple of zones explicitly airport-named so is_airport_trip has signal
    zones.loc[0, "Zone"] = "JFK Airport"
    zones.loc[1, "Zone"] = "LaGuardia Airport"
    zones.to_csv(FIXTURE_DIR / "taxi_zone_lookup.csv", index=False)
    print(f"wrote zone lookup: {len(zones)} rows")


if __name__ == "__main__":
    make_month("2019-01", 2019, 1, include_airport_fee=False, include_congestion=False)
    make_month("2021-07", 2021, 7, include_airport_fee=True, include_congestion=True)
    make_month("2023-01", 2023, 1, include_airport_fee=True, include_congestion=True)
    make_zone_lookup()
