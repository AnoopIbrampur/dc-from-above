"""Extract the monthly Sentinel-2 series for a set of site polygons (PREREGISTRATION §5.1).

Resumable: each month is written to data/derived/s2/<tag>/<YYYY-MM>.parquet and skipped if
present. When a site is covered by more than one tile in a month, the scene with more clear
pixels wins. Usage:

    python -m dcfa.s2_series data/train/train_sites.geojson train
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd

from dcfa import geo, s2

OUT_ROOT = geo.ROOT / "data" / "derived" / "s2"


def month_table(month: str, sites: gpd.GeoDataFrame) -> pd.DataFrame:
    parts = [s2.site_stats(item, sites) for item in s2.scenes_for_month(month, s2.bbox_of(sites))]
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame({"site_id": pd.Series(dtype=str)}).assign(month=month)
    d = pd.concat(parts, ignore_index=True)
    d = d.sort_values("n_clear", ascending=False).drop_duplicates("site_id")
    return d.assign(month=month)


def run(sites_path: Path, tag: str, months: list[str] | None = None) -> pd.DataFrame:
    sites = gpd.read_file(sites_path)[["site_id", "geometry"]]
    out_dir = OUT_ROOT / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    for m in months or s2.months():
        path = out_dir / f"{m}.parquet"
        if path.exists():
            continue
        t = time.time()
        for attempt in range(3):
            try:
                part = path.with_suffix(".part")  # a half-written month must not look finished
                month_table(m, sites).to_parquet(part)
                part.replace(path)
                print(f"{m} done in {time.time() - t:.0f}s", flush=True)
                break
            except Exception as e:  # noqa: BLE001 - network hiccups; retry then move on
                print(f"{m} attempt {attempt + 1} failed: {e}", flush=True)
                time.sleep(5 * 6**attempt)
    return load(tag)


def load(tag: str) -> pd.DataFrame:
    files = sorted((OUT_ROOT / tag).glob("*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True) if files else (
        pd.DataFrame())


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], sys.argv[3:] or None)
