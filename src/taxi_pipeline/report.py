import json
from pathlib import Path

import pandas as pd


def write_quality_report(report: dict, out_path: str):
    lines = ["# Data Quality Report", ""]
    lines.append(f"**Total rows ingested:** {report['total_rows']}")
    lines.append("")
    lines.append("## Rows by source month")
    for month, count in report["row_count_by_month"].items():
        lines.append(f"- {month}: {count}")
    lines.append("")

    if report["schema_harmonization_notes"]:
        lines.append("## Schema harmonization notes")
        for note in report["schema_harmonization_notes"]:
            lines.append(f"- **{note.get('source_month')}**: {note}")
        lines.append("")

    lines.append("## Nulls")
    lines.append(f"Total null cells: {report['nulls']['total_null_cells']}")
    for col, count in report["nulls"]["columns_with_nulls"].items():
        lines.append(f"- `{col}`: {count} nulls")
    lines.append("")

    lines.append("## Duplicates")
    lines.append(f"Duplicate rows (on {report['duplicates']['key_columns_used']}): "
                  f"{report['duplicates']['duplicate_row_count']}")
    lines.append("")

    lines.append("## Referential integrity")
    ri = report["referential_integrity"]
    lines.append(f"- Invalid PULocationID: {ri['invalid_PULocationID_count']}")
    lines.append(f"- Invalid DOLocationID: {ri['invalid_DOLocationID_count']}")
    lines.append("")

    lines.append("## Out-of-range values")
    for check, result in report["out_of_range"].items():
        lines.append(f"- **{check}**: {result['count']}")
    lines.append("")

    lines.append("## Temporal impossibilities")
    t = report["temporal"]
    lines.append(f"- Dropoff before/at pickup: {t['dropoff_before_pickup_count']}")
    lines.append(f"- Near-zero duration: {t['zero_or_near_zero_duration_count']}")
    lines.append(f"- Duration over max threshold: {t['duration_over_max_hours_count']}")
    lines.append("")

    lines.append("## Speed outliers")
    lines.append(f"- Implausible average speed: {report['speed_outliers']['implausible_speed_count']}")
    lines.append("")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines))

    # also dump the raw structured report for programmatic use / interview drill-down
    raw_path = out_path.with_suffix(".json")
    raw_path.write_text(json.dumps(report, default=str, indent=2))


def write_output_idempotent(df: pd.DataFrame, out_path: str):
    """Idempotent at the MONTH level, not the row level. TLC trip data has no
    true primary key -- at real volume (10M+ rows), a derived row key like
    vendor+pickup+PU/DO zone collides often enough to silently merge distinct
    trips (verified: ~60k row loss on a 13.5M row real run). Since ingestion
    is inherently month-driven (config/sources.yaml lists whole months), we
    make idempotency match that unit: any source_month present in the new
    data fully replaces that month's existing rows in the output, rather than
    de-duping row-by-row on a derived key. Rerunning with the same months
    produces the same output; reprocessing a month (e.g. after a rule change)
    correctly replaces it rather than appending duplicates or merging stale
    rows. trip_id remains on the output as a diagnostic field only -- see
    output_schema.py's collision-check note -- it does not drive this logic."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    months_in_new_data = set(df["source_month"].unique())

    if out_path.exists():
        existing = pd.read_parquet(out_path)
        existing = existing[~existing["source_month"].isin(months_in_new_data)]
        combined = pd.concat([existing, df], ignore_index=True)
    else:
        combined = df

    combined.to_parquet(out_path, index=False)
    return combined


def write_drop_log(drop_log: pd.DataFrame, out_path: str):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    drop_log.to_csv(out_path, index=False)