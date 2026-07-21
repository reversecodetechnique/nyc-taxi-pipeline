# NYC Yellow Taxi End-to-End Data Pipeline

A config-driven, idempotent data processing and profiling pipeline for multi-year NYC TLC Yellow Taxi trip data. Features dynamic CLI ingestion, rejection audit logging, schema harmonization, feature engineering, and exploratory visualizations.

---

# 📂 Project Architecture

```text
taxi-pipeline/
├── config/
│   ├── sources.yaml          # Default month URLs & zone lookup paths
│   └── rules.yaml            # Cleaning thresholds & validation parameters
├── logs/
│   └── dropped_rows.csv      # Rejection audit log (DLQ)
├── outputs/
│   └── cleaned_trips.parquet # Final analysis-ready parquet dataset
├── reports/
│   ├── figures/              # Generated static visualization charts
│   ├── data_quality_report.md# Data quality markdown audit report
│   └── decision_log.md       # Pipeline architecture & technical decision log
├── src/
│   └── taxi_pipeline/
│       ├── ingest.py         # Config & CLI-driven parquet ingestion
│       ├── schema_map.py     # Canonical schema harmonization
│       ├── profile.py        # Data quality profiling engine
│       ├── clean.py          # Validation rules & rejection logging
│       ├── output_schema.py  # Taxi zone joins & feature engineering
│       ├── explore.py        # EDA visualization script
│       ├── report.py         # Data quality report & idempotent file writer
│       ├── pipeline.py       # Main pipeline execution script
│       └── tests/            # Automated Pytest test suite
│           └── test_pipeline.py
├── notebooks_log.txt         # Plain-text lab notebook & trial/error log
├── README.md
```

# ⚙️ Environment Setup

## Create and Activate Virtual Environment

Creates a clean, isolated Python virtual environment and activates it in Windows Command Prompt:

```dos
py -3 -m venv venv
venv\Scripts\activate
```

## Install Project Dependencies

Installs all required packages (Pandas, PyArrow, PyYAML, Pytest, Matplotlib) into the virtual environment:

```dos
py -m pip install -r requirements.txt
```

# 🚀 Execution Guide & Pipeline Commands

## Run End-to-End Pipeline (Default Multi-Month Configuration)

Executes ingestion, schema harmonization, profiling, cleaning, zone joins, and idempotent parquet output generation using the dataset URLs listed in `config/sources.yaml`:

```dos
py -m src.taxi_pipeline.pipeline
```

## Run Pipeline for a Single New File via CLI

Ingests and processes a specific Parquet file directly from a remote URL or local disk path without modifying configuration files—ideal for live interview file evaluations:

```dos
py -m src.taxi_pipeline.pipeline --file "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2023-02.parquet" --label "2023-02"
```

## Generate Exploratory Data Analysis (EDA) Figures

Reads the cleaned Parquet output table and generates 12 static PNG visualization charts saved directly into `reports/figures/`:

```dos
python -m src.taxi_pipeline.explore --input outputs\cleaned_trips.parquet --outdir reports\figures
```

## Run Automated Unit Test Suite

Executes Pytest unit tests validating schema mapping, hard/soft cleaning rules, and month-level idempotency with detailed output logging:

```dos
py -m pytest src\taxi_pipeline\tests -v
```
