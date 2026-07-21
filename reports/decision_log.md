# Decision Log

_Fill this in as you run the pipeline against the real 2019-01 / 2021-07 /
2023-01 files — the numbers below are placeholders from the synthetic fixture
run and MUST be replaced with real findings before submission._

## What I found

- Schema drift confirmed: 2019-01 lacks `congestion_surcharge` and
  `airport_fee` entirely; 2021 uses `Airport_fee` (capital A), 2023 uses
  `airport_fee` (lowercase). Handled via case-insensitive synonym mapping in
  `schema_map.py`.
- [TODO: replace with real counts from data_quality_report.md after running
  against the actual TLC files] e.g. X% null passenger_count, Y duplicate
  rows, Z rows with invalid location IDs, W temporally impossible trips.
- [TODO: any real-data surprises — e.g. does 2021-07 have more/fewer
  referential integrity failures than 2019-01? Any month-level outliers?]

## What I assumed

- $0 and negative fares are not automatically "wrong" -- TLC's data
  dictionary lists payment_type 6 as "Voided trip," and refund/reversal rows
  can legitimately show negative amounts in the raw vendor feed. These are
  flagged, not dropped.
- A max trip distance of 100 miles and max duration of 6 hours are generous
  upper bounds for a NYC-area yellow cab trip; anything beyond is treated as
  implausible rather than a hard-known-impossible value (documented in
  `rules.yaml`).
- [TODO: any other threshold you tuned after looking at the real data —
  document the "before" and "after" and why you changed it]

## What the pipeline still gets wrong / doesn't handle

- No handling for green-cab or FHV file formats (yellow only, per brief).
- Duplicate detection is on a fixed key-column set — a single field digit
  error (e.g. fare off by a cent) will not be caught as a duplicate.
- No outlier handling based on statistical distribution (e.g. IQR/z-score) —
  thresholds are fixed, domain-informed constants, not adaptive.
- [TODO: anything you ran out of time to fully validate]

## What I'd add for production

- Move from pandas to a chunked/streaming or distributed engine (Polars,
  DuckDB, or Spark) once volume exceeds single-machine memory — see scaling
  note below.
- Partition output by source_month on disk (e.g. Hive-style partitioning)
  rather than one flat parquet file, so incremental month-appends don't
  require reading+rewriting the whole file.
- CI to run `pytest` on every change to `schema_map.py` / `clean.py`, since
  these are the modules most likely to break silently on a new data vintage.
- Alerting on quality-report deltas (e.g. null rate for a column suddenly
  jumps) rather than only a static one-time report.

## What breaks at 10x / 100x volume

- `pd.concat` across months and the zone-join both materialize the full
  dataset in memory — at 10x (tens of millions of rows) this likely still
  fits on a reasonably provisioned machine but will be slow; at 100x it will
  not fit in memory on a typical single machine.
- `read_parquet(url)` currently pulls each file fully before any filtering —
  should push down column selection (only read needed columns) and consider
  processing month-by-month in a streaming fashion rather than concatenating
  everything first.
- The idempotent writer reads the full existing output file back into memory
  before de-duping and rewriting — this does not scale; a production version
  would use a proper table format (Delta Lake / Iceberg) with native
  upsert/merge support instead of a full read-modify-write of one parquet
  file.

## Where AI helped / where it misled me

[TODO: fill in honestly based on your own use of AI tools while building
this — e.g. "Claude correctly suggested handling airport_fee casing
differences, but initially proposed dropping negative fares outright before
I checked the TLC data dictionary and corrected it to flag-not-drop."]

## Time log

[TODO: rough hours per phase, e.g. ingest/schema: Xh, profiling: Xh,
cleaning: Xh, output schema: Xh, tests/robustness: Xh, docs/report: Xh]
