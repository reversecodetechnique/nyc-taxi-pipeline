"""Runs the pipeline against local fixtures instead of the network, to prove
the logic works end-to-end. This mirrors exactly what run_pipeline() does,
just swapping ingest_trips' network read for local files."""

import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pandas as pd
import yaml

from taxi_pipeline.ingest import ingest_local_parquet
from taxi_pipeline.profile import build_quality_report
from taxi_pipeline.clean import clean_trips
from taxi_pipeline.output_schema import build_output
from taxi_pipeline.report import write_quality_report, write_output_idempotent, write_drop_log

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

FIXTURE_DIR = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).parent.parent


def main():
    with open(ROOT / "config/rules.yaml") as f:
        rules = yaml.safe_load(f)

    labels = ["2019-01", "2021-07", "2023-01"]
    frames = []
    schema_notes = []
    for label in labels:
        df = ingest_local_parquet(str(FIXTURE_DIR / f"yellow_tripdata_{label}.parquet"), label)
        notes = df.attrs.get("schema_notes", [])
        schema_notes.extend(notes)
        frames.append(df)
    trips = pd.concat(frames, ignore_index=True)
    zones = pd.read_csv(FIXTURE_DIR / "taxi_zone_lookup.csv")

    print(f"\n=== INGESTED {len(trips)} rows across {len(labels)} months ===")
    print("Schema notes (proves harmonization handled drift):")
    for n in schema_notes:
        print(" ", n)

    report = build_quality_report(trips, zones, rules, schema_notes)
    write_quality_report(report, str(ROOT / "reports/data_quality_report.md"))
    print(f"\n=== QUALITY REPORT written, total_rows={report['total_rows']} ===")
    print("Nulls:", report["nulls"]["total_null_cells"])
    print("Duplicates:", report["duplicates"]["duplicate_row_count"])
    print("Bad PULocationID:", report["referential_integrity"]["invalid_PULocationID_count"])
    print("Negative distance:", report["out_of_range"]["negative_trip_distance"]["count"])
    print("Dropoff before pickup:", report["temporal"]["dropoff_before_pickup_count"])

    cleaned, drop_log = clean_trips(trips, zones, rules)
    write_drop_log(drop_log, str(ROOT / "logs/dropped_rows.csv"))
    print(f"\n=== CLEANED: {len(cleaned)} rows kept, {len(drop_log)} dropped ===")
    print(drop_log["rule_violated"].value_counts() if len(drop_log) else "no drops")

    final = build_output(cleaned, zones)
    written = write_output_idempotent(final, str(ROOT / "outputs/cleaned_trips.parquet"))
    print(f"\n=== OUTPUT: {len(written)} rows written ===")
    print(written[["trip_id", "pickup_zone", "dropoff_zone", "trip_duration_min",
                    "fare_per_mile", "is_airport_trip", "pickup_hour"]].head())

    # idempotency check: run write again with same data, row count should NOT double
    written2 = write_output_idempotent(final, str(ROOT / "outputs/cleaned_trips.parquet"))
    assert len(written2) == len(written), "IDEMPOTENCY FAILED: row count changed on rerun"
    print(f"\n=== IDEMPOTENCY CHECK PASSED: {len(written2)} rows after rerun (unchanged) ===")


if __name__ == "__main__":
    main()
