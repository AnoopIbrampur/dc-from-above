"""Loudoun training sites for the baseline and model (PREREGISTRATION §4).

Training sites are built the way the test frame is built (§3.1), so that thresholds tuned on
them transfer to the test sites:

1. Candidate buildings: Loudoun county footprints and Microsoft footprints of at least
   MIN_FOOTPRINT_M2, in the train role only (the 2 km buffer is used nowhere).
2. Merged into sites by single linkage at CLUSTER_M (`frame.merge_sites`).
3. Labels:
   - **dc** if the site touches a train "Existing Data Center Parcel" or contains a
     `COM_DATA_CENTER` structure point. Status is under_construction if any such parcel is
     "UNDER CONSTRUCTION" or "BUILT/UNDER CONSTRUCTION".
   - **dc, parcel only:** an under-construction DC parcel that touches no candidate building
     becomes its own site with the parcel polygon, flagged `geom=parcel`. These are the
     newest sites, which footprints have not caught yet; the test frame cannot hold such
     sites, so they are kept but flagged.
   - **warehouse / other:** sites containing a hand-labeled negative structure point
     (negatives_labels.csv). A negative with no candidate site within NEG_MATCH_M falls
     back to its ≥2,500 m² county footprint, flagged `geom=small_footprint`.
   - Every other candidate site is **unlabeled** and is not used for training.

Written to data/train/train_sites.geojson (WGS84).
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from dcfa import frame, geo, prereg

GT = geo.ROOT / "data" / "ground_truth"
DERIVED = geo.ROOT / "data" / "derived"
OUT = geo.ROOT / "data" / "train" / "train_sites.geojson"
NEG_MATCH_M = 50
NEG_V2 = geo.ROOT / "data" / "labels" / "train_negatives_v2.csv"


def _train_only(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    return g[np.array(geo.assign_role(g)) == "train"]


def candidate_buildings() -> gpd.GeoDataFrame:
    big = prereg.MIN_FOOTPRINT_M2
    lo = gpd.read_parquet(DERIVED / "county_buildings_loudoun_2500m2.parquet")
    lo = lo[lo.area_m2 >= big]
    ms = gpd.read_parquet(DERIVED / "ms_buildings_nova_2500m2.parquet")
    ms = ms[ms.area_m2 >= big]
    parts = [gpd.GeoDataFrame({"source": "county_loudoun", "area_m2": lo.area_m2},
                              geometry=lo.geometry, crs=lo.crs).to_crs(geo.WGS84),
             gpd.GeoDataFrame({"source": "microsoft", "area_m2": ms.area_m2},
                              geometry=ms.geometry, crs=ms.crs).to_crs(geo.WGS84)]
    allb = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=geo.WGS84)
    allb["deq_point"] = None
    return _train_only(allb)


def build() -> gpd.GeoDataFrame:
    sites = frame.merge_sites(candidate_buildings()).to_crs(geo.UTM)
    sites["site_id"] = sites.site_id.str.replace("T", "R", regex=False)
    sites["label"], sites["status"], sites["geom"] = "", "", "footprints"

    parcels = gpd.read_file(GT / "loudoun_dc_parcels.geojson").to_crs(geo.UTM)
    parcels = parcels[parcels.role == "train"]
    uc = parcels.Built_Status.str.upper().str.contains("UNDER")
    structs = gpd.read_file(GT / "loudoun_structures.geojson").to_crs(geo.UTM)
    dc_pts = structs[(structs.LU_USE == "COM_DATA_CENTER") & (structs.role == "train")]

    hit_p = gpd.sjoin(sites, parcels[["geometry"]].assign(uc=uc.values), predicate="intersects")
    hit_s = gpd.sjoin(sites, dc_pts[["geometry"]], predicate="contains")
    is_dc = sites.index.isin(hit_p.index) | sites.index.isin(hit_s.index)
    uc_sites = set(hit_p[hit_p.uc].index)
    sites.loc[is_dc, "label"] = "dc"
    sites.loc[is_dc, "status"] = ["under_construction" if i in uc_sites else "built"
                                  for i in sites.index[is_dc]]

    # under-construction parcels that no candidate building touches
    touched = gpd.sjoin(parcels, sites[["geometry"]], predicate="intersects").index
    lone = parcels[uc & ~parcels.index.isin(touched)]
    lone_sites = gpd.GeoDataFrame({
        "site_id": [f"RP{int(i):04d}" for i in lone.parcel_id],
        "label": "dc", "status": "under_construction", "geom": "parcel",
        "n_features": 0, "sources": "loudoun_dc_parcels", "max_area_m2": lone.area,
    }, geometry=lone.geometry.values, crs=geo.UTM)

    # hand-labeled negatives
    neg = pd.read_csv(GT / "negatives_sample.csv").merge(
        pd.read_csv(GT / "negatives_labels.csv"), on="structure_id")
    neg = neg[neg.label.isin(["warehouse", "other"])]
    neg = neg.rename(columns={"label": "neg_label", "status": "neg_status"})
    pts = gpd.GeoDataFrame(neg, geometry=gpd.points_from_xy(neg.lon, neg.lat),
                           crs=geo.WGS84).to_crs(geo.UTM)
    j = gpd.sjoin_nearest(pts, sites[["site_id", "label", "geometry"]], how="left",
                          max_distance=NEG_MATCH_M)
    j = j[~j.index.duplicated(keep="first")]
    small_rows = []
    for _, r in j.iterrows():
        if isinstance(r.site_id, str) and r.label == "":
            sites.loc[sites.site_id == r.site_id, ["label", "status"]] = [r.neg_label,
                                                                          r.neg_status]
        elif not isinstance(r.site_id, str):
            small_rows.append(r)
    small = gpd.GeoDataFrame()
    if small_rows:
        sp = gpd.GeoDataFrame(small_rows, geometry=[r.geometry for r in small_rows],
                              crs=geo.UTM).drop(columns=["index_right"], errors="ignore")
        b = gpd.read_parquet(DERIVED / "county_buildings_loudoun_2500m2.parquet").to_crs(geo.UTM)
        m = gpd.sjoin_nearest(sp[["structure_id", "neg_label", "neg_status", "geometry"]],
                              b[["geometry"]], max_distance=NEG_MATCH_M)
        m = m[~m.index.duplicated(keep="first")]
        small = gpd.GeoDataFrame({
            "site_id": "RN" + m.structure_id.astype(int).astype(str),
            "label": m.neg_label.values, "status": m.neg_status.values,
            "geom": "small_footprint",
            "n_features": 1, "sources": "county_loudoun",
            "max_area_m2": b.geometry.loc[m.index_right].area.values,
        }, geometry=b.geometry.loc[m.index_right].values, crs=geo.UTM)

    # Amendment 2: hand-labeled random sample of non-DC candidate sites
    v2 = pd.read_csv(NEG_V2)
    v2 = v2[v2.label.isin(["dc", "warehouse", "other"])].set_index("site_id")
    take = sites.site_id.isin(v2.index) & (sites.label == "")
    sites.loc[take, "label"] = v2.loc[sites.site_id[take], "label"].values
    sites.loc[take, "status"] = v2.loc[sites.site_id[take], "status"].values
    sites.loc[take, "geom"] = "footprints_neg_v2"

    out = pd.concat([sites[sites.label != ""], lone_sites, small], ignore_index=True)
    # every site, fallback footprints included, must lie in the train role (not the buffer)
    out = _train_only(gpd.GeoDataFrame(out, crs=geo.UTM)).to_crs(geo.WGS84)
    out = out[["site_id", "label", "status", "geom", "n_features", "sources", "max_area_m2",
               "geometry"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_file(OUT, driver="GeoJSON")
    return out


if __name__ == "__main__":
    s = build()
    print(len(s), s.groupby(["label", "status", "geom"]).size().to_dict())
