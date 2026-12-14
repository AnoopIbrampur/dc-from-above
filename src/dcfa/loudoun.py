"""Loudoun County ground truth: data-center parcels and land-use structures.

Writes data/ground_truth/loudoun_dc_parcels.geojson and loudoun_structures.geojson.
Owner names pass through dcfa.names.safe_owner; individuals never reach disk.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import geopandas as gpd
import pandas as pd

from dcfa import geo, http
from dcfa.names import safe_owner
from dcfa.sources import LOUDOUN_DC_PARCELS, LOUDOUN_STRUCTURES, normalize_built_status

OUT = geo.ROOT / "data" / "ground_truth"
STRUCTURE_USES = ("COM_DATA_CENTER", "COM_LIGHT_IND_FLEX", "COM_HEAVY_IND")
PARCEL_FIELDS = ["OBJECTID_1", "Project", "Owner", "Ownership_Category", "Built_Status",
                 "Overall_SQ_FT", "Proposed_SQ_FT", "CONCATENATE_Permit_Number", "ZONING",
                 "PA_GIS_ACRE"]
STRUCTURE_FIELDS = ["OBJECTID", "LU_USE", "LU_DEVELOP_STATUS", "LU_NON_RES_SQ_FT",
                    "LU_BP_ISSUE_DATE", "LU_DEMOG_YEAR_BUILT", "LU_AS_OF_DATE"]


def arcgis_features(layer: str, where: str, fields: list[str], page: int = 1000) -> list[dict]:
    """All features of an ArcGIS layer query, as GeoJSON in WGS84, paging by offset."""
    feats: list[dict] = []
    offset = 0
    while True:
        raw = http.fetch(f"{layer}/query", {
            "where": where, "outFields": ",".join(fields), "outSR": "4326", "f": "geojson",
            "resultOffset": offset, "resultRecordCount": page, "orderByFields": fields[0]})
        batch = json.loads(raw).get("features", [])
        feats += batch
        if len(batch) < page:
            return feats
        offset += page


def _epoch_ms_to_date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, unit="ms", errors="coerce").dt.date.astype("string")


def build_parcels() -> gpd.GeoDataFrame:
    feats = arcgis_features(LOUDOUN_DC_PARCELS, "1=1", PARCEL_FIELDS)
    g = gpd.GeoDataFrame.from_features(feats, crs=geo.WGS84)
    g["Owner"] = g["Owner"].map(safe_owner)
    g["Built_Status"] = g["Built_Status"].map(normalize_built_status)
    g["area_m2"] = g.to_crs(geo.UTM).area.round()
    g["role"] = geo.assign_role(g)
    return g.rename(columns={"OBJECTID_1": "parcel_id"})


def build_structures() -> gpd.GeoDataFrame:
    where = "LU_USE IN (" + ",".join(f"'{u}'" for u in STRUCTURE_USES) + ")"
    g = gpd.GeoDataFrame.from_features(
        arcgis_features(LOUDOUN_STRUCTURES, where, STRUCTURE_FIELDS), crs=geo.WGS84)
    for c in ("LU_BP_ISSUE_DATE", "LU_AS_OF_DATE"):
        g[c] = _epoch_ms_to_date(g[c])
    # Year-built has placeholder values such as 1000; keep them visible but flag them.
    g["year_built_plausible"] = g["LU_DEMOG_YEAR_BUILT"].between(1950, datetime.now(UTC).year + 3)
    g["role"] = geo.assign_role(g)
    return g.rename(columns={"OBJECTID": "structure_id"})


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    parcels = build_parcels()
    parcels.to_file(OUT / "loudoun_dc_parcels.geojson", driver="GeoJSON")
    print(f"parcels: {len(parcels)}")
    print(pd.crosstab(parcels.Built_Status, parcels.role, margins=True))
    print(f"owners redacted as non-organizations: {(parcels.Owner.str.startswith('[')).sum()}")
    s = build_structures()
    s.to_file(OUT / "loudoun_structures.geojson", driver="GeoJSON")
    print(f"\nstructures: {len(s)}")
    print(pd.crosstab(s.LU_USE, s.role, margins=True))
    dc = s[s.LU_USE == "COM_DATA_CENTER"]
    print(f"\nCOM_DATA_CENTER with BP date: {dc.LU_BP_ISSUE_DATE.notna().sum()}, "
          f"plausible year built: {dc.year_built_plausible.sum()} of {len(dc)}")


if __name__ == "__main__":
    main()
