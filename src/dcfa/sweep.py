"""Images and bookkeeping for the §3.2a sweep cells.

Each 1 km cell is shown on NAIP 2025 with a 150 m margin (objects that *touch* the cell count),
the cell outline in magenta and a 100-pixel grid so object positions can be read off in pixels.
Nothing from the frame, a model or a baseline is drawn: whether a swept object is in the frame
is decided afterwards, spatially, by `match_frame`.

Labels go to data/labels/sweep_objects.csv with one row per object:
cell_id, obj, px, py, label, status, confidence, tells, note
where (px, py) is the object's centre in image pixels (origin top-left). `to_points` turns them
into map points.
"""

from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry import Point

from dcfa import geo, naip

CELLS = geo.ROOT / "data" / "test_frame" / "sweep_cells.geojson"
FRAME = geo.ROOT / "data" / "test_frame" / "frame_sites.geojson"
OBJECTS = geo.ROOT / "data" / "labels" / "sweep_objects.csv"
OUT_DIR = geo.ROOT / "data" / "cache" / "sweep_chips"
IMG_PX = 1000
MARGIN_M = 150
MATCH_M = 100  # a swept object within this distance of a frame site counts as "in the frame"


def cell_box(geom_utm) -> tuple[float, float, float]:
    """Centre x, centre y and half-width (m) of the image around a cell."""
    x0, y0, x1, y1 = geom_utm.bounds
    half = max(x1 - x0, y1 - y0) / 2 + MARGIN_M
    return (x0 + x1) / 2, (y0 + y1) / 2, half


def pixel_to_utm(cx: float, cy: float, half: float, px: float, py: float) -> tuple[float, float]:
    scale = 2 * half / IMG_PX
    return cx - half + px * scale, cy + half - py * scale


def render_cell(cell_id: str, geom_wgs, year: int = 2025) -> Path | None:
    out = OUT_DIR / f"{cell_id}_{year}.png"
    if out.exists():
        return out
    g = gpd.GeoSeries([geom_wgs], crs=geo.WGS84).to_crs(geo.UTM).iloc[0]
    cx, cy, half = cell_box(g)
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(cx, cy)
    arr = naip.read_mosaic(lon, lat, year, half)
    if arr is None:
        return None
    img = Image.fromarray(arr).resize((IMG_PX, IMG_PX))
    d = ImageDraw.Draw(img)
    for k in range(100, IMG_PX, 100):
        d.line([(k, 0), (k, IMG_PX)], fill=(255, 255, 0), width=1)
        d.line([(0, k), (IMG_PX, k)], fill=(255, 255, 0), width=1)
        d.text((k + 2, 2), str(k), fill=(255, 255, 0))
        d.text((2, k + 2), str(k), fill=(255, 255, 0))
    ring = [((x - (cx - half)) / (2 * half) * IMG_PX, ((cy + half) - y) / (2 * half) * IMG_PX)
            for x, y in g.exterior.coords]
    d.line(ring, fill=(255, 0, 255), width=3)
    d.rectangle([0, IMG_PX - 18, 330, IMG_PX], fill=(0, 0, 0))
    d.text((4, IMG_PX - 15), f"{cell_id}  {int(2 * half)} m  NAIP {year}", fill=(255, 255, 0))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def render_all(workers: int = 4) -> int:
    cells = gpd.read_file(CELLS)
    with ThreadPoolExecutor(workers) as ex:
        done = list(ex.map(lambda r: render_cell(r[0], r[1]),
                           zip(cells.cell_id, cells.geometry, strict=True)))
    return sum(p is not None for p in done)


def read_objects(path: Path = OBJECTS) -> list[dict]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def to_points(rows: list[dict]) -> gpd.GeoDataFrame:
    cells = gpd.read_file(CELLS).to_crs(geo.UTM).set_index("cell_id")
    pts = []
    for r in rows:
        cx, cy, half = cell_box(cells.loc[r["cell_id"], "geometry"])
        pts.append(Point(pixel_to_utm(cx, cy, half, float(r["px"]), float(r["py"]))))
    return gpd.GeoDataFrame(rows, geometry=pts, crs=geo.UTM)


def match_frame(points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add `in_frame` (bool) and `frame_site` (nearest frame site within MATCH_M, or '')."""
    frame = gpd.read_file(FRAME).to_crs(geo.UTM)[["site_id", "geometry"]]
    j = gpd.sjoin_nearest(points, frame, how="left", max_distance=MATCH_M, distance_col="dist_m")
    j = j[~j.index.duplicated(keep="first")]
    out = points.copy()
    out["frame_site"] = j["site_id"].fillna("")
    out["in_frame"] = out["frame_site"] != ""
    return out


def summary(eligible_cells: int) -> dict:
    """Frame miss rate in the sweep (§3.2a): swept DC sites not in the frame, with weights."""
    import json

    pts = match_frame(to_points(read_objects()))
    dc = pts[pts.label == "dc"]
    missed = int((~dc.in_frame).sum())
    out = {
        "cells_swept": sum(1 for _ in OBJECTS.with_name("sweep_cells_reviewed.csv").open()) - 1,
        "eligible_cells": eligible_cells,
        "match_m": MATCH_M,
        "objects": len(pts),
        "by_label_in_frame": {f"{k[0]}|{'in' if k[1] else 'out'}": int(v)
                              for k, v in pts.groupby(["label", "in_frame"]).size().items()},
        "dc_swept": len(dc),
        "dc_missed_by_frame": missed,
        "missed_dc_weight": eligible_cells / 40,
        "missed_dc_weighted_estimate": missed * eligible_cells / 40,
    }
    path = OBJECTS.parent / "sweep_summary.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    pts.drop(columns="geometry").assign(
        x_utm=pts.geometry.x.round(1), y_utm=pts.geometry.y.round(1)
    ).to_csv(OBJECTS.parent / "sweep_objects_matched.csv", index=False)
    return out


if __name__ == "__main__":
    print(render_all(), "cells rendered")
