"""NAIP aerial-photo chips from Microsoft Planetary Computer.

`chip(lon, lat, year)` returns an RGB uint8 array of a square around the point, read straight
from the signed cloud-optimized GeoTIFF (only the needed window is downloaded). PNGs are
cached under data/cache/chips/.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import planetary_computer
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.windows import from_bounds

from dcfa import geo, http
from dcfa.sources import PC_STAC

CHIP_DIR = geo.ROOT / "data" / "cache" / "chips"


def items_at(lon: float, lat: float) -> list[dict]:
    """All NAIP items covering the point, oldest first (search response cached)."""
    d = http.fetch_json(f"{PC_STAC}/search", method="POST", json_body={
        "collections": ["naip"], "limit": 100,
        "intersects": {"type": "Point", "coordinates": [lon, lat]}})
    return sorted(d["features"], key=lambda f: f["properties"]["datetime"])


def item_for_year(lon: float, lat: float, year: int) -> dict | None:
    hits = [f for f in items_at(lon, lat) if f["properties"]["datetime"].startswith(str(year))]
    return hits[-1] if hits else None


def read_chip(item: dict, lon: float, lat: float, half_m: float, px: int | None = None) -> np.ndarray:
    """The square around the point, at native resolution, or at `px` pixels from the overviews."""
    href = planetary_computer.sign(item["assets"]["image"]["href"])
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(href) as src:
        x, y = Transformer.from_crs(geo.WGS84, src.crs, always_xy=True).transform(lon, lat)
        win = from_bounds(x - half_m, y - half_m, x + half_m, y + half_m, src.transform)
        shape = None if px is None else (3, px, px)
        arr = src.read([1, 2, 3], window=win, boundless=True, fill_value=0, out_shape=shape)
    return np.moveaxis(arr, 0, -1)


def items_in_box(lon: float, lat: float, half_m: float, year: int) -> list[dict]:
    """NAIP items of `year` intersecting a square of half-size half_m around the point."""
    dlat = half_m / 111_000
    dlon = half_m / (111_000 * np.cos(np.radians(lat)))
    d = http.fetch_json(f"{PC_STAC}/search", method="POST", json_body={
        "collections": ["naip"], "limit": 50,
        "bbox": [lon - dlon, lat - dlat, lon + dlon, lat + dlat],
        "datetime": f"{year}-01-01/{year}-12-31"})
    return sorted(d["features"], key=lambda f: f["properties"]["datetime"])


def read_mosaic(lon: float, lat: float, year: int, half_m: float,
                px: int | None = None) -> np.ndarray | None:
    """Like read_chip, but fills tile-edge gaps from neighbouring tiles of the same year."""
    out = None
    for item in reversed(items_in_box(lon, lat, half_m, year)):  # newest first
        arr = read_chip(item, lon, lat, half_m, px)
        if out is None:
            out = arr
        else:
            if arr.shape != out.shape:
                continue
            gap = (out == 0).all(axis=-1)
            out[gap] = arr[gap]
        if not (out == 0).all(axis=-1).any():
            break
    return out


def chip(lon: float, lat: float, year: int, half_m: float = 250, tag: str = "") -> Path | None:
    """Cached PNG of NAIP `year` centred on (lon, lat); None if no coverage that year."""
    name = f"{tag or f'{lon:.5f}_{lat:.5f}'}_{year}_{int(half_m)}.png"
    path = CHIP_DIR / name
    if path.exists():
        return path
    item = item_for_year(lon, lat, year)
    if item is None:
        return None
    arr = read_chip(item, lon, lat, half_m)
    CHIP_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(arr)
    if max(img.size) > 1000:
        img.thumbnail((1000, 1000))
    img.save(path)
    return path
