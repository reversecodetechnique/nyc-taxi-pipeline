# Data Quality Report

**Total rows ingested:** 13585129

## Rows by source month
- 2019-01: 7696617
- 2023-01: 3066766
- 2021-07: 2821746

## Nulls
Total null cells: 13679515
- `airport_fee`: 7899016 nulls
- `congestion_surcharge`: 5087286 nulls
- `passenger_count`: 231071 nulls
- `store_and_fwd_flag`: 231071 nulls
- `RatecodeID`: 231071 nulls

## Duplicates
Duplicate rows (on ['VendorID', 'pickup_datetime', 'dropoff_datetime', 'PULocationID', 'DOLocationID', 'trip_distance', 'fare_amount']): 364

## Referential integrity
- Invalid PULocationID: 0
- Invalid DOLocationID: 0

## Out-of-range values
- **negative_trip_distance**: 0
- **implausible_trip_distance**: 434
- **negative_fare_amount**: 45436
- **implausible_fare_amount**: 21
- **out_of_range_passenger_count**: 16

## Temporal impossibilities
- Dropoff before/at pickup: 2024
- Near-zero duration: 10392
- Duration over max threshold: 29095

## Speed outliers
- Implausible average speed: 12002
