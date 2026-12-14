"""County-maintained building footprints: a candidate replacement for the test-frame source.

PREREGISTRATION §3.4 found that Microsoft's footprints (2014-2021 imagery) miss nearly all
data centers built since 2021. The counties maintain their own footprint layers, edited
continuously. This module pulls the large buildings from each so the same §3.4 coverage check
can be run on Loudoun's layer before any amendment is adopted.

Only footprint geometry, a type/status code and edit dates are kept; edit-user fields are
dropped.
"""

from __future__ import annotations

from dataclasses import dataclass

import geopandas as gpd
import pandas as pd

from dcfa import geo
from dcfa.loudoun import arcgis_features

DERIVED = geo.ROOT / "data" / "derived"
MIN_KEEP_M2 = 2_500


@dataclass(frozen=True)
class Layer:
    county: str
    url: str
    where: str  # coarse native-units area prefilter; a superset of >= MIN_KEEP_M2
    fields: tuple[str, ...]
    date_fields: tuple[str, ...]


LAYERS = {
    "loudoun": Layer(
        "Loudoun", "https://logis.loudoun.gov/gis/rest/services/COL_cache/BaseLayers/MapServer/3",
        "SHAPE_Area > 20000",  # ftUS^2 (State Plane VA North)
        ("OBJECTID", "BL_SOURCE", "BL_TYPE", "BL_UPD_DATE"), ("BL_UPD_DATE",)),
    "prince_william": Layer(
        "Prince William",
        "https://gisweb.pwcva.gov/arcgis/rest/services/GTS/Built_Environment/MapServer/3",
        "Shape.STArea() > 20000",  # ftUS^2
        ("OBJECTID", "StructureType", "StructureStatus", "DataSource", "CreateDate",
         "LastEditDate"), ("CreateDate", "LastEditDate")),
    "fairfax": Layer(
        "Fairfax",
        "https://services1.arcgis.com/ioennV6PpG5Xodq0/arcgis/rest/services/Buildings/"
        "FeatureServer/0",
        "Shape__Area > 2500",  # web-mercator m^2, inflated ~1.6x at this latitude
        ("OBJECTID", "TYPE", "SOURCE", "EFFECTIVE_DATE", "created_date", "last_edited_date"),
        ("EFFECTIVE_DATE", "created_date", "last_edited_date")),
}


def load(key: str) -> gpd.GeoDataFrame:
    layer = LAYERS[key]
    feats = arcgis_features(layer.url, layer.where, list(layer.fields))
    g = gpd.GeoDataFrame.from_features(feats, crs=geo.WGS84)
    for c in layer.date_fields:
        g[c] = pd.to_datetime(g[c], unit="ms", errors="coerce")
    g["area_m2"] = g.to_crs(geo.UTM).area.round()
    g = g[g.area_m2 >= MIN_KEEP_M2].copy()
    g["county_layer"] = layer.county
    return g.reset_index(drop=True)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    for key, layer in LAYERS.items():
        g = load(key)
        g.to_parquet(DERIVED / f"county_buildings_{key}_2500m2.parquet")
        big = g[g.area_m2 >= 10_000]
        print(f"\n{layer.county}: {len(g)} buildings >= 2,500 m2, {len(big)} >= 10,000 m2")
        for c in layer.date_fields:
            yrs = big[c].dt.year.value_counts().sort_index()
            print(f"  {c} (>=10k m2) by year: {dict(yrs.tail(8).astype(int))}"
                  f"  max={big[c].max()}")


if __name__ == "__main__":
    main()
