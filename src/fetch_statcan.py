"""Refresh the raw extracts from Statistics Canada's Web Data Service (WDS).

Each extract in data/raw records the exact requests behind it (product id, coordinates
and number of latest periods). This script sends the same requests again, picks up the
table's latest release time and rewrites the extract, keeping its dimension labels and notes.

    python -m src.fetch_statcan             # refresh all five extracts
    python -m src.fetch_statcan --dry-run   # list the requests without sending them

After a refresh, run `python -m src.run`: the data checks run again before anything is published.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

from .statcan import EXTRACTS, RAW

WDS = "https://www150.statcan.gc.ca/t1/wds/rest"
BATCH = 100          # coordinates per request
RETRIES = 3


def normalize(coordinate: str) -> str:
    parts = coordinate.split(".")
    return ".".join(parts + ["0"] * (10 - len(parts)))


def payloads(product_id: int, coordinates: list[str], latest_n: int) -> list[list[dict]]:
    items = [{"productId": product_id, "coordinate": normalize(c), "latestN": latest_n} for c in coordinates]
    return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]


def parse(response: list[dict]) -> list[dict]:
    """Successful items only, matched by the coordinate the WDS returns (not by position,
    because the order of results is not guaranteed to follow the request)."""
    series = []
    for item in response:
        obj = item.get("object")
        if item.get("status") != "SUCCESS" or not isinstance(obj, dict) or "vectorDataPoint" not in obj:
            continue
        series.append({
            "coordinate": normalize(obj["coordinate"]),
            "vector_id": obj["vectorId"],
            "points": [{"ref_period": p["refPer"], "value": p["value"], "symbol_code": p.get("symbolCode", 0),
                        "status_code": p.get("statusCode", 0), "scalar_factor_code": p.get("scalarFactorCode", 0),
                        "decimals": p.get("decimals")} for p in obj["vectorDataPoint"]],
        })
    return series


def _post(session, url: str, body) -> list:
    for attempt in range(RETRIES):
        r = session.post(url, json=body, timeout=60)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504) and attempt < RETRIES - 1:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
    raise RuntimeError(f"WDS request failed: {url}")


def fetch_series(session, product_id: int, coordinates: list[str], latest_n: int) -> tuple[list[dict], list[str]]:
    series = []
    for batch in payloads(product_id, coordinates, latest_n):
        series.extend(parse(_post(session, f"{WDS}/getDataFromCubePidCoordAndLatestNPeriods", batch)))
        time.sleep(0.1)
    got = {s["coordinate"] for s in series}
    missing = [normalize(c) for c in coordinates if normalize(c) not in got]
    return series, missing


def release_time(session, product_id: int) -> str:
    meta = _post(session, f"{WDS}/getCubeMetadata", [{"productId": product_id}])
    return meta[0]["object"]["releaseTime"]


def refresh(raw_dir: Path = RAW, session=None, today: str | None = None, keys=None) -> list[Path]:
    if session is None:
        import requests
        session = requests.Session()
    written = []
    for key in keys or EXTRACTS:
        path = raw_dir / EXTRACTS[key]
        ex = json.loads(path.read_text(encoding="utf-8"))
        series, missing = [], []
        for group in ex["requests"]:
            s, m = fetch_series(session, ex["product_id"], group["coordinates"], group["latest_n"])
            series.extend(s)
            missing.extend(m)
        if not series:
            raise RuntimeError(f"{ex['table']}: no data returned, extract left unchanged")
        ex["series"], ex["requested_without_data"] = series, missing
        ex["release_time"] = release_time(session, ex["product_id"])
        ex["retrieved"] = today or date.today().isoformat()
        path.write_text(json.dumps(ex, indent=1), encoding="utf-8")
        written.append(path)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.dry_run:
        for key, name in EXTRACTS.items():
            ex = json.loads((RAW / name).read_text(encoding="utf-8"))
            n = sum(len(g["coordinates"]) for g in ex["requests"])
            print(f"{ex['table']}: {n} series in {sum(len(payloads(ex['product_id'], g['coordinates'], g['latest_n'])) for g in ex['requests'])} requests")
        return 0
    for p in refresh():
        print(f"updated {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
