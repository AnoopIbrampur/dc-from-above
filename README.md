# dc-from-above

Watching Virginia's data-center boom from above, using only free imagery (NAIP, Sentinel-2,
Sentinel-1, Landsat via Microsoft Planetary Computer) and public records.

**Status: Phase 1 (ground truth) done; see [docs/PHASE1.md](docs/PHASE1.md).** 8 of 46 DEQ
generator sites located and photo-confirmed; the preregistered test frame misses 99% of
Loudoun data centers permitted since 2021, so it needs an amendment before labeling. No model
results yet. The test rules are fixed in advance in
[docs/PREREGISTRATION.md](docs/PREREGISTRATION.md), before any test data is looked at.

Companion to [permit-pipeline](https://github.com/AnoopIbrampur/permit-pipeline), which
extracts backup-generator records from Virginia DEQ air permits.

## Data sources and licenses

| Source | Used for | License / terms |
|---|---|---|
| USDA NAIP via Microsoft Planetary Computer | aerial photos (2011–2025) | public domain |
| Sentinel-2 L2A, Sentinel-1 RTC, Landsat C2 L2 via Planetary Computer | time series | Copernicus / USGS open data terms |
| Microsoft (Bing) ML building footprints | candidate buildings (`data/derived/`) | ODbL 1.0, © Microsoft |
| OpenStreetMap (planned; Overpass was at capacity) | look-alike negatives | ODbL 1.0, © OpenStreetMap contributors |
| Loudoun County GIS (data-center parcels, land-use structures) | ground truth | public county records |
| US Census TIGER and geocoder | boundaries, geocoding | public domain |
| Virginia DEQ air permits (via permit-pipeline) | facility addresses | public records |

Derived tables built from ODbL data are shared under the same ODbL terms.
