"""Exploratory analysis on the analysis-ready output table. Generates static
PNG charts into reports/figures/. Titles/labels are factual descriptions of
what's plotted (e.g. "Trips by hour of day") -- no interpretive commentary is
baked into the images; that's left for the write-up.

Run standalone against the real pipeline output:
    python -m src.taxi_pipeline.explore --input outputs/cleaned_trips.parquet --outdir reports/figures
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _save(fig, outdir: Path, name: str):
    outdir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(outdir / f"{name}.png", dpi=150)
    plt.close(fig)


def plot_trips_by_hour_by_year(df: pd.DataFrame, outdir: Path):
    grouped = df.groupby(["source_month", "pickup_hour"]).size().unstack(level=0).fillna(0)
    fig, ax = plt.subplots(figsize=(9, 5))
    grouped.plot(ax=ax, marker="o")
    ax.set_title("Trip count by pickup hour, by source month")
    ax.set_xlabel("Hour of day (0-23)")
    ax.set_ylabel("Trip count")
    ax.legend(title="Source month")
    _save(fig, outdir, "trips_by_hour_by_year")


def plot_trips_by_dayofweek_by_year(df: pd.DataFrame, outdir: Path):
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    grouped = df.groupby(["source_month", "pickup_dayofweek"]).size().unstack(level=0)
    grouped = grouped.reindex(order).fillna(0)
    fig, ax = plt.subplots(figsize=(9, 5))
    grouped.plot(kind="bar", ax=ax)
    ax.set_title("Trip count by day of week, by source month")
    ax.set_xlabel("Day of week")
    ax.set_ylabel("Trip count")
    ax.legend(title="Source month")
    _save(fig, outdir, "trips_by_dayofweek_by_year")


def plot_trip_distance_distribution(df: pd.DataFrame, outdir: Path):
    fig, ax = plt.subplots(figsize=(8, 5))
    for month, group in df.groupby("source_month"):
        clipped = group["trip_distance"].clip(upper=group["trip_distance"].quantile(0.99))
        ax.hist(clipped, bins=60, alpha=0.5, label=month, density=True)
    ax.set_title("Trip distance distribution by source month (clipped at 99th percentile)")
    ax.set_xlabel("Trip distance (miles)")
    ax.set_ylabel("Density")
    ax.legend(title="Source month")
    _save(fig, outdir, "trip_distance_distribution")


def plot_trip_duration_distribution(df: pd.DataFrame, outdir: Path):
    fig, ax = plt.subplots(figsize=(8, 5))
    for month, group in df.groupby("source_month"):
        clipped = group["trip_duration_min"].clip(upper=group["trip_duration_min"].quantile(0.99))
        ax.hist(clipped, bins=60, alpha=0.5, label=month, density=True)
    ax.set_title("Trip duration distribution by source month (clipped at 99th percentile)")
    ax.set_xlabel("Trip duration (minutes)")
    ax.set_ylabel("Density")
    ax.legend(title="Source month")
    _save(fig, outdir, "trip_duration_distribution")


def plot_fare_distribution(df: pd.DataFrame, outdir: Path):
    fig, ax = plt.subplots(figsize=(8, 5))
    for month, group in df.groupby("source_month"):
        fares = group.loc[group["fare_amount"] >= 0, "fare_amount"]
        clipped = fares.clip(upper=fares.quantile(0.99))
        ax.hist(clipped, bins=60, alpha=0.5, label=month, density=True)
    ax.set_title("Fare amount distribution by source month (non-negative fares, clipped at 99th percentile)")
    ax.set_xlabel("Fare amount (USD)")
    ax.set_ylabel("Density")
    ax.legend(title="Source month")
    _save(fig, outdir, "fare_distribution")


def plot_avg_speed_by_hour(df: pd.DataFrame, outdir: Path):
    speed = df[df["flag_implausible_speed"] == False]
    grouped = speed.groupby(["source_month", "pickup_hour"])["trip_speed_mph"].mean().unstack(level=0)
    fig, ax = plt.subplots(figsize=(9, 5))
    grouped.plot(ax=ax, marker="o")
    ax.set_title("Average trip speed by pickup hour, by source month (implausible-speed trips excluded)")
    ax.set_xlabel("Hour of day (0-23)")
    ax.set_ylabel("Average speed (mph)")
    ax.legend(title="Source month")
    _save(fig, outdir, "avg_speed_by_hour")


def plot_pickup_volume_by_borough(df: pd.DataFrame, outdir: Path):
    grouped = df.groupby(["source_month", "pickup_borough"]).size().unstack(level=0).fillna(0)
    fig, ax = plt.subplots(figsize=(9, 5))
    grouped.plot(kind="bar", ax=ax)
    ax.set_title("Pickup volume by borough, by source month")
    ax.set_xlabel("Pickup borough")
    ax.set_ylabel("Trip count")
    ax.legend(title="Source month")
    _save(fig, outdir, "pickup_volume_by_borough")


def plot_fare_per_mile_by_borough(df: pd.DataFrame, outdir: Path):
    valid = df[df["fare_per_mile"].notna() & (df["fare_per_mile"] < df["fare_per_mile"].quantile(0.99))]
    grouped = valid.groupby("pickup_borough")["fare_per_mile"].median().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    grouped.plot(kind="barh", ax=ax)
    ax.set_title("Median fare per mile by pickup borough (all source months combined)")
    ax.set_xlabel("Fare per mile (USD)")
    ax.set_ylabel("Pickup borough")
    _save(fig, outdir, "fare_per_mile_by_borough")


def plot_airport_vs_nonairport_fare(df: pd.DataFrame, outdir: Path):
    fig, ax = plt.subplots(figsize=(7, 5))
    data = [
        df.loc[~df["is_airport_trip"] & (df["fare_amount"] >= 0), "fare_amount"].clip(upper=150),
        df.loc[df["is_airport_trip"] & (df["fare_amount"] >= 0), "fare_amount"].clip(upper=150),
    ]
    ax.boxplot(data, tick_labels=["Non-airport trips", "Airport trips"], showfliers=False)
    ax.set_title("Fare amount: airport trips vs. non-airport trips (all source months combined)")
    ax.set_ylabel("Fare amount (USD, clipped at $150)")
    _save(fig, outdir, "airport_vs_nonairport_fare")


def plot_payment_type_mix_by_year(df: pd.DataFrame, outdir: Path):
    payment_labels = {1: "Credit card", 2: "Cash", 3: "No charge", 4: "Dispute", 5: "Unknown", 6: "Voided trip"}
    df = df.copy()
    df["payment_type_label"] = df["payment_type"].map(payment_labels).fillna("Other/unknown")
    grouped = df.groupby(["source_month", "payment_type_label"]).size().unstack(level=0)
    proportions = grouped.div(grouped.sum(axis=0), axis=1)
    fig, ax = plt.subplots(figsize=(9, 5))
    proportions.T.plot(kind="bar", stacked=True, ax=ax)
    ax.set_title("Payment type mix by source month (share of trips)")
    ax.set_xlabel("Source month")
    ax.set_ylabel("Share of trips")
    ax.legend(title="Payment type", bbox_to_anchor=(1.02, 1), loc="upper left")
    _save(fig, outdir, "payment_type_mix_by_year")


def plot_congestion_surcharge_by_year(df: pd.DataFrame, outdir: Path):
    grouped = df.groupby("source_month")["congestion_surcharge"].apply(
        lambda s: (s.fillna(0) > 0).mean()
    )
    fig, ax = plt.subplots(figsize=(7, 5))
    grouped.plot(kind="bar", ax=ax)
    ax.set_title("Share of trips with a non-zero congestion surcharge, by source month")
    ax.set_xlabel("Source month")
    ax.set_ylabel("Share of trips")
    _save(fig, outdir, "congestion_surcharge_by_year")


def plot_flagged_rate_by_year(df: pd.DataFrame, outdir: Path):
    flag_cols = ["flag_negative_fare", "flag_voided_trip", "flag_implausible_speed", "flag_bad_passenger_count"]
    grouped = df.groupby("source_month")[flag_cols].mean()
    fig, ax = plt.subplots(figsize=(9, 5))
    grouped.plot(kind="bar", ax=ax)
    ax.set_title("Share of trips carrying each data-quality flag, by source month")
    ax.set_xlabel("Source month")
    ax.set_ylabel("Share of trips flagged")
    ax.legend(title="Flag")
    _save(fig, outdir, "flagged_rate_by_year")


def run_all(input_path: str, outdir: str):
    df = pd.read_parquet(input_path)
    outdir_path = Path(outdir)

    plot_trips_by_hour_by_year(df, outdir_path)
    plot_trips_by_dayofweek_by_year(df, outdir_path)
    plot_trip_distance_distribution(df, outdir_path)
    plot_trip_duration_distribution(df, outdir_path)
    plot_fare_distribution(df, outdir_path)
    plot_avg_speed_by_hour(df, outdir_path)
    plot_pickup_volume_by_borough(df, outdir_path)
    plot_fare_per_mile_by_borough(df, outdir_path)
    plot_airport_vs_nonairport_fare(df, outdir_path)
    plot_payment_type_mix_by_year(df, outdir_path)
    plot_congestion_surcharge_by_year(df, outdir_path)
    plot_flagged_rate_by_year(df, outdir_path)

    print(f"Wrote {len(list(outdir_path.glob('*.png')))} figures to {outdir_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="outputs/cleaned_trips.parquet")
    parser.add_argument("--outdir", default="reports/figures")
    args = parser.parse_args()
    run_all(args.input, args.outdir)
