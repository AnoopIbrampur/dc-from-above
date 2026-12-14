"""Microsoft (Bing) ML building footprints for Northern Virginia, from Planetary Computer.

The footprints were detected on imagery from 2014-2021 (processed 2023-04-25), so buildings
finished after that are missing: PREREGISTRATION §3.4 measures how much that matters.
Data: ODbL. Only the zoom-9 quadkey tiles that touch the study box are downloaded.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
import planetary_computer as pc
import shapely

from dcfa import geo, http
from dcfa.sources import NOVA_BBOX

ACCOUNT, CONTAINER = "bingmlbuildings", "footprints"
BASE = f"https://{ACCOUNT}.blob.core.windows.net/{CONTAINER}"
PREFIX = "delta/2023-04-25/ml-buildings.parquet/RegionName=UnitedStates/quadkey="
RAW = geo.ROOT / "data" / "raw" / "msbuildings"
MIN_KEEP_M2 = 2_500  # smallest size any preregistered rule uses


def quadkey(lon: float, lat: float, z: int = 9) -> str:
    s = math.sin(math.radians(lat))
    x, y = (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)
    tx, ty, key = int(x * 2**z), int(y * 2**z), ""
    for i in range(z, 0, -1):
        m = 1 << (i - 1)
        key += str((1 if tx & m else 0) + (2 if ty & m else 0))
    return key


def tiles_for_bbox(bbox=NOVA_BBOX, z: int = 9, step: float = 0.05) -> list[str]:
    s, w, n, e = bbox
    keys = set()
    lat = s
    while lat <= n + 1e-9:
        lon = w
        while lon <= e + 1e-9:
            keys.add(quadkey(lon, lat, z))
            lon += step
        lat += step
    # The table stores the quadkey as an integer, so the leading zero is dropped.
    return sorted(k.lstrip("0") for k in keys)


def _token() -> str:
    return pc.sas.get_token(ACCOUNT, CONTAINER).token


def tile_files(qk: str, token: str) -> list[str]:
    xml = http.fetch(f"{BASE}?restype=container&comp=list&prefix={PREFIX}{qk}/&{token}",
                     cache=False).decode()
    return [n for n in re.findall(r"<Name>(.*?)</Name>", xml) if n.endswith(".parquet")]


def download_tile(qk: str, token: str) -> list[Path]:
    paths = []
    for name in tile_files(qk, token):
        out = RAW / qk / name.rsplit("/", 1)[-1]
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            data = http.fetch(f"{BASE}/{name}?{token}", cache=False, timeout=600)
            out.write_bytes(data)
        paths.append(out)
    return paths


def load(min_m2: float = MIN_KEEP_M2, bbox=NOVA_BBOX) -> gpd.GeoDataFrame:
    token = _token()
    s, w, n, e = bbox
    frames = []
    for qk in tiles_for_bbox(bbox):
        for p in download_tile(qk, token):
            df = pd.read_parquet(p, columns=["geometry"])
            g = gpd.GeoDataFrame(geometry=shapely.from_wkb(df.geometry), crs=geo.WGS84)
            g = g.cx[w:e, s:n]
            g["area_m2"] = g.to_crs(geo.UTM).area.round()
            frames.append(g[g.area_m2 >= min_m2])
    out = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=geo.WGS84)
    out["bldg_id"] = [f"ms{i}" for i in range(len(out))]
    return out


def main() -> None:
    g = load()
    g["role"] = geo.assign_role(g)
    out = geo.ROOT / "data" / "derived" / "ms_buildings_nova_2500m2.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    g.to_parquet(out)
    print(f"buildings >= {MIN_KEEP_M2} m2 in NoVA box: {len(g)}")
    print(pd.crosstab(g.role, g.area_m2 >= 10_000, margins=True))


if __name__ == "__main__":
    main()
