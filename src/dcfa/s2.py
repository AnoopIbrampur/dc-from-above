"""Monthly Sentinel-2 L2A series per site (PREREGISTRATION §5).

For each calendar month from S2_START, the least-cloudy scene per MGRS tile is used. For each
site polygon, per band, the median of pixels that the SCL band marks clear is taken.
Months with no clear pixel stay missing (the baseline fills them linearly).

Processing baseline 04.00+ scenes (from 2022-01-25) carry a +1000 offset in the stored
reflectance; it is removed so the series is continuous.
"""

from __future__ import annotations

from datetime import date

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import bounds as window_bounds
from rasterio.windows import from_bounds

from dcfa import geo, http, prereg
from dcfa.sources import PC_STAC

BANDS = ("B02", "B03", "B04", "B08", "B11", "B12")
CLEAR_SCL = (4, 5, 6, 7, 11)  # vegetation, bare soil, water, unclassified, snow
MAX_SCENE_CLOUD = 60


def months(start: str = prereg.S2_START, end: date | None = None) -> list[str]:
    end = end or date.today().replace(day=1)
    return [p.strftime("%Y-%m") for p in pd.period_range(start, end, freq="M")[:-1]]


def scenes_for_month(month: str, bbox) -> list[dict]:
    """Least-cloudy L2A item per MGRS tile intersecting bbox (w, s, e, n) in that month."""
    start = pd.Period(month)
    d = http.fetch_json(f"{PC_STAC}/search", method="POST", json_body={
        "collections": ["sentinel-2-l2a"], "bbox": list(bbox), "limit": 200,
        "datetime": f"{start.start_time:%Y-%m-%d}/{start.end_time:%Y-%m-%d}",
        "query": {"eo:cloud_cover": {"lt": MAX_SCENE_CLOUD}}})
    best: dict[str, dict] = {}
    for f in d["features"]:
        tile = f["properties"].get("s2:mgrs_tile")
        if tile not in best or (f["properties"]["eo:cloud_cover"]
                                < best[tile]["properties"]["eo:cloud_cover"]):
            best[tile] = f
    return [best[k] for k in sorted(best)]


def _offset(item: dict) -> int:
    pb = str(item["properties"].get("s2:processing_baseline", "0"))
    try:
        return 1000 if float(pb) >= 4.0 else 0
    except ValueError:
        return 0


def site_stats(item: dict, sites: gpd.GeoDataFrame) -> pd.DataFrame:
    """Median clear reflectance per band for each site in one scene (NaN when none clear)."""
    signed = {b: planetary_computer.sign(item["assets"][b]["href"]) for b in (*BANDS, "SCL")}
    rows = []
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        srcs = {b: rasterio.open(h) for b, h in signed.items()}
        try:
            ref = srcs["B04"]
            local = sites.to_crs(ref.crs)
            left, bottom, right, top = ref.bounds
            off = _offset(item)
            for sid, geom in zip(local.site_id, local.geometry, strict=True):
                x0, y0, x1, y1 = geom.bounds
                if x1 < left or x0 > right or y1 < bottom or y0 > top:
                    continue
                win = from_bounds(x0, y0, x1, y1, ref.transform).round_offsets().round_lengths()
                if win.width < 1 or win.height < 1:
                    win = win.__class__(win.col_off, win.row_off, max(1, win.width),
                                        max(1, win.height))
                tr = ref.window_transform(win)
                shape = (int(win.height), int(win.width))
                inside = ~geometry_mask([geom], shape, tr, all_touched=True)
                # every band (10 m, 20 m) is read over the same ground box, on the 10 m grid
                box = window_bounds(win, ref.transform)

                def read(band: str, box=box, shape=shape) -> np.ndarray:
                    src = srcs[band]
                    return src.read(1, window=from_bounds(*box, src.transform), out_shape=shape,
                                    boundless=True, fill_value=0)

                ok = inside & np.isin(read("SCL"), CLEAR_SCL)
                row = {"site_id": sid, "n_px": int(inside.sum()), "n_clear": int(ok.sum())}
                for b in BANDS:
                    if ok.any():
                        v = read(b)
                        row[b] = float(np.median(v[ok]) - off) / 10_000
                    else:
                        row[b] = np.nan
                rows.append(row)
        finally:
            for s in srcs.values():
                s.close()
    out = pd.DataFrame(rows)
    if len(out):
        out["scene"] = item["id"]
        out["date"] = item["properties"]["datetime"][:10]
        out["cloud"] = item["properties"]["eo:cloud_cover"]
    return out


def indices(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["ndvi"] = (d.B08 - d.B04) / (d.B08 + d.B04)
    d["ndbi"] = (d.B11 - d.B08) / (d.B11 + d.B08)
    d["bsi"] = ((d.B11 + d.B04) - (d.B08 + d.B02)) / ((d.B11 + d.B04) + (d.B08 + d.B02))
    d["bright"] = (d.B02 + d.B03 + d.B04) / 3
    return d


def bbox_of(sites: gpd.GeoDataFrame) -> tuple[float, float, float, float]:
    w, s, e, n = sites.to_crs(geo.WGS84).total_bounds
    return (float(w), float(s), float(e), float(n))
