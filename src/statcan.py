"""Read the Statistics Canada extracts in data/raw and turn them into tidy tables.

Each extract holds the series pulled from one table through the Web Data Service.
A series is identified by its coordinate: member ids for each dimension, in order.
The extract's "dimensions" block maps those ids back to member names.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

EXTRACTS = {
    "trade": "12100175_trade_provinces.json",
    "io": "36100113_io_multipliers_provinces.json",
    "gdp_industry": "36100711_gdp_industry_provinces.json",
    "gdp": "36100222_gdp_provinces.json",
    "employment": "14100327_employment_provinces.json",
}

PROVINCES = ["Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia", "New Brunswick", "Quebec",
             "Ontario", "Manitoba", "Saskatchewan", "Alberta", "British Columbia"]
ABBR = {"Newfoundland and Labrador": "NL", "Prince Edward Island": "PE", "Nova Scotia": "NS", "New Brunswick": "NB",
        "Quebec": "QC", "Ontario": "ON", "Manitoba": "MB", "Saskatchewan": "SK", "Alberta": "AB", "British Columbia": "BC"}


def load_extract(key: str, raw_dir: Path = RAW) -> dict:
    return json.loads((raw_dir / EXTRACTS[key]).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tidy(extract: dict) -> pd.DataFrame:
    """One row per series and reference period, with a column per dimension."""
    dims = extract["dimensions"]
    rows = []
    for s in extract["series"]:
        ids = s["coordinate"].split(".")
        labels = {}
        for d in dims:
            member_id = ids[d["position"] - 1]
            if member_id not in d["members"]:
                raise KeyError(f"{extract['table']}: member {member_id} of '{d['name']}' is not in the extract's dimension list")
            labels[d["name"]] = d["members"][member_id]
        for p in s["points"]:
            rows.append({
                **labels,
                "ref_period": p["ref_period"],
                "value": p["value"],
                "status_code": p.get("status_code", 0),
                "symbol_code": p.get("symbol_code", 0),
                "vector_id": s["vector_id"],
                "coordinate": s["coordinate"],
            })
    return pd.DataFrame(rows)


def source_line(extract: dict) -> str:
    """Citation in Statistics Canada's recommended form."""
    return (f"Statistics Canada. Table {extract['table']}  {extract['title']}. "
            f"Released {extract['release_time'][:10]}, retrieved {extract['retrieved']}. {extract['doi']}")
