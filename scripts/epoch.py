#!/usr/bin/env python3
"""Shared loader and validator for data/epoch.json (single source of truth for catalog epoch)."""
from __future__ import annotations

import datetime as _dt
import json
import math
from pathlib import Path

DEFAULT_EPOCH_PATH = Path(__file__).resolve().parent.parent / "data" / "epoch.json"


def decimal_year(d: _dt.date) -> float:
    start = _dt.date(d.year, 1, 1)
    end = _dt.date(d.year + 1, 1, 1)
    return d.year + (d - start).days / (end - start).days


def validate_epoch(data: object, source: str = "data/epoch.json") -> dict:
    if not isinstance(data, dict):
        raise SystemExit(f"Error: {source} must be a JSON object.")
    for key in ("present", "as_of", "label", "year_end"):
        if key not in data:
            raise SystemExit(f"Error: {source} missing required key {key!r}.")
    if isinstance(data["present"], bool) or isinstance(data["year_end"], bool):
        raise SystemExit(f"Error: {source} numeric fields must not be booleans.")
    try:
        d = _dt.date.fromisoformat(str(data["as_of"]))
    except ValueError as exc:
        raise SystemExit(f"Error: {source} invalid as_of date {data['as_of']!r}: {exc}")
    try:
        present = float(data["present"])
        year_end = int(data["year_end"])
    except (TypeError, ValueError) as exc:
        raise SystemExit(f"Error: {source} invalid numeric field: {exc}")
    if not math.isfinite(present):
        raise SystemExit(f"Error: {source} present must be finite, got {present!r}.")
    if year_end != d.year:
        raise SystemExit(f"Error: {source} year_end={year_end} does not match as_of year {d.year}.")
    dec = decimal_year(d)
    if abs(present - dec) > 0.03:
        raise SystemExit(
            f"Error: {source} present={present} disagrees with as_of={d.isoformat()} (expected ~{dec:.2f})."
        )
    label = str(data["label"]).strip()
    if not label:
        raise SystemExit(f"Error: {source} label must be non-empty.")
    return {"present": round(present, 2), "as_of": d.isoformat(), "label": label, "year_end": year_end}


def load_epoch(path: Path | None = None) -> dict:
    epoch_path = Path(path) if path is not None else DEFAULT_EPOCH_PATH
    if not epoch_path.exists():
        raise SystemExit(f"Error: missing {epoch_path} (single source of truth for catalog epoch).")
    try:
        raw = json.loads(epoch_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Error: invalid JSON in {epoch_path}: {exc}")
    return validate_epoch(raw, str(epoch_path))
