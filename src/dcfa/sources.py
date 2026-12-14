"""Endpoints and live checks for every data source the project depends on.

`python scripts/check_sources.py` re-runs all checks and prints counts. Checks bypass the
cache on purpose: the point is to see what the servers say today.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

import requests

from dcfa import http

PC_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
PC_COLLECTIONS = [
    "naip", "sentinel-2-l2a", "sentinel-1-rtc", "landsat-c2-l2",
    "hls2-s30", "hls2-l30", "io-lulc-annual-v02", "ms-buildings",
]
# collection -> an asset key worth downloading from it
PC_PROBE_ASSETS = {"naip": "image", "sentinel-2-l2a": "B04", "sentinel-1-rtc": "vv",
                   "landsat-c2-l2": "lwir11"}
ASHBURN = (-77.487, 39.043)  # lon, lat

LOUDOUN_DC_PARCELS = (
    "https://services1.arcgis.com/MxjRokvPm7bjslyR/arcgis/rest/services/"
    "Existing_Data_Center_Parcel/FeatureServer/1"
)
LOUDOUN_STRUCTURES = "https://logis.loudoun.gov/gis/rest/services/Projects/BuildOut_LandUse/MapServer/0"
LOUDOUN_PERMITS = "https://logis.loudoun.gov/gis/rest/services/Projects/PermitDashboard/MapServer/0"
LOUDOUN_DASHBOARD = "https://www.loudoun.gov/6439"
CENSUS_GEOCODER = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
TIGER_COUNTIES = (
    "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1"
)
OVERPASS = "https://overpass-api.de/api/interpreter"
NOVA_BBOX = (38.60, -77.80, 39.35, -77.00)  # south, west, north, east
HF_MODELS = {"allenai/satlas-pretrain": "apache-2.0", "allenai/OlmoEarth-v1-Base": "OlmoEarth Artifact License"}
PERMITS_DB = Path.home() / "permit-pipeline" / "data" / "permits.db"

# County FIPS for the study area. Independent cities are separate FIPS in Virginia.
TRAIN_FIPS = {"51107": "Loudoun"}
TEST_FIPS = {
    "51153": "Prince William", "51059": "Fairfax", "51683": "Manassas city",
    "51685": "Manassas Park city", "51600": "Fairfax city",
}


def normalize_built_status(s: str | None) -> str:
    """Fold the parcel layer's spelling variants ('BULT/UNDER CONSTRUCTION')."""
    s = (s or "").strip().upper().replace("BULT/", "BUILT/")
    return s or "UNKNOWN"


def _arcgis_count(layer: str, where: str = "1=1") -> int:
    d = http.fetch_json(f"{layer}/query", {"where": where, "returnCountOnly": "true", "f": "json"},
                        cache=False)
    if "count" not in d:
        raise RuntimeError(f"no count from {layer}: {d}")
    return d["count"]


def check_planetary_computer() -> dict:
    import planetary_computer

    out: dict = {"collections": {}, "probe": {}}
    for c in PC_COLLECTIONS:
        d = http.fetch_json(f"{PC_STAC}/collections/{c}", cache=False)
        out["collections"][c] = d.get("id") == c
    search = http.fetch_json(
        f"{PC_STAC}/search", method="POST", cache=False,
        json_body={"collections": ["naip"], "limit": 50,
                   "intersects": {"type": "Point", "coordinates": list(ASHBURN)}},
    )
    out["naip_ashburn"] = sorted(
        (f["properties"]["datetime"][:10], f["properties"].get("gsd"))
        for f in search["features"]
    )
    for c, asset in PC_PROBE_ASSETS.items():
        s = http.fetch_json(
            f"{PC_STAC}/search", method="POST", cache=False,
            json_body={"collections": [c], "limit": 1,
                       "intersects": {"type": "Point", "coordinates": list(ASHBURN)}},
        )
        href = s["features"][0]["assets"][asset]["href"]
        out["probe"][c] = http.probe(planetary_computer.sign(href))
    return out


