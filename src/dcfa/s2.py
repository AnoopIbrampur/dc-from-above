"""Monthly Sentinel-2 L2A series per site (PREREGISTRATION §5).

For each calendar month from S2_START, the least-cloudy scene per MGRS tile is used. For each
site polygon, per band, the median of pixels that the SCL band marks clear is taken.
Months with no clear pixel stay missing (the baseline fills them linearly).

Processing baseline 04.00+ scenes (from 2022-01-25) carry a +1000 offset in the stored
reflectance; it is removed so the series is continuous.
"""

from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer
import rasterio
from rasterio.errors import RasterioIOError
from rasterio.features import geometry_mask
from rasterio.io import MemoryFile
from rasterio.windows import Window, from_bounds
from rasterio.windows import bounds as window_bounds
from rasterio.windows import transform as window_transform

from dcfa import geo, http, prereg
from dcfa.sources import PC_STAC

BANDS = ("B02", "B03", "B04", "B08", "B11", "B12")
CLEAR_SCL = (4, 5, 6, 7, 11)  # vegetation, bare soil, water, unclassified, snow
MAX_SCENE_CLOUD = 60
BLOCK_TRIES = 5
# A read that was cut off must not be served again from GDAL's cache, and a silent connection counts as cut off.
REMOTE = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_NON_CACHED": "/vsicurl/",
          "GDAL_HTTP_LOW_SPEED_TIME": "60", "GDAL_HTTP_LOW_SPEED_LIMIT": "100"}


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


def _site_windows(ref, local: gpd.GeoDataFrame) -> list[tuple]:
    """(site, geometry, window, ground box) on the 10 m grid for every site the scene covers."""
    left, bottom, right, top = ref.bounds
    out = []
    for sid, geom in zip(local.site_id, local.geometry, strict=True):
        x0, y0, x1, y1 = geom.bounds
        if x1 < left or x0 > right or y1 < bottom or y0 > top:
            continue
        win = from_bounds(x0, y0, x1, y1, ref.transform).round_offsets().round_lengths()
        if win.width < 1 or win.height < 1:
            win = win.__class__(win.col_off, win.row_off, max(1, win.width), max(1, win.height))
        out.append((sid, geom, win, window_bounds(win, ref.transform)))
    return out


def needed_blocks(src, boxes: list[tuple]) -> list[Window]:
    """The file blocks that the ground boxes touch, with one pixel to spare on each side."""
    bh, bw = src.block_shapes[0]
    need = set()
    for box in boxes:
        w = from_bounds(*box, src.transform)
        r0, r1 = max(0, math.floor(w.row_off) - 1), min(src.height, math.ceil(w.row_off + w.height) + 1)
        c0, c1 = max(0, math.floor(w.col_off) - 1), min(src.width, math.ceil(w.col_off + w.width) + 1)
        if r0 < r1 and c0 < c1:
            need |= {(r, c) for r in range(r0 // bh, (r1 - 1) // bh + 1) for c in range(c0 // bw, (c1 - 1) // bw + 1)}
    return [Window(c * bw, r * bh, min(bw, src.width - c * bw), min(bh, src.height - r * bh)) for r, c in sorted(need)]


def local_copy(href: str, boxes: list[tuple], wait: float = 2.0) -> MemoryFile:
    """The band as an in-memory file that holds only the needed blocks, each downloaded once.

    Reading site by site from the remote file gives the same pixels but fetches shared blocks many times.
    When the host cuts a read off, the file is reopened and only that block is read again; a block that
    keeps failing raises, so a gap is never filled with zeros."""
    mem = MemoryFile()
    with rasterio.Env(**REMOTE):
        src = rasterio.open(href)
        try:
            bh, bw = src.block_shapes[0]
            with mem.open(driver="GTiff", width=src.width, height=src.height, count=1, dtype=src.dtypes[0],
                          crs=src.crs, transform=src.transform, nodata=src.nodata, tiled=True, blockxsize=bw,
                          blockysize=bh, sparse_ok=True) as dst:
                for w in needed_blocks(src, boxes):
                    for left in reversed(range(BLOCK_TRIES)):
                        try:
                            block = src.read(1, window=w)
                            break
                        except RasterioIOError:
                            if not left:
                                raise
                            src.close()
                            time.sleep(wait * (BLOCK_TRIES - left))
                            src = rasterio.open(href)
                    dst.write(block, 1, window=w)
        finally:
            src.close()
    return mem


def site_stats(item: dict, sites: gpd.GeoDataFrame) -> pd.DataFrame:
    """Median clear reflectance per band for each site in one scene (NaN when none clear)."""
    signed = {b: planetary_computer.sign(item["assets"][b]["href"]) for b in (*BANDS, "SCL")}
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(signed["B04"]) as ref:
        todo, transform = _site_windows(ref, sites.to_crs(ref.crs)), ref.transform
    if not todo:
        return pd.DataFrame()
    boxes = [box for *_, box in todo]
    with ThreadPoolExecutor(len(signed)) as ex:  # one thread per band
        mems = dict(zip(signed, ex.map(lambda h: local_copy(h, boxes), signed.values()), strict=True))
    off = _offset(item)
    rows = []
    srcs = {b: m.open() for b, m in mems.items()}
    try:
        for sid, geom, win, box in todo:
            shape = (int(win.height), int(win.width))
            inside = ~geometry_mask([geom], shape, window_transform(win, transform), all_touched=True)

            # every band (10 m, 20 m) is read over the same ground box, on the 10 m grid
            def read(band: str, box=box, shape=shape) -> np.ndarray:
                src = srcs[band]
                return src.read(1, window=from_bounds(*box, src.transform), out_shape=shape,
                                boundless=True, fill_value=0)

            ok = inside & np.isin(read("SCL"), CLEAR_SCL)
            row = {"site_id": sid, "n_px": int(inside.sum()), "n_clear": int(ok.sum())}
            for b in BANDS:
                row[b] = float(np.median(read(b)[ok]) - off) / 10_000 if ok.any() else np.nan
            rows.append(row)
    finally:
        for s in (*srcs.values(), *mems.values()):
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
