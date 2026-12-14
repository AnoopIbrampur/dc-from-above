"""Study-area boundaries and the preregistered spatial split (PREREGISTRATION §2)."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd

from dcfa import http, prereg
from dcfa.sources import TEST_FIPS, TIGER_COUNTIES, TRAIN_FIPS

ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_DIR = ROOT / "data" / "boundaries"
WGS84 = "EPSG:4326"
UTM = "EPSG:32618"  # UTM zone 18N: metres, covers Northern Virginia


def fetch_counties(fips: list[str]) -> gpd.GeoDataFrame:
    codes = ",".join(f"'{f[2:]}'" for f in fips)
    raw = http.fetch(f"{TIGER_COUNTIES}/query", {
        "where": f"STATE='51' AND COUNTY IN ({codes})", "outFields": "GEOID,NAME",
        "outSR": "4326", "f": "geojson"})
    gdf = gpd.GeoDataFrame.from_features(json.loads(raw)["features"], crs=WGS84)
    return gdf.sort_values("GEOID").reset_index(drop=True)


def build_split(counties: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One row per role: train, buffer (used nowhere), test. Geometry in WGS84."""
    c = counties.to_crs(UTM)
    loudoun = c[c.GEOID.isin(TRAIN_FIPS)].union_all()
    test = c[c.GEOID.isin(TEST_FIPS)].union_all()
    buffer_zone = loudoun.intersection(test.buffer(prereg.BUFFER_KM * 1000))
    train = loudoun.difference(buffer_zone)
    out = gpd.GeoDataFrame(
        {"role": ["train", "buffer", "test"]}, geometry=[train, buffer_zone, test], crs=UTM
    )
    out["area_km2"] = (out.area / 1e6).round(1)
    return out.to_crs(WGS84)


def load_split() -> gpd.GeoDataFrame:
    return gpd.read_file(BOUNDARY_DIR / "split.geojson")


def assign_role(points: gpd.GeoDataFrame, split: gpd.GeoDataFrame | None = None) -> list[str]:
    """'train' | 'buffer' | 'test' | 'outside' for each geometry (by representative point)."""
    split = split if split is not None else load_split()
    reps = points.to_crs(WGS84).geometry.representative_point()
    roles = []
    for p in reps:
        hit = [r for r, g in zip(split.role, split.geometry, strict=True) if g.contains(p)]
        roles.append(hit[0] if hit else "outside")
    return roles


def main() -> None:
    BOUNDARY_DIR.mkdir(parents=True, exist_ok=True)
    counties = fetch_counties(sorted({**TRAIN_FIPS, **TEST_FIPS}))
    counties.to_file(BOUNDARY_DIR / "counties.geojson", driver="GeoJSON")
    split = build_split(counties)
    split.to_file(BOUNDARY_DIR / "split.geojson", driver="GeoJSON")
    print(counties[["GEOID", "NAME"]].to_string(index=False))
    print(split[["role", "area_km2"]].to_string(index=False))


if __name__ == "__main__":
    main()