def check_loudoun() -> dict:
    stats = http.fetch_json(
        f"{LOUDOUN_DC_PARCELS}/query", cache=False,
        params={"where": "1=1", "groupByFieldsForStatistics": "Built_Status", "f": "json",
                "outStatistics": json.dumps([{"statisticType": "count",
                                              "onStatisticField": "OBJECTID_1",
                                              "outStatisticFieldName": "n"}])},
    )
    by_status: Counter = Counter()
    for f in stats["features"]:
        by_status[normalize_built_status(f["attributes"]["Built_Status"])] += f["attributes"]["n"]
    return {
        "dc_parcels": _arcgis_count(LOUDOUN_DC_PARCELS),
        "dc_parcels_by_status": dict(by_status),
        "structures_total": _arcgis_count(LOUDOUN_STRUCTURES),
        "structures_by_use": {
            u: _arcgis_count(LOUDOUN_STRUCTURES, f"LU_USE='{u}'")
            for u in ("COM_DATA_CENTER", "COM_LIGHT_IND_FLEX", "COM_HEAVY_IND")
        },
        "building_permits_unverified": _arcgis_count(LOUDOUN_PERMITS),
        "dashboard_page_ok": len(http.fetch(LOUDOUN_DASHBOARD, cache=False)) > 1000,
    }


def check_census() -> dict:
    d = http.fetch_json(CENSUS_GEOCODER, cache=False, params={
        "address": "1 Harrison St SE, Leesburg, VA 20175",  # Loudoun County government center
        "benchmark": "Public_AR_Current", "format": "json"})
    counties = http.fetch_json(f"{TIGER_COUNTIES}/query", cache=False, params={
        "where": "STATE='51' AND COUNTY IN ('107','153','059','683','685','600')",
        "outFields": "GEOID,NAME", "returnGeometry": "false", "f": "json"})
    return {
        "geocoder_matches": len(d["result"]["addressMatches"]),
        "tiger_study_counties": sorted(f["attributes"]["GEOID"] for f in counties["features"]),
    }


def overpass_count(selector: str, bbox=NOVA_BBOX) -> int:
    s, w, n, e = bbox
    q = f"[out:json][timeout:100];{selector}({s},{w},{n},{e});out count;"
    # Overpass answers 429/502/504 when it is busy (not a block): wait once, then give up.
    for attempt in (1, 2):
        try:
            d = json.loads(http.fetch(OVERPASS, method="POST", form={"data": q}, cache=False,
                                      interval=5.0 if attempt == 1 else 60.0))
            break
        except requests.HTTPError as e:
            if attempt == 2 or e.response.status_code not in (429, 502, 504):
                raise
    return int(d["elements"][0]["tags"]["total"])


def check_osm() -> dict:
    return {
        "building=warehouse": overpass_count('way["building"="warehouse"]'),
        "building=industrial": overpass_count('way["building"="industrial"]'),
        "landuse=industrial": overpass_count('way["landuse"="industrial"]'),
        "building=data_center": overpass_count('way["building"="data_center"]'),
    }


def check_models() -> dict:
    out = {}
    for repo in HF_MODELS:
        d = http.fetch_json(f"https://huggingface.co/api/models/{repo}", cache=False)
        files = [s["rfilename"] for s in d.get("siblings", [])]
        out[repo] = {"files": len(files), "license_file": any("LICENSE" in f for f in files),
                     "card_license": (d.get("cardData") or {}).get("license")}
    return out


def generator_sites_by_locality(db: Path = PERMITS_DB) -> dict:
    """Locality of each permit-pipeline generator site (site_id 'VA-<reg>' -> listing '<reg>-n')."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        """
        WITH s AS (SELECT DISTINCT site_id FROM unit_versions)
        SELECT s.site_id,
               (SELECT l.locality FROM listings l
                 WHERE l.source LIKE 'va%'
                   AND l.listing_key LIKE replace(s.site_id, 'VA-', '') || '-%'
                 LIMIT 1)
        FROM s
        """
    ).fetchall()
    con.close()
    return dict(Counter(loc or "unmatched" for _, loc in rows).most_common())


def check_local() -> dict:
    con = sqlite3.connect(f"file:{PERMITS_DB}?mode=ro", uri=True)
    n_sites = con.execute("SELECT count(DISTINCT site_id) FROM unit_versions").fetchone()[0]
    listings = dict(con.execute(
        "SELECT locality, count(*) FROM listings WHERE source LIKE 'va%' "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 6").fetchall())
    con.close()
    return {"generator_sites": n_sites, "sites_by_locality": generator_sites_by_locality(),
            "listings_by_locality_top6": listings}


CHECKS = {
    "planetary_computer": check_planetary_computer,
    "loudoun": check_loudoun,
    "census": check_census,
    "osm": check_osm,
    "models": check_models,
    "permit_pipeline": check_local,
}
