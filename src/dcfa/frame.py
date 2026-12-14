"""Build the test frame (PREREGISTRATION §3.1 as amended) and the sweep cells (§3.2a).

Outputs in data/test_frame/:
  frame_buildings.geojson  every candidate footprint/point with its source
  frame_sites.geojson      footprints merged at CLUSTER_M into sites (the labeling unit)
  sweep_cells.geojson      the 40 randomly drawn 1 km cells
  MANIFEST.json            counts and sha256 of each file, committed before any labeling
No model, baseline or satellite-index output is used anywhere here.
"""

from __future__ import annotations

import hashlib
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from dcfa import geo, prereg
from dcfa.loudoun import arcgis_features

DERIVED = geo.ROOT / "data" / "derived"
GT = geo.ROOT / "data" / "ground_truth"
OUT = geo.ROOT / "data" / "test_frame"
FAIRFAX_PLANNED = ("https://services1.arcgis.com/ioennV6PpG5Xodq0/arcgis/rest/services/"
                   "Buildings_Planned_and_Buildings_Use_GFA/FeatureServer/0")


def _in_test(g: gpd.GeoDataFrame, split: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    return g[np.array(geo.assign_role(g, split)) == "test"]


def fairfax_planned() -> gpd.GeoDataFrame:
    statuses = ",".join(f"'{s}'" for s in prereg.PLANNED_STATUSES)
    feats = arcgis_features(FAIRFAX_PLANNED, f"STATUS IN ({statuses})",
                            ["OBJECTID", "STATUS", "TYPE", "STATUS_CHANGE_DATE"])
    g = gpd.GeoDataFrame.from_features(feats, crs=geo.WGS84)
    g["area_m2"] = g.to_crs(geo.UTM).area.round()
    return g


def candidate_buildings(split: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    big = prereg.MIN_FOOTPRINT_M2
    parts = []
    for key in ("fairfax", "prince_william"):
        g = gpd.read_parquet(DERIVED / f"county_buildings_{key}_2500m2.parquet")
        g = g[g.area_m2 >= big]
        src = np.where(g.get("StructureStatus", pd.Series(index=g.index)).eq("Pending"),
                       f"county_{key}_pending", f"county_{key}")
        parts.append(gpd.GeoDataFrame({"source": src, "area_m2": g.area_m2},
                                      geometry=g.geometry, crs=geo.WGS84))
    ms = gpd.read_parquet(DERIVED / "ms_buildings_nova_2500m2.parquet")
    ms = ms[ms.area_m2 >= big]
    parts.append(gpd.GeoDataFrame({"source": "microsoft", "area_m2": ms.area_m2},
                                  geometry=ms.geometry, crs=geo.WGS84))
    pl = fairfax_planned()
    pl = pl[pl.area_m2 >= big]
    parts.append(gpd.GeoDataFrame({"source": "fairfax_planned", "area_m2": pl.area_m2,
                                   "status": pl.STATUS}, geometry=pl.geometry, crs=geo.WGS84))
    allb = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=geo.WGS84)
    return _in_test(allb, split)


def deq_candidates(split: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Footprints >= DEQ_MIN within DEQ_RADIUS of a confident geocode; else the point itself."""
    pts = gpd.read_file(GT / "deq_geocoded.geojson")
    pts = _in_test(pts[pts.confident & pts.geometry.notna()], split).to_crs(geo.UTM)
    small = [gpd.read_parquet(DERIVED / f"county_buildings_{k}_2500m2.parquet")
             for k in ("fairfax", "prince_william")]
    small.append(gpd.read_parquet(DERIVED / "ms_buildings_nova_2500m2.parquet"))
    fp = gpd.GeoDataFrame(pd.concat([s[["area_m2", "geometry"]] for s in small]),
                          crs=geo.WGS84).to_crs(geo.UTM)
    fp = fp[fp.area_m2 >= prereg.DEQ_MIN_FOOTPRINT_M2]
    rows = []
    for _, p in pts.iterrows():
        near = fp[fp.distance(p.geometry) <= prereg.DEQ_RADIUS_M]
        if len(near):
            for _, b in near.iterrows():
                rows.append({"source": "deq", "deq_point": p.id, "area_m2": b.area_m2,
                             "geometry": b.geometry})
        else:
            rows.append({"source": "deq_point_only", "deq_point": p.id, "area_m2": 0.0,
                         "geometry": p.geometry})
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=geo.UTM).to_crs(geo.WGS84)


def merge_sites(b: gpd.GeoDataFrame, gap_m: float = prereg.CLUSTER_M) -> gpd.GeoDataFrame:
    """Single-linkage merge: features closer than gap_m share a site."""
    u = b.to_crs(geo.UTM).reset_index(drop=True)
    blobs = u.geometry.buffer(gap_m / 2).union_all()
    blobs = gpd.GeoDataFrame(geometry=list(getattr(blobs, "geoms", [blobs])), crs=geo.UTM)
    # stable order: west to east, then south to north, by blob centroid
    c = blobs.centroid
    blobs = blobs.iloc[np.lexsort((c.y.round(), c.x.round()))].reset_index(drop=True)
    blobs["site_id"] = [f"T{i:04d}" for i in range(len(blobs))]
    j = gpd.sjoin(u, blobs, predicate="intersects", how="left")
    agg = j.groupby("site_id").agg(
        n_features=("source", "size"),
        sources=("source", lambda s: "|".join(sorted(set(s)))),
        max_area_m2=("area_m2", "max"),
        deq_points=("deq_point", lambda s: "|".join(sorted(set(s.dropna())))),
    )
    hull = j.dissolve("site_id").geometry.convex_hull
    sites = gpd.GeoDataFrame(agg, geometry=hull, crs=geo.UTM).reset_index()
    return sites.to_crs(geo.WGS84)


def sweep_cells(split: gpd.GeoDataFrame, n: int = prereg.SWEEP_CELLS,
                cell: int = prereg.SWEEP_CELL_M) -> tuple[gpd.GeoDataFrame, int]:
    test = split[split.role == "test"].to_crs(geo.UTM).geometry.iloc[0]
    x0, y0, x1, y1 = (int(v // cell * cell) for v in test.bounds)
    cells = [box(x, y, x + cell, y + cell)
             for x in range(x0, x1 + cell, cell) for y in range(y0, y1 + cell, cell)]
    g = gpd.GeoDataFrame(geometry=cells, crs=geo.UTM)
    g = g[g.centroid.within(test)].reset_index(drop=True)
    g["cell_id"] = [f"C{int(b[0])}_{int(b[1])}" for b in g.geometry.bounds.values]
    pick = g.sample(n=n, random_state=prereg.SEED).sort_values("cell_id")
    return pick.to_crs(geo.WGS84).reset_index(drop=True), len(g)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    split = geo.load_split()
    b = pd.concat([candidate_buildings(split), deq_candidates(split)], ignore_index=True)
    b = gpd.GeoDataFrame(b, crs=geo.WGS84)
    sites = merge_sites(b)
    cells, n_eligible = sweep_cells(split)
    files = {"frame_buildings.geojson": b, "frame_sites.geojson": sites,
             "sweep_cells.geojson": cells}
    for name, g in files.items():
        g.to_file(OUT / name, driver="GeoJSON")
    manifest = {
        "built": "2026-12-14", "rule": "PREREGISTRATION Amendment 1",
        "features_by_source": b.source.value_counts().to_dict(),
        "sites": len(sites), "sites_with_deq_point": int((sites.deq_points != "").sum()),
        "sweep_cells": len(cells), "sweep_eligible_cells": n_eligible,
        "fallback_triggered": len(sites) > prereg.FALLBACK_FRAME_MAX,
        "sha256": {n: hashlib.sha256((OUT / n).read_bytes()).hexdigest() for n in files},
    }
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({k: v for k, v in manifest.items() if k != "sha256"}, indent=2))


if __name__ == "__main__":
    main()
