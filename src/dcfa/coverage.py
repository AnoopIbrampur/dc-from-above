"""PREREGISTRATION §3.4: would the test-frame rule catch recent data centers? (Loudoun only)

A parcel is covered if a frame building (Microsoft footprint >= 10,000 m2) has its
representative point inside the parcel. A structure point is covered if it lies within 25 m of
a frame building (structure points are approximate).
"""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd

from dcfa import geo, prereg

GT = geo.ROOT / "data" / "ground_truth"
DERIVED = geo.ROOT / "data" / "derived"
POINT_TOL_M = 25


def parcel_coverage(parcels: gpd.GeoDataFrame, frame: gpd.GeoDataFrame) -> pd.Series:
    pts = frame.set_geometry(frame.geometry.representative_point())
    hit = gpd.sjoin(parcels[["parcel_id", "geometry"]], pts[["geometry"]], predicate="contains")
    return parcels.parcel_id.isin(hit.parcel_id)


def point_coverage(points: gpd.GeoDataFrame, frame: gpd.GeoDataFrame) -> pd.Series:
    p = points.to_crs(geo.UTM)
    f = frame.to_crs(geo.UTM)
    near = gpd.sjoin_nearest(p[["geometry"]], f[["geometry"]], max_distance=POINT_TOL_M)
    return pd.Series(p.index.isin(near.index), index=points.index)


SOURCES = {
    "ms": "ms_buildings_nova_2500m2.parquet",
    "county": "county_buildings_loudoun_2500m2.parquet",
}


def merge_touching(g: gpd.GeoDataFrame, gap_m: float = 1.0) -> gpd.GeoDataFrame:
    """Dissolve footprints that touch (counties often split one building into roof parts)."""
    u = g.to_crs(geo.UTM).geometry.buffer(gap_m).union_all().buffer(-gap_m)
    parts = gpd.GeoDataFrame(geometry=list(getattr(u, "geoms", [u])), crs=geo.UTM)
    parts["area_m2"] = parts.area.round()
    return parts.to_crs(geo.WGS84)


def run(source: str = "ms", merge: bool = False) -> dict:
    if source == "county+ms":
        bld = pd.concat([gpd.read_parquet(DERIVED / SOURCES[k])[["area_m2", "geometry"]]
                         for k in ("county", "ms")], ignore_index=True)
        bld = gpd.GeoDataFrame(bld, crs=geo.WGS84)
    else:
        bld = gpd.read_parquet(DERIVED / SOURCES[source])
    if merge:
        bld = merge_touching(bld)
    frame = bld[bld.area_m2 >= prereg.MIN_FOOTPRINT_M2]
    parcels = gpd.read_file(GT / "loudoun_dc_parcels.geojson")
    s = gpd.read_file(GT / "loudoun_structures.geojson")
    dc = s[s.LU_USE == "COM_DATA_CENTER"].copy()
    dc["bp_year"] = pd.to_datetime(dc.LU_BP_ISSUE_DATE, errors="coerce").dt.year

    parcels["covered"] = parcel_coverage(parcels, frame)
    dc["covered"] = point_coverage(dc, frame)

    result = {"frame_rule": f"{source} footprint >= {prereg.MIN_FOOTPRINT_M2} m2"
              + (" (touching parts merged)" if merge else "")}
    for status, grp in parcels.groupby("Built_Status"):
        result[f"parcels {status}"] = [int(grp.covered.sum()), len(grp)]
    for label, grp in [("structures BP < 2021", dc[dc.bp_year < 2021]),
                       ("structures BP >= 2021", dc[dc.bp_year >= 2021]),
                       ("structures BP unknown", dc[dc.bp_year.isna()])]:
        result[label] = [int(grp.covered.sum()), len(grp)]
    for year, grp in dc.groupby("bp_year"):
        if year >= 2015:
            result[f"structures BP {int(year)}"] = [int(grp.covered.sum()), len(grp)]
    return result


def main() -> None:
    import sys

    runs = {"ms": ("ms", False), "county": ("county", False), "county_merged": ("county", True),
            "county+ms": ("county+ms", False)}
    names = sys.argv[1:] or list(runs)
    out = {}
    for name in names:
        out[name] = run(*runs[name])
        print(f"\n## {name}")
        for k, v in out[name].items():
            print(f"{k:32s} {v if isinstance(v, str) else f'{v[0]}/{v[1]} = {v[0] / v[1]:.0%}'}")
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "frame_coverage_loudoun.json"
    prev = json.loads(path.read_text()) if path.exists() else {}
    if "frame_rule" in prev:  # first version stored only the ms run
        prev = {"ms": prev}
    path.write_text(json.dumps({**prev, **out}, indent=2))


if __name__ == "__main__":
    main()
