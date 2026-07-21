"""Config-driven ingest. Adding a month = editing config/sources.yaml, not this file."""

import logging
from pathlib import Path

import pandas as pd
import yaml

from .schema_map import harmonize_schema

logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    with open(config_path) as f:
        cfg = yaml.safe_load(f)
    if not cfg.get("months"):
        raise ValueError(f"No 'months' entries found in {config_path}")
    return cfg


def ingest_trips(cfg: dict) -> tuple[pd.DataFrame, list[dict]]:
    """Reads every month listed in cfg['months'], harmonizes schema, concatenates.
    Returns (combined_df, schema_notes) -- schema_notes documents every rename/
    null-fill so the quality report can be honest about it rather than silent."""

    frames = []
    schema_notes = []
    row_limit = cfg.get("row_limit_per_month")

    for month_cfg in cfg["months"]:
        label = month_cfg["label"]
        url = month_cfg["url"]
        logger.info("Ingesting %s from %s", label, url)
        try:
            raw = pd.read_parquet(url)
        except Exception as e:
            logger.error("Failed to read %s: %s", label, e)
            schema_notes.append({"source_month": label, "error": str(e)})
            continue

        if row_limit:
            raw = raw.head(row_limit)

        harmonized = harmonize_schema(raw, label)
        notes = harmonized.attrs.get("schema_notes", [])
        schema_notes.extend(notes)
        frames.append(harmonized)

    if not frames:
        raise RuntimeError("No months ingested successfully -- check sources.yaml and network access.")

    combined = pd.concat(frames, ignore_index=True)
    logger.info("Ingested %d total rows across %d months", len(combined), len(frames))
    return combined, schema_notes


def ingest_zones(cfg: dict) -> pd.DataFrame:
    url = cfg["zone_lookup_url"]
    zones = pd.read_csv(url)
    zones.columns = [c.strip() for c in zones.columns]
    return zones


def ingest_local_parquet(path: str, label: str) -> pd.DataFrame:
    """Used for tests / re-run-with-new-file demos without hitting the network."""
    raw = pd.read_parquet(path)
    return harmonize_schema(raw, label)
