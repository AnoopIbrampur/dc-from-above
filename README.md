# dc-from-above

Watching Virginia's data-center boom from above, using only free imagery (NAIP, Sentinel-2,
Sentinel-1, Landsat via Microsoft Planetary Computer) and public records.

**Status: done. The model was tested once, on Prince William and Fairfax, and beat the baseline. Most of its flags on
ordinary sites are still false alarms.**

| Test, 95% intervals in brackets | Model F1 | Baseline F1 |
|---|---|---|
| Main result, as registered (435 sites) | 0.784 (0.727 to 0.839) | 0.347 (0.312 to 0.383) |
| Without the one heavily weighted site (434 sites) | 0.479 (0.324 to 0.611) | 0.118 (0.067 to 0.169) |

One site, S0001, stands for a large sampled area and carries about 70% of the data center weight in the main result, so
the second row is the better guide to ordinary sites. On those, the model found 17 of 22 data centers with 32 false
alarms. The baseline found 17 with 248.

The main result is also optimistic. It counts no false alarms from the sampled area, and its intervals do not include
the uncertainty of scaling up that one site.

The model's construction start fell inside the photo bracket for 12 of 14 data centers, against 7 for the baseline and
about 25% by chance. If construction gravel lots are read as car parks, it is 11 against 6. The brackets are wide, with a
median of 29 months, and were labeled by Claude without an audit.

The test rests on 23 data centers, and the plan asked for at least 30. On the 168 Loudoun training sites, held-out folds
gave the model an F1 of 0.864 and the baseline 0.684.

- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md): every test number, the errors and the limits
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
