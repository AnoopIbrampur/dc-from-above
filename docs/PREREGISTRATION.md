# Preregistration

Written 2026-12-14, in Phase 0, **before any imagery, label, baseline output or model output
for the test area has been downloaded or looked at.** The git commit that adds this file is the
timestamp. Later changes go only in [Amendments](#amendments), dated, with a reason, and must be
committed before the scoring they affect. The numbers below are also frozen in
`src/dcfa/prereg.py`; a test fails if the two disagree.

## 1. Questions

1. Can free imagery tell a **data center** from a **warehouse** from **anything else**, at the
   site level, in counties the method never saw?
2. Can it find the **month construction started** (ground cleared) from Sentinel-2 change over
   time, with Sentinel-1 radar for cloudy months?
3. Does a model using aerial photos plus the Sentinel-2 time series beat a simple rule baseline
   on both?

## 2. Spatial split (never random by pixel or chip)

| Role | Area (Virginia county FIPS) |
|---|---|
| Train and tune | Loudoun (51107), minus the buffer below |
| Buffer, used nowhere | Loudoun land within **2.0 km** of the Fairfax or Prince William boundary |
| Test, scored once | Prince William (51153), Fairfax (51059), Manassas city (51683), Manassas Park city (51685), Fairfax city (51600) |

- Boundaries come from Census TIGER county polygons.
- Any validation inside Loudoun uses spatial blocks (2 km grid cells kept whole), never random
  chips.
- Before scoring, no baseline or model output is computed anywhere in the test area. Test-area
  imagery may be downloaded only for hand labeling.

## 3. The test set

### 3.1 Candidate frame, fixed before labeling

1. **Buildings:** every Microsoft building footprint (`ms-buildings`) of at least
   **10,000 m²** in the test area.
2. **DEQ sites:** every footprint of at least **2,500 m²** within **150 m** of a geocoded DEQ
   generator site in the test area (Phase 1 locates these). A located DEQ site with no
   footprint nearby joins as a point site and is still labeled.
3. **Sites:** buildings closer than **100 m** to each other are merged into one site
   (single linkage).

The frame is written to `data/test_frame/` and committed, with its hash, before any site in it
is labeled.

**Known limit:** a data center still under construction in 2025 may have no footprint yet, so
this frame can miss it. Phase 1 measures that risk on Loudoun only (§3.4); Phase 4's discovery
run looks for such sites separately.

### 3.2 Which sites get labeled

- **Every site in the frame is labeled.**
- **Fallback, decided by the frame's size alone:** if the frame holds more than **1,500**
  sites, label instead:
  - all of stratum 1 (sites containing a DEQ point, or touching an OSM feature tagged
    `building`/`landuse` = `data_center`, `warehouse` or `industrial`);
  - a simple random sample of **300** of the rest (stratum 2), drawn with seed
    **20261214**.
  Metrics are then reported both **weighted** (inverse inclusion probability per stratum) and
  unweighted.
- **Minimum size:** the test needs at least **30** labeled data-center sites. If it has fewer,
  draw **100** more stratum-2 sites at random, and repeat until there are 30 or the frame is
  used up. This decision uses the hand labels only, never a model or baseline output. If the
  frame runs out first, the shortfall is reported and the intervals will be wide.

### 3.3 Hand-labeling rules

The labeler works on **NAIP 2025 (0.3 m)**, with NAIP 2023 for context, and sees no baseline or
model output. All test labels are committed before either is run on the test area.

Each site gets one class, a status and a confidence:

- **Data center (DC):** at least **two** of the following:
  - (a) rows of identical rooftop or ground-level cooling units;
  - (b) a generator yard: a row of 4 or more identical rectangular enclosures beside the
    building;
  - (c) an on-site fenced substation with transformers;
  - (d) few or no loading docks and no truck court, relative to the building's length.
- **Warehouse:** a long wall of loading dock doors, or a truck or trailer court, or trailers
  parked at the docks. Few roof units and no generator yard.
- **Other:** everything else (office, retail, school, factory, utility, etc.).
- **Status:** built, or under construction (no finished roof, exposed frame, or a pad with
  foundations).
- **Can't tell:** used when the evidence fits none of the classes. These sites are left out of
  scoring, and their count is reported.
- **Confidence:** high or low. Results are reported for all labels and for high-confidence
  labels only.
- **Public records are kept apart from the label.** A DEQ match is recorded in its own column.
  Disagreements between photo and record are reported, not resolved toward the record.
- **Consistency check:** a random **10%** of sites are labeled again at least **7 days** later,
  without looking at the first label. Cohen's kappa is reported. There is one labeler, so this
  is self-consistency, not agreement between people.

### 3.4 Frame coverage check (Phase 1, Loudoun only, before any test labeling)

Apply the §3.1 rule in Loudoun and report the share of (a) the 29 under-construction data-center
parcels and (b) `COM_DATA_CENTER` structures with a permit date in 2021 or later that contain a
frame building. If the share is low, any change to the frame goes in as a dated amendment
before test labeling starts.

## 4. Training labels (Loudoun, outside the buffer)

- **Data centers:** the county's 139 "Existing Data Center Parcels" and the
  `COM_DATA_CENTER` structures (223 on 2026-12-14). Under-construction parcels keep that
  status.
- **Warehouses and other:** a random sample of `COM_LIGHT_IND_FLEX` and `COM_HEAVY_IND`
  structures, plus OSM `building=warehouse` and `landuse=industrial`, each labeled by hand on
  the photos under §3.3. The structures layer has no warehouse code, so its classes are not
  trusted as labels.
- **Dates in Loudoun's permit and structures layers are unverified.** A sampled permit-number
  join failed, and the year-built field has values such as `1000`. These dates may be used
  for tuning, and are reported only as an "unverified" secondary check.

## 5. Baseline (fixed form; thresholds tuned on Loudoun only)

1. **Composites:** monthly Sentinel-2 L2A composites from **2017-01** to the last full month.
   Each is the median of pixels the SCL band marks clear, over the site polygon. Months with no
   clear pixel are filled linearly. The baseline uses Sentinel-2 only.
2. **Indices:** NDVI, BSI (bare-soil index), NDBI, and visible brightness (mean of B2, B3,
   B4).
3. **Clearing month:** the first month where NDVI falls below threshold *t1* and BSI rises
   above *t2*, holding for at least 2 consecutive months.
4. **Roof month:** the first month after clearing where brightness rises above *t3* and BSI
   falls below *t2*, holding for at least 2 months.
5. **Class rule:** the baseline predicts **DC** if it finds a clearing followed by a roof since
   2017 over at least 10,000 m² of the site. Otherwise it predicts **other**. It never predicts
   warehouse, because it cannot tell one from a data center. That is the point of the
   baseline.
6. **Tuning:** *t1*, *t2* and *t3* are grid-searched on Loudoun (spatial-block CV), then frozen
   and committed before the test run.

## 6. Model (Phase 3)

- **Inputs:** NAIP 0.6–0.3 m chips (2018, 2021, 2023, 2025) plus the Sentinel-2 monthly
  series. Sentinel-1 RTC (VV, VH) may fill cloudy months.
- **Explicit features, scored on their own as well:**
  - cooling-unit rows;
  - generator-yard enclosures;
  - substation presence;
  - loading-dock and truck-court evidence.
- **Backbone:** pretrained (SatlasPretrain, Apache-2.0, is the default), fine-tuned on Apple
  MPS.
- **Freezing:** weights, preprocessing and the decision threshold are frozen and their hash
  committed before the single test run.

## 7. Metrics, fixed now

**Classification (test set, site level):**
- **Primary:** precision and recall for **DC**, with 95% bootstrap intervals (**2,000**
  resamples over sites, seed 20261214).
- **Secondary:** the 3×3 confusion matrix (DC / warehouse / other), per-class precision and
  recall, and macro-F1.
- **"Model beats baseline"** means the model's DC F1 is higher **and** the 95% paired-bootstrap
  interval of (model F1 − baseline F1) excludes 0. Anything else is reported as "did not beat
  the baseline".

- **Bootstrap:** stratified (sites resampled within each stratum, with the stratum weights)
  and paired (model and baseline scored on the same resamples).

**Construction start:**
- **Sites scored:** test sites labeled DC whose bracket ends after 2017-01. High- and
  low-confidence labels are reported separately.
- **Bracket labeling rule (hand check, same labeler rules as §3.3):** for each NAIP year,
  the site is *cleared* if graded or bare soil, or a building pad, covers at least half of
  the site's 2025 footprint; otherwise it is *undisturbed*. The bracket runs from the
  acquisition date of the last undisturbed image (exclusive) to that of the first cleared
  image (inclusive). The 1.0 m years (2016 and earlier) count the same way; if one is too
  coarse to decide, that year is skipped and the bracket widens.
- **Scores:**
  - (a) hit rate: the share of scored sites whose predicted month falls inside the bracket;
  - (b) the miss in months outside the bracket (0 inside), reported as median and 90th
    percentile.
- **No prediction counts as a miss.** Coverage (the share of scored sites with any predicted
  month) is reported on its own line.
- **Null reference, reported next to every hit rate:** the expected hit rate of a month drawn
  uniformly from 2017-01 to the last full month, and the median bracket width in months.
  NAIP brackets are 2–3 years wide, so a hit rate means little without these.
- **Secondary, labeled "unverified":** absolute error in months against Loudoun's structure
  permit dates (training side only).
- **Not a reference here:** DEQ `issued_on`. It is the comparison in Phase 4, and using it
  here would make that analysis circular.

## 8. Phase 4 and 5 rules

- **Timing against permits:** for every located DEQ site, the number of months from the
  construction start seen from orbit to the air permit's `issued_on`. This is descriptive only
  (distribution, median, IQR), with no pass/fail claim.
- **Discoveries:**
  - Rank Northern Virginia sites by model score. Drop any site in a known list: Loudoun
    parcels and structures, DEQ sites, and test labels.
  - The top **20** are checked by hand under §3.3. "Real" means a high-confidence DC, built or
    under construction.
  - Report k / 20.
- **Generators from the air:** a feasibility count on the first 5 located DEQ sites (by
  `site_id` order) that have 2025 0.3 m coverage. This set is chosen before looking at the
  images.
- **Landsat surface temperature:** an exploratory note only, with no claimed result.

## 9. Reporting

- Every number above is reported, including results that lose to the baseline and results the
  author dislikes.
- A test-set number that is re-run after a bug fix is reported with both values and the fix.

## 10. Sources excluded on purpose

- **ArcGIS Online data-center layers of unknown origin** (`Data_Centers`,
  `data_centers_nova_snapshot_apr2026`): their provenance can't be checked.
- **`site_entities.address` in permit-pipeline:** it is the company's mailing address, not the
  facility.
- **Individuals' names:** none is published. Owner and entity strings go through
  `dcfa.names.safe_owner`.

## Amendments

### Amendment 1 (adopted 2026-12-14, before any test-area site was labeled)

**Reason:** the §3.4 check on Loudoun showed that the Microsoft footprints catch 1 of 84 data
centers permitted since 2021, because their imagery ends in 2021. The evidence is in
`data/derived/frame_coverage_loudoun.json`, and the draft with the full numbers is in
`docs/AMENDMENT_1_EVIDENCE.md`. Only Loudoun numbers and layer metadata were used.

**§3.1 is replaced.** The frame is the union of:

1. county footprints of at least **10,000 m²** from Fairfax County (`Buildings`) and Prince
   William County (`Built_Environment` layer 3);
2. Microsoft footprints of at least 10,000 m², as before. These are the only source for
   Manassas city, Manassas Park city and Fairfax city;
3. planned buildings of at least 10,000 m² from Fairfax's `Buildings Planned and Buildings
   Use GFA` layer with STATUS in Plan Approved, Start Construction, Framing Complete, Final
   Inspection or Ready for Occupancy, plus Prince William footprints with StructureStatus =
   Pending. This part cannot be validated on Loudoun, which has no equivalent layer;
4. DEQ sites, unchanged (footprints of at least 2,500 m² within 150 m of a geocoded point).

Footprints closer than 100 m are merged into sites, unchanged. Areas are computed in UTM 18N.

**New §3.2a, the sweep:**
- **Cells:** **40** cells of **1,000 m** are drawn at random (seed 20261214) from the
  UTM-aligned 1 km grid. Only cells whose centre lies in the test area are eligible.
- **Labeling:** every building and every graded or construction area that is at least about
  100 m × 100 m and touches a cell is labeled on NAIP 2025 under §3.3, whether or not it is
  in the frame.
- **What it reports:** the frame's miss rate in the test area (the share of swept DC sites
  not in the frame, with a 95% interval).
- **Weighting:** swept DC sites that the frame missed join the test set as a separate stratum,
  weighted by (eligible cells / 40).
- **Constraint:** no model, baseline or satellite-index output is used to choose cells.

**Known limit, reported with every timing result:** in Loudoun, no frame source catches data
centers permitted in 2024–2025, so the newest sites are under-represented.

### Amendment 2 (adopted 2026-12-14, training side only, before any threshold was tuned)

**Reason:**
- Loudoun had 30 hand-labeled negatives, and only 1 of them was a site of the kind the test
  frame holds: a cluster of footprints of at least 10,000 m².
- Thresholds tuned on DC footprint clusters against small negative buildings would partly
  learn building size, not the change from clearing to roof.

**State when adopted:**
- The test labels (v1) are committed. Nothing has been run on the test area.
- Loudoun training sites had been rebuilt as footprint clusters (below). Their monthly
  Sentinel-2 download had started.
- One month of that download (2019-06) was looked at, only to check band values after a
  SWIR-reading bug was fixed. No threshold, rule or score had been computed.

**§4 is amended as follows:**

1. **Training site geometry follows §3.1.**
   - Sites are Loudoun county and Microsoft footprints of at least 10,000 m² in the train
     area, merged at 100 m (`dcfa.train_sites`).
   - A site is DC if it touches a train "Existing Data Center Parcel" or contains a
     `COM_DATA_CENTER` structure point.
   - Under-construction DC parcels that touch no footprint are kept as parcel-polygon sites,
     flagged `geom=parcel`.
   - The earlier hand-labeled negatives are kept. Those with no ≥10,000 m² site within 50 m
     use their own ≥2,500 m² footprint, flagged `geom=small_footprint`.
2. **New negatives.**
   - **60** sites are drawn at random (seed 20261214) from the Loudoun candidate sites that
     are not DC under item 1 and hold no earlier negative.
   - Each is hand-labeled on NAIP 2025 under §3.3, with no Sentinel-2 output shown.
   - A site the labeler calls `dc` stays in the set with that label. It is reported as a gap
     in the county's DC layers.
   - `cant_tell` sites are dropped and counted.

**§5.6 is made concrete:**

- **Objective:** site-level F1 for DC against everything else, pooled over the folds.
  - Ties are broken by the smaller t1 grid index, then t2, then t3.
  - Under-construction DC sites count as DC.
- **Folds:** 5 km UTM blocks, assigned to 5 folds at random (seed 20261214).
- **Grid:**
  - t1 (NDVI) from 0.20 to 0.50 in steps of 0.05;
  - t2 (BSI) from −0.10 to 0.20 in steps of 0.05;
  - t3 (brightness) from 0.08 to 0.20 in steps of 0.02.
- **The "≥ 10,000 m² of the site" condition in §5.5** cannot be measured from per-site
  median series. Instead:
  - it is taken as met by the frame's construction (every frame building is at least
    10,000 m²), and the rule runs on the site median series;
  - point-only sites are extracted over a 60 m-radius disc.
  - This is a simplification and is reported as one.
- After the search, the chosen thresholds, the grid of CV scores and their hash are
  committed before the baseline sees the test area.
