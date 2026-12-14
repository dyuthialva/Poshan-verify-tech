"""Simulated Poshan Tracker data provider.

Reads synthetic operational CSVs from data/synthetic/ and NEVER reads
ground-truth injected error labels from data/evaluation/.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from flask import current_app

from app.config import PROJECT_ROOT
from app.utils.errors import AppError

DEFAULT_SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic"
DATA_SOURCE_LABEL = "SYNTHETIC_POSHAN_DEMO"


def _synthetic_dir() -> Path:
    configured = current_app.config.get("MOCK_TRACKER_DATA_DIR") if current_app else None
    return Path(configured) if configured else DEFAULT_SYNTHETIC_DIR


def _read_csv_records(
    filename: str,
    centre_code: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    required: bool = True,
) -> tuple[list[dict], int]:
    csv_path = _synthetic_dir() / filename
    if not csv_path.exists():
        if not required:
            return [], 0
        raise AppError(
            f"Simulated tracker dataset '{filename}' not found. Run scripts/init_synthetic_data.py first.",
            status_code=503,
            code="mock_tracker_dataset_missing",
        )

    if csv_path.stat().st_size == 0:
        return [], 0

    try:
        df = pd.read_csv(csv_path)
    except pd.errors.EmptyDataError:
        return [], 0
    if centre_code and "centre_code" in df.columns:
        df = df[df["centre_code"] == centre_code]

    total = int(len(df))
    if offset > 0:
        df = df.iloc[offset:]
    if limit is not None:
        df = df.iloc[:limit]

    # Convert pandas NaN/NA cleanly to Python None for valid JSON serialization.
    records = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    return records, total


def list_tracker_centres(
    centre_code: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict:
    """Return synthetic Anganwadi centres in simulated Poshan Tracker format."""
    records, total = _read_csv_records("centres.csv", centre_code=centre_code, limit=limit, offset=offset)
    return _wrap_response("centres", records, total, offset, limit)


def list_tracker_children(
    centre_code: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict:
    """Return synthetic children in simulated Poshan Tracker format."""
    records, total = _read_csv_records("children.csv", centre_code=centre_code, limit=limit, offset=offset)
    return _wrap_response("children", records, total, offset, limit)


def list_tracker_measurements(
    centre_code: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict:
    """Return synthetic child measurements in simulated Poshan Tracker format."""
    records, total = _read_csv_records("measurements.csv", centre_code=centre_code, limit=limit, offset=offset)
    return _wrap_response("measurements", records, total, offset, limit)


def list_tracker_referrals(
    centre_code: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict:
    """Return synthetic pre-existing referrals in simulated Poshan Tracker format."""
    records, total = _read_csv_records(
        "referrals.csv",
        centre_code=centre_code,
        limit=limit,
        offset=offset,
        required=False,
    )
    return _wrap_response("referrals", records, total, offset, limit)


def _wrap_response(resource: str, records: list[dict], total: int, offset: int, limit: int | None) -> dict:
    return {
        "resource": resource,
        "source": "SIMULATED_POSHAN_TRACKER",
        "is_synthetic": True,
        "data_source": DATA_SOURCE_LABEL,
        "total": total,
        "count": len(records),
        "offset": offset,
        "limit": limit,
        "records": records,
    }
