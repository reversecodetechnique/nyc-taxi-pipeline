import argparse
import logging
import yaml

from .ingest import load_config, ingest_trips, ingest_zones, harmonize_schema
from .profile import build_quality_report
from .clean import clean_trips
from .output_schema import build_output
from .report import write_quality_report, write_output_idempotent, write_drop_log

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def run_pipeline(
    config_path: str = "config/sources.yaml",
    rules_path: str = "config/rules.yaml",
    single_file_url: str = None,
    single_file_label: str = None,
    quality_report_path: str = "reports/data_quality_report.md",
    drop_log_path: str = "logs/dropped_rows.csv",
    output_path: str = "outputs/cleaned_trips.parquet",
):
    with open(rules_path) as f:
        rules = yaml.safe_load(f)

    # 1. Ingest
    logger.info("Step 1/5: ingest")
    if single_file_url and single_file_label:
        logger.info("Running single-file override for %s", single_file_label)
        cfg = load_config(config_path) # still loads zone_lookup_url
        cfg["months"] = [{"label": single_file_label, "url": single_file_url}]
        trips, schema_notes = ingest_trips(cfg)
    else:
        cfg = load_config(config_path)
        trips, schema_notes = ingest_trips(cfg)

    zones = ingest_zones(cfg)

    # 2. Profile
    logger.info("Step 2/5: profile")
    report = build_quality_report(trips, zones, rules, schema_notes)
    write_quality_report(report, quality_report_path)

    # 3. Clean
    logger.info("Step 3/5: clean")
    cleaned, drop_log = clean_trips(trips, zones, rules)
    write_drop_log(drop_log, drop_log_path)

    # 4. Build Output Schema
    logger.info("Step 4/5: build output schema")
    final = build_output(cleaned, zones)

    # 5. Idempotent Write
    logger.info("Step 5/5: write output (idempotent)")
    written = write_output_idempotent(final, output_path)

    return {
        "raw_row_count": len(trips),
        "cleaned_row_count": len(cleaned),
        "dropped_row_count": len(drop_log),
        "output_row_count": len(written),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NYC Taxi Data Processing Pipeline")
    parser.add_argument("--config", default="config/sources.yaml", help="Path to sources config")
    parser.add_argument("--rules", default="config/rules.yaml", help="Path to cleaning rules config")
    parser.add_argument("--file", default=None, help="Direct URL or local path to a new month Parquet file")
    parser.add_argument("--label", default=None, help="Month label for the direct file (e.g., 2024-01)")

    args = parser.parse_args()

    # Simple validation if only one direct arg is passed
    if (args.file and not args.label) or (args.label and not args.file):
        parser.error("When using direct ingestion, both --file and --label must be provided.")

    summary = run_pipeline(
        config_path=args.config,
        rules_path=args.rules,
        single_file_url=args.file,
        single_file_label=args.label,
    )
    print("\nPipeline Summary Execution Metrics:")
    print(summary)