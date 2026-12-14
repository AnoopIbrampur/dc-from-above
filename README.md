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
