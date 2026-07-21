"""Cleaning rules. Every row removed goes through `_drop` so we always know
what left the dataset and why. Rows that are unusual-but-documented (voided
trips, $0 fares) are FLAGGED in a new column, not dropped -- see rules.yaml
comments for the reasoning."""

import pandas as pd


class DropLogger:
    def __init__(self):
        self._records = []

    def log(self, df: pd.DataFrame, mask: pd.Series, rule: str, reason: str):
        if mask.sum() == 0:
            return
        dropped = df.loc[mask].copy()
        dropped["rule_violated"] = rule
        dropped["reason"] = reason
        self._records.append(dropped)

    def to_dataframe(self) -> pd.DataFrame:
        if not self._records:
            return pd.DataFrame()
        return pd.concat(self._records, ignore_index=True)


def clean_trips(df: pd.DataFrame, zones: pd.DataFrame, rules: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.copy()
    dropper = DropLogger()
    keep = pd.Series(True, index=df.index)

    # --- hard drops: temporally impossible ---
    duration_s = (df["dropoff_datetime"] - df["pickup_datetime"]).dt.total_seconds()
    bad_time = duration_s < rules["trip_duration"]["min_seconds"]
    dropper.log(df, bad_time & keep, "temporal_impossibility",
                "dropoff at or before pickup, or duration below min_seconds threshold")
    keep &= ~bad_time

    too_long = duration_s > rules["trip_duration"]["max_hours"] * 3600
    dropper.log(df, too_long & keep, "implausible_duration",
                f"trip duration exceeds {rules['trip_duration']['max_hours']}h")
    keep &= ~too_long

    # --- hard drops: negative/impossible distance ---
    bad_dist = df["trip_distance"] < rules["trip_distance"]["min_miles"]
    dropper.log(df, bad_dist & keep, "negative_distance", "trip_distance below allowed minimum")
    keep &= ~bad_dist

    over_dist = df["trip_distance"] > rules["trip_distance"]["max_miles"]
    dropper.log(df, over_dist & keep, "implausible_distance",
                f"trip_distance exceeds {rules['trip_distance']['max_miles']} miles")
    keep &= ~over_dist

    # --- hard drops: missing datetimes or location IDs (can't be analysis-ready without these) ---
    missing_core = (
        df["pickup_datetime"].isna()
        | df["dropoff_datetime"].isna()
        | df["PULocationID"].isna()
        | df["DOLocationID"].isna()
    )
    dropper.log(df, missing_core & keep, "missing_core_field",
                "null pickup/dropoff timestamp or location id -- cannot be joined/analyzed")
    keep &= ~missing_core

    # --- hard drops: referential integrity ---
    valid_ids = set(zones["LocationID"])
    bad_ref = (~df["PULocationID"].isin(valid_ids)) | (~df["DOLocationID"].isin(valid_ids))
    dropper.log(df, bad_ref & keep, "referential_integrity",
                "PULocationID or DOLocationID not present in zone lookup table")
    keep &= ~bad_ref

    # --- hard drops: exact duplicates ---
    dup_mask = df.duplicated(subset=rules["duplicate_key_columns"], keep="first")
    dropper.log(df, dup_mask & keep, "duplicate_row",
                "exact duplicate on key columns, keeping first occurrence")
    keep &= ~dup_mask

    # --- flag, don't drop: negative fare (possible refund/reversal in raw feed) ---
    df["flag_negative_fare"] = df["fare_amount"] < 0

    # --- flag, don't drop: voided trips (documented TLC payment_type code) ---
    df["flag_voided_trip"] = df["payment_type"].isin(rules["payment_type_voided"])

    # --- flag, don't drop: implausible average speed (kept for the analyst to see, not silently removed) ---
    duration_hr = duration_s / 3600
    speed = df["trip_distance"] / duration_hr.replace(0, pd.NA)
    df["trip_speed_mph"] = speed
    df["flag_implausible_speed"] = speed > rules["speed_mph"]["max"]

    # --- flag: out-of-range passenger count, kept because it's very common and non-fatal ---
    df["flag_bad_passenger_count"] = (
        df["passenger_count"] < rules["passenger_count"]["min"]
    ) | (df["passenger_count"] > rules["passenger_count"]["max"])

    cleaned = df.loc[keep].reset_index(drop=True)
    drop_log = dropper.to_dataframe()
    return cleaned, drop_log
