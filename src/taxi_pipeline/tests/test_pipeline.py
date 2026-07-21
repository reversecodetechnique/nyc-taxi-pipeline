import tempfile
from pathlib import Path
import pandas as pd
import pytest

from src.taxi_pipeline.clean import clean_trips
from src.taxi_pipeline.report import write_output_idempotent
from src.taxi_pipeline.schema_map import harmonize_schema


@pytest.fixture
def mock_rules():
    return {
        "trip_duration": {"min_seconds": 60, "max_hours": 24},
        "trip_distance": {"min_miles": 0.1, "max_miles": 500},
        "fare_amount": {"min": 0, "max": 1000},
        "passenger_count": {"min": 1, "max": 6},
        "duplicate_key_columns": [
            "pickup_datetime",
            "dropoff_datetime",
            "PULocationID",
            "DOLocationID",
            "fare_amount",
        ],
        "payment_type_voided": [6],
        "speed_mph": {"max": 100},
    }


@pytest.fixture
def mock_zones():
    return pd.DataFrame({"LocationID": [100, 101, 102]})


def test_schema_map_harmonization():
    raw_df = pd.DataFrame(
        {
            "tpep_pickup_datetime": ["2023-01-01 10:00:00"],
            "tpep_dropoff_datetime": ["2023-01-01 10:15:00"],
            "PULocationID": [100],
            "DOLocationID": [101],
            "Airport_fee": [1.25],
        }
    )

    harmonized = harmonize_schema(raw_df, "2023-01")

    assert "pickup_datetime" in harmonized.columns
    assert "airport_fee" in harmonized.columns
    assert "fare_amount" in harmonized.columns
    assert harmonized["fare_amount"].isna().all()
    assert harmonized["source_month"].iloc[0] == "2023-01"


def test_clean_trips_hard_drops_and_soft_flags(mock_zones, mock_rules):
    data = pd.DataFrame(
        {
            "pickup_datetime": pd.to_datetime(
                [
                    "2023-01-01 10:00:00",
                    "2023-01-01 10:00:00",
                    "2023-01-01 10:00:00",
                ]
            ),
            "dropoff_datetime": pd.to_datetime(
                [
                    "2023-01-01 10:15:00",
                    "2023-01-01 09:50:00",
                    "2023-01-01 10:15:00",
                ]
            ),
            "PULocationID": [100, 100, None],
            "DOLocationID": [101, 101, 101],
            "trip_distance": [2.5, 2.5, 2.5],
            "fare_amount": [-5.0, 10.0, 10.0],
            "payment_type": [1, 1, 1],
            "passenger_count": [1, 1, 1],
        }
    )

    cleaned, drop_log = clean_trips(data, mock_zones, mock_rules)

    assert len(cleaned) == 1
    assert len(drop_log) == 2
    assert cleaned["flag_negative_fare"].iloc[0] == True


def test_idempotent_month_replacement():
    df_initial = pd.DataFrame(
        {"source_month": ["2023-01", "2023-01"], "val": [1, 2]}
    )
    df_update = pd.DataFrame(
        {"source_month": ["2023-01"], "val": [99]}
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        out_file = str(Path(tmpdir) / "output.parquet")

        write_output_idempotent(df_initial, out_file)
        res1 = pd.read_parquet(out_file)
        assert len(res1) == 2

        write_output_idempotent(df_update, out_file)
        res2 = pd.read_parquet(out_file)
        assert len(res2) == 1
        assert res2["val"].iloc[0] == 99