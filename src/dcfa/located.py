"""Join geocodes and photo verdicts into the located DEQ site table (docs/LOCATING.md)."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd

from dcfa import geo

GT = geo.ROOT / "data" / "ground_truth"
RANK = {"confirmed": 0, "plausible": 1, "rejected": 2}


def build() -> gpd.GeoDataFrame:
    pts = gpd.read_file(GT / "deq_geocoded.geojson")
    checks = pd.read_csv(GT / "deq_photo_check.csv")
    pts = pts.merge(checks[["point_id", "verdict", "tells_seen", "note"]],
                    left_on="id", right_on="point_id", how="left")
    pts["verdict"] = pts.verdict.fillna("not geocoded")
    pts["role"] = geo.assign_role(pts.set_geometry(pts.geometry.fillna(
        gpd.GeoSeries.from_xy([0], [0], crs=geo.WGS84).iloc[0])))
    keep = pts[pts.verdict == "confirmed"].sort_values("id").groupby("site_id").head(1)
    return keep[["site_id", "id", "locality", "street", "role", "tells_seen", "note", "geometry"]]


def main() -> None:
    located = build()
    located.to_file(GT / "deq_sites_located.geojson", driver="GeoJSON")
    print(located.drop(columns="geometry").to_string(index=False))
    print(located.role.value_counts().to_string())


if __name__ == "__main__":
    main()
