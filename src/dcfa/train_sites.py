"""Loudoun training sites for the baseline and model (PREREGISTRATION §4).

- DC: the county's data-center parcels whose role is `train` (the 2 km buffer is used nowhere).
  Status comes from the parcel's Built_Status; "BUILT/UNDER CONSTRUCTION" counts as under
  construction because part of the parcel is still being built.
- Warehouse / other: the hand-labeled random structure sample (negatives_labels.csv). Each
  structure point is matched to the county footprint polygon that contains it (or the nearest
  within 50 m); hand labels of `dc` or `cant_tell` are dropped from the negatives.

Written to data/train/train_sites.geojson (WGS84).
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd

from dcfa import geo

GT = geo.ROOT / "data" / "ground_truth"
OUT = geo.ROOT / "data" / "train" / "train_sites.geojson"
NEG_MATCH_M = 50


def dc_sites() -> gpd.GeoDataFrame:
    p = gpd.read_file(GT / "loudoun_dc_parcels.geojson")
    p = p[p.role == "train"].copy()
    p["status"] = p.Built_Status.map(
        lambda s: "built" if str(s).strip().upper() == "BUILT" else "under_construction")
    p["site_id"] = "L" + p.parcel_id.astype(int).map("{:04d}".format)
    p["label"] = "dc"
    p["source"] = "loudoun_dc_parcels"
    return p[["site_id", "label", "status", "source", "geometry"]].to_crs(geo.WGS84)


def negative_sites() -> gpd.GeoDataFrame:
    sample = pd.read_csv(GT / "negatives_sample.csv")
    labels = pd.read_csv(GT / "negatives_labels.csv")
    neg = sample.merge(labels, on="structure_id")
    neg = neg[neg.label.isin(["warehouse", "other"])]
    pts = gpd.GeoDataFrame(neg, geometry=gpd.points_from_xy(neg.lon, neg.lat),
                           crs=geo.WGS84).to_crs(geo.UTM)
    b = gpd.read_parquet(GT.parent / "derived" / "county_buildings_loudoun_2500m2.parquet")
    b = b.to_crs(geo.UTM)[["geometry"]]
    j = gpd.sjoin_nearest(pts, b, how="inner", max_distance=NEG_MATCH_M)
    j = j[~j.index.duplicated(keep="first")]
    j["geometry"] = b.geometry.loc[j.index_right].values
    j["site_id"] = "N" + j.structure_id.astype(int).astype(str)
    j["source"] = "negatives_sample"
    out = gpd.GeoDataFrame(j[["site_id", "label", "status", "source"]],
                           geometry=j.geometry.values, crs=geo.UTM)
    return out.to_crs(geo.WGS84)


def build() -> gpd.GeoDataFrame:
    sites = pd.concat([dc_sites(), negative_sites()], ignore_index=True)
    sites = gpd.GeoDataFrame(sites, crs=geo.WGS84)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sites.to_file(OUT, driver="GeoJSON")
    return sites


if __name__ == "__main__":
    s = build()
    print(len(s), s.groupby(["label", "status"]).size().to_dict())
