# Source check snapshot, 2026-12-14

Output of `python scripts/check_sources.py`. OSM failed because overpass-api.de answered "currently at capacity" (HTTP 502) on every try that day; a manual query earlier the same day returned 133 `building=warehouse` ways and 992 `landuse=industrial` ways in the Northern Virginia box.

```
# source check 2026-12-14 20:57 UTC

## planetary_computer
{
  "collections": {
    "naip": true,
    "sentinel-2-l2a": true,
    "sentinel-1-rtc": true,
    "landsat-c2-l2": true,
    "hls2-s30": true,
    "hls2-l30": true,
    "io-lulc-annual-v02": true,
    "ms-buildings": true
  },
  "probe": {
    "naip": 206,
    "sentinel-2-l2a": 206,
    "sentinel-1-rtc": 206,
    "landsat-c2-l2": 206
  },
  "naip_ashburn": [
    [
      "2011-05-21",
      1.0
    ],
    [
      "2012-05-20",
      1.0
    ],
    [
      "2014-08-26",
      1.0
    ],
    [
      "2016-07-11",
      1.0
    ],
    [
      "2018-11-11",
      0.6
    ],
    [
      "2021-09-03",
      0.6
    ],
    [
      "2023-10-11",
      0.6
    ],
    [
      "2025-08-10",
      0.3
    ]
  ]
}

## loudoun
{
  "dc_parcels": 139,
  "dc_parcels_by_status": {
    "BUILT": 103,
    "BUILT/UNDER CONSTRUCTION": 7,
    "UNDER CONSTRUCTION": 29
  },
  "structures_total": 138886,
  "structures_by_use": {
    "COM_DATA_CENTER": 223,
    "COM_LIGHT_IND_FLEX": 607,
    "COM_HEAVY_IND": 14
  },
  "building_permits_unverified": 3916,
  "dashboard_page_ok": true
}

## census
{
  "geocoder_matches": 1,
  "tiger_study_counties": [
    "51059",
    "51107",
    "51153",
    "51600",
    "51683",
    "51685"
  ]
}

## osm: FAILED
Traceback (most recent call last):
  File "/Users/anoopibrampur/dc-from-above/scripts/check_sources.py", line 21, in main
    result = CHECKS[name]()
             ^^^^^^^^^^^^^^
  File "/Users/anoopibrampur/dc-from-above/src/dcfa/sources.py", line 138, in check_osm
    "building=warehouse": overpass_count('way["building"="warehouse"]'),
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
requests.exceptions.HTTPError: 502 Server Error: Bad Gateway for url: https://overpass-api.de/api/interpreter


## models
{
  "allenai/satlas-pretrain": {
    "files": 722,
    "license_file": false,
    "card_license": "apache-2.0"
  },
  "allenai/OlmoEarth-v1-Base": {
    "files": 6,
    "license_file": true,
    "card_license": null
  }
}

## permit_pipeline
{
  "generator_sites": 46,
  "sites_by_locality": {
    "Mecklenburg Co.": 10,
    "Henrico Co.": 8,
    "Loudoun Co.": 7,
    "Fairfax Co.": 5,
    "Prince William Co.": 4,
    "Chesterfield Co.": 2,
    "Culpeper Co.": 2,
    "Russell Co.": 1,
    "Virginia Beach City": 1,
    "Wise Co.": 1,
    "Hanover Co.": 1,
    "Caroline Co.": 1,
    "Manassas City": 1,
    "Stafford Co.": 1,
    "Spotsylvania Co.": 1
  },
  "listings_by_locality_top6": {
    "Loudoun Co.": 91,
    "Prince William Co.": 29,
    "Fairfax Co.": 29,
    "Mecklenburg Co.": 11,
    "Henrico Co.": 8,
    "Manassas City": 4
  }
}

5/6 checks ok; failed: ['osm']
```
