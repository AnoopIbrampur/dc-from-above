"""Chips and contact sheets for hand-labeling test-frame sites (PREREGISTRATION §3.3).

Each site is shown on NAIP 2025 at close to native resolution: the chip spans the site's
extent plus a margin, the site outline is drawn, and nothing from any model or baseline is
shown. Labels go to data/labels/test_sites.csv.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer

from dcfa import geo, naip

FRAME = geo.ROOT / "data" / "test_frame" / "frame_sites.geojson"
CHIP_DIR = geo.ROOT / "data" / "cache" / "label_chips"
TILE_PX = 500
MARGIN_M = 60
MIN_HALF_M = 110


def site_half_m(geom_utm) -> float:
    x0, y0, x1, y1 = geom_utm.bounds
    return max(MIN_HALF_M, max(x1 - x0, y1 - y0) / 2 + MARGIN_M)


def render_site(site_id: str, geom_wgs, year: int = 2025) -> Path | None:
    out = CHIP_DIR / f"{site_id}_{year}.png"
    if out.exists():
        return out
    g_utm = gpd.GeoSeries([geom_wgs], crs=geo.WGS84).to_crs(geo.UTM).iloc[0]
    c = g_utm.centroid
    half = site_half_m(g_utm)
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(c.x, c.y)
    item = naip.item_for_year(lon, lat, year)
    if item is None:
        return None
    arr = naip.read_chip(item, lon, lat, half)
    img = Image.fromarray(arr).resize((TILE_PX, TILE_PX))
    d = ImageDraw.Draw(img)
    ring = g_utm.exterior.coords if g_utm.geom_type == "Polygon" else g_utm.buffer(30).exterior.coords
    px = [((x - (c.x - half)) / (2 * half) * TILE_PX, ((c.y + half) - y) / (2 * half) * TILE_PX)
          for x, y in ring]
    d.line(px, fill=(255, 0, 255), width=2)
    d.rectangle([0, 0, 230, 16], fill=(0, 0, 0))
    d.text((4, 2), f"{site_id}  {int(2 * half)} m  NAIP {year}", fill=(255, 255, 0))
    CHIP_DIR.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def render_all(workers: int = 6) -> int:
    sites = gpd.read_file(FRAME)
    with ThreadPoolExecutor(workers) as ex:
        done = list(ex.map(lambda r: render_site(r[0], r[1]),
                           zip(sites.site_id, sites.geometry, strict=True)))
    return sum(p is not None for p in done)


def sheet(site_ids: list[str], out: Path, year: int = 2025) -> Path:
    canvas = Image.new("RGB", (2 * TILE_PX, 2 * TILE_PX))
    for j, sid in enumerate(site_ids[:4]):
        p = CHIP_DIR / f"{sid}_{year}.png"
        if p.exists():
            canvas.paste(Image.open(p), ((j % 2) * TILE_PX, (j // 2) * TILE_PX))
    canvas.save(out)
    return out


def metres_per_px(geom_wgs) -> float:
    g = gpd.GeoSeries([geom_wgs], crs=geo.WGS84).to_crs(geo.UTM).iloc[0]
    return float(np.round(2 * site_half_m(g) / TILE_PX, 2))


if __name__ == "__main__":
    print(render_all())
