# NYC TLC Yellow Taxi Pipeline

A config-driven, idempotent pipeline that ingests multiple months of NYC TLC
yellow-taxi trip data (which have drifting schemas across years), profiles
data quality with evidence, cleans the data with a full drop log, and
produces an analysis-ready output table joined to taxi zones.

# The parquet file has not been added since it crosses the 100 MB limit on Github: you may run the pipeline yourself in order to view the cleaned output

## Setup

```bash
pip install -r requirements.txt
```

## Run against the real TLC data

```bash
python -m src.taxi_pipeline.pipeline --config config/sources.yaml --rules config/rules.yaml
```

This will:
1. Download and harmonize each month listed in `config/sources.yaml`
2. Write `reports/data_quality_report.md` (+ a `.json` version with full detail)
3. Write `logs/dropped_rows.csv` (every dropped row + reason)
4. Write `outputs/cleaned_trips.parquet` (analysis-ready, idempotent)

## Add a new month (no code changes)

Edit `config/sources.yaml`:

```yaml
months:
  - label: "2024-06"
    url: "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-06.parquet"
```

Rerun the same command. Schema differences are absorbed by
`src/taxi_pipeline/schema_map.py`; missing columns become nulls (and are
reported), unrecognized extra columns are dropped and logged, nothing crashes.

## Run tests

```bash
python -m pytest tests/test_pipeline.py -v
```

## Run against local fixtures (no network required)

Useful for demoing the pipeline logic or if cloudfront access is unavailable:

```bash
python tests/make_fixtures.py   # generates synthetic messy TLC-like data
python tests/run_local.py       # runs the full pipeline against fixtures
```

## Repo layout

```
config/
  sources.yaml     # which months to ingest -- edit this to add data
  rules.yaml       # cleaning thresholds, documented inline
src/taxi_pipeline/
  schema_map.py    # canonical schema + per-year column harmonization
  ingest.py        # config-driven reads of parquet/csv
  profile.py       # data-quality checks (nulls, dupes, referential integrity, temporal)
  clean.py         # cleaning rules with centralized drop-logging
  output_schema.py # zone joins + derived fields
  report.py        # markdown/json report + idempotent parquet writer
  pipeline.py       # orchestrator, CLI entrypoint
tests/
  test_pipeline.py  # pytest unit tests on pure logic
  make_fixtures.py  # synthetic data generator for local testing
  run_local.py      # end-to-end run against fixtures
reports/            # generated data-quality report
logs/               # generated drop log
outputs/            # generated cleaned parquet
```

## Design notes

- **Idempotency**: output rows are keyed by a derived `trip_id`
  (source_month + vendor + pickup_datetime + PU/DO ids). Rerunning the
  pipeline with the same input de-dupes on this key rather than appending,
  so output size doesn't grow on repeated runs.
- **Flag vs. drop**: negative fares and voided trips (`payment_type == 6`)
  are documented, real cases in the TLC data dictionary, not necessarily bad
  data — these are flagged in dedicated boolean columns rather than dropped.
  Hard drops are reserved for things that are unambiguously wrong (temporal
  impossibility, referential integrity failures, exact duplicates, negative
  distance).
- **Scaling**: current implementation loads each month fully into memory via
  pandas. At 10x/100x volume this breaks first on the `pd.concat` and the
  zone-join step. See `reports/decision_log.md` for what we'd change.
