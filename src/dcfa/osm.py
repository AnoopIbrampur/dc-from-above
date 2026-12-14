"""OpenStreetMap look-alikes (warehouses, industrial buildings and land) for negatives.

Data (c) OpenStreetMap contributors, ODbL 1.0. Name tags are dropped: we keep only the
OSM id and the land-use tags we select on.
"""

from __future__ import annotations

import json

import geopandas as gpd
from shapely.geometry import Polygon

from dcfa import geo, http
from dcfa.sources import NOVA_BBOX, OVERPASS

SELECTORS = {
    "building=warehouse": 'way["building"="warehouse"]',
    "building=industrial": 'way["building"="industrial"]',
    "building=data_center": 'way["building"="data_center"]',
    "landuse=industrial": 'way["landuse"="industrial"]',
}
KEEP_TAGS = ("building", "landuse", "industrial", "telecom")


def query(selector: str, bbox=NOVA_BBOX) -> list[dict]:
    s, w, n, e = bbox
    q = f"[out:json][timeout:170];{selector}({s},{w},{n},{e});out tags geom;"
    raw = http.fetch(OVERPASS, method="POST", form={"data": q}, interval=5.0, timeout=200)
    return json.loads(raw)["elements"]


def to_gdf(elements: list[dict], kind: str) -> gpd.GeoDataFrame:
    rows, geoms = [], []
    for el in elements:
        pts = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
        if len(pts) < 4 or pts[0] != pts[-1]:
            continue  # open way: not an area
        tags = el.get("tags", {})
        rows.append({"osm_id": f"way/{el['id']}", "kind": kind,
                     **{t: tags.get(t) for t in KEEP_TAGS}})
        geoms.append(Polygon(pts))
    g = gpd.GeoDataFrame(rows, geometry=geoms, crs=geo.WGS84)
    if len(g):
        g["area_m2"] = g.to_crs(geo.UTM).area.round()
    return g


def main() -> None:
    import pandas as pd

    parts = [to_gdf(query(sel), kind) for kind, sel in SELECTORS.items()]
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=geo.WGS84)
    g["role"] = geo.assign_role(g)
    out = geo.ROOT / "data" / "ground_truth" / "osm_lookalikes.geojson"
    g.to_file(out, driver="GeoJSON")
    print(pd.crosstab(g.kind, g.role, margins=True))


if __name__ == "__main__":
    main()
