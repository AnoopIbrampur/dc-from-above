# dc-from-above

Watching Virginia's data-center boom from above, using only free imagery (NAIP, Sentinel-2,
Sentinel-1, Landsat via Microsoft Planetary Computer) and public records.

**Status: the model is built and frozen, and the test labels have been audited. The one final test, on Prince
William and Fairfax, has not been run.** It will rest on 23 data centers; the plan asked for at least 30.

On the 168 Loudoun training sites, scored on held-out folds:

| | Data center F1 | Precision | Recall |
|---|---|---|---|
| Model (aerial photo embedding plus Sentinel-2 history) | 0.864 | 0.843 | 0.886 |
| Baseline | 0.684 | 0.593 | 0.810 |

These are training-county scores, not the final result. About half of the Loudoun sites are data centers, against
about 5% of the test sites, so precision will be lower there.

- [docs/PREREGISTRATION.md](docs/PREREGISTRATION.md): the test rules, fixed before any test data was looked at
- [docs/PHASE3.md](docs/PHASE3.md): the frozen model
- [docs/TEST_LABELS.md](docs/TEST_LABELS.md): how the test area was labeled and audited, and how far the audit goes
- [docs/AMENDMENT_5_DRAFT.md](docs/AMENDMENT_5_DRAFT.md): the last choices, fixed before the test
- [docs/PHASE1.md](docs/PHASE1.md): finding the ground truth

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
