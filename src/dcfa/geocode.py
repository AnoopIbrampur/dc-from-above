"""Geocode DEQ facility addresses with the US Census batch geocoder.

A point is **confident** only if all hold:
  1. Census says Match (Exact or Non_Exact; the flag is kept and reported);
  2. the matched house number equals the permit's house number;
  3. the matched county equals the county (or independent city) on the DEQ listing;
  4. when the permit gives a ZIP, the matched ZIP equals it.
Coordinates printed in the permit itself are kept as confident (method "coordinates").
Everything else is dropped from the located set and listed with its reason.
"""

from __future__ import annotations

import csv
import io
import re

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from dcfa import geo, http

BATCH_URL = "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
OUT_DIR = geo.ROOT / "data" / "ground_truth"

# DEQ locality name -> 5-digit county FIPS (only the ones that occur in the permits)
LOCALITY_FIPS = {
    "Loudoun Co.": "51107", "Prince William Co.": "51153", "Fairfax Co.": "51059",
    "Manassas City": "51683", "Mecklenburg Co.": "51117", "Henrico Co.": "51087",
    "Chesterfield Co.": "51041", "Culpeper Co.": "51047", "Wise Co.": "51195",
    "Russell Co.": "51167", "Hanover Co.": "51085", "Stafford Co.": "51179",
    "Spotsylvania Co.": "51177", "Caroline Co.": "51033", "Virginia Beach City": "51810",
}
BATCH_COLS = ["id", "input", "match", "exactness", "matched", "lonlat", "tiger_id", "side",
              "state", "county", "tract", "block"]


def address_rows(addresses: pd.DataFrame) -> list[dict]:
    """One row per street of each site, with a stable id '<site_id>#<n>'."""
    rows = []
    for _, r in addresses[addresses.method == "street"].iterrows():
        for i, street in enumerate(str(r.streets).split(" | ")):
            rows.append({"id": f"{r.site_id}#{i}", "site_id": r.site_id, "street": street,
                         "city": r.city, "zip": None if pd.isna(r.zip) else str(int(r.zip)),
                         "locality": r.locality})
    return rows


def batch_geocode(rows: list[dict]) -> pd.DataFrame:
    buf = io.StringIO()
    w = csv.writer(buf)
    for r in rows:
        w.writerow([r["id"], r["street"], r["city"], "VA", r["zip"] or ""])
    raw = http.fetch(BATCH_URL, method="POST", timeout=300,
                     form={"benchmark": "Public_AR_Current", "vintage": "Current_Current"},
                     files={"addressFile": ("addresses.csv", buf.getvalue().encode())})
    parsed = list(csv.reader(io.StringIO(raw.decode())))
    return pd.DataFrame([p + [""] * (len(BATCH_COLS) - len(p)) for p in parsed],
                        columns=BATCH_COLS)


def _house_number(s: str) -> str | None:
    m = re.match(r"\s*(\d+)", s or "")
    return m.group(1) if m else None


def judge(row: dict, res: dict) -> tuple[bool, str]:
    """(confident, reason) for one geocoder result, following the module rules."""
    if res.get("match") != "Match":
        return False, f"census: {res.get('match') or 'no result'}"
    if _house_number(res["matched"]) != _house_number(row["street"]):
        return False, "house number differs"
    want = LOCALITY_FIPS.get(row["locality"])
    got = f"{res['state']}{res['county']}"
    if want and got != want:
        return False, f"county {got} != listing {want}"
    zip_got = re.search(r"(\d{5})\s*$", res["matched"])
    if row["zip"] and zip_got and zip_got.group(1) != row["zip"]:
        return False, "zip differs"
    return True, f"ok ({res['exactness']})"


def main() -> None:
    addresses = pd.read_csv(OUT_DIR / "deq_site_addresses.csv", dtype={"zip": "Int64"})
    rows = address_rows(addresses)
    res = batch_geocode(rows).set_index("id")
    points = []
    for r in rows:
        g = res.loc[r["id"]].to_dict() if r["id"] in res.index else {}
        ok, why = judge(r, g)
        lon = lat = None
        if g.get("lonlat"):
            lon, lat = (float(v) for v in g["lonlat"].split(","))
        points.append({**r, "census_match": g.get("match"), "exactness": g.get("exactness"),
                       "matched": g.get("matched"), "confident": ok, "reason": why,
                       "lon": lon, "lat": lat, "method": "census"})
    for _, r in addresses[addresses.method == "coordinates"].iterrows():
        points.append({"id": f"{r.site_id}#0", "site_id": r.site_id, "street": None,
                       "city": None, "zip": None, "locality": r.locality, "census_match": None,
                       "exactness": None, "matched": None, "confident": True,
                       "reason": "coordinates printed in permit", "lon": r.lon, "lat": r.lat,
                       "method": "coordinates"})
    df = pd.DataFrame(points)
    geom = [Point(x, y) if pd.notna(x) else None for x, y in zip(df.lon, df.lat, strict=True)]
    gdf = gpd.GeoDataFrame(df, geometry=geom, crs=geo.WGS84)
    gdf.to_file(OUT_DIR / "deq_geocoded.geojson", driver="GeoJSON")
    print(df[["id", "locality", "street", "census_match", "exactness", "confident", "reason"]]
          .to_string(index=False))
    sites = df.groupby("site_id").confident.any()
    print(f"\naddress points: {len(df)}, confident: {df.confident.sum()}")
    print(f"sites with >=1 confident point: {sites.sum()} of {addresses.site_id.nunique()}")


if __name__ == "__main__":
    main()
