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

### Amendment 3 (adopted 2026-12-15, before any model was trained or any embedding computed)

Adopted by the user on 2026-12-15, as drafted in `docs/AMENDMENT_3_DRAFT.md`
(commits 09d9c31 and f5f62f0). Every test-area restriction in §2 still holds.

#### Reason

§6 names the inputs and a default backbone, but it leaves open how the model is fit, which
variants are tried, how the threshold is set, and how the "explicit features" are made.
Leaving those open until results are seen would let them be tuned on the test. This
amendment fixes them, using Loudoun only, before any model output exists.

#### State when adopted (drafted 2026-12-14)

- Test labels v1 are committed. The user's audit of them is pending.
- The test run is blocked until the audited labels are committed with new hashes.
- The Phase 2 baseline is frozen (`data/baseline/thresholds.json`, out-of-fold DC F1 0.685
  on 168 Loudoun sites).
- No Phase 3 code, weights or outputs exist.

#### Changes and decisions

##### 1. Backbone: frozen, not fine-tuned (a departure from §6)

- **Weights:** SatlasPretrain `Aerial_SwinB_SI` (Swin-v2-Base, single image, RGB, input /255).
- **No fine-tuning.** The backbone is used **frozen**, as a feature extractor.
  - Fine-tuning about 88 M parameters on 168 sites (79 DC) would overfit. Block-CV over a few
    folds could not detect that reliably.
  - The site-level feature is the global average of the last backbone stage.
- **Licence correction:** §6 says SatlasPretrain is Apache-2.0. That holds for the code. The
  **weights are released under ODC-BY**, which requires attribution. The README and Pages
  site will credit them.
- **Downloads (approved by the user with this amendment):**
  - PyTorch wheel, about 139 MB;
  - `satlaspretrain-models` from PyPI;
  - `aerial_swinb_si.pth`, 504 MB, from huggingface.co/allenai/satlas-pretrain.

##### 2. NAIP chips

- **Placement:** one chip per site per year, centred on the site's representative point.
- **Size:** a fixed 512 m × 512 m ground box, resampled to **1.0 m/px** (512 × 512 px). That
  is inside Satlas's 0.5–2 m range, and it is the same for every year, whatever each year's
  native resolution.
- **Years:** 2018, 2021, 2023 and 2025. A Planetary Computer STAC check (2026-12-14) found
  all four on all 168 training sites:

  | Year | Native resolution | Training sites covered |
  |---|---|---|
  | 2018 | 0.6 m | 168 / 168 |
  | 2021 | 0.6 m | 168 / 168 |
  | 2023 | 0.3 m and 0.6 m tiles | 168 / 168 |
  | 2025 | 0.3 m | 168 / 168 |
- **What the classifier uses:** only the **2025** chip.
  - Other years are rendered and kept for the record.
  - They are not classifier input, because four 1,024-d embeddings per site is far too many
    features for 168 sites.
  - This narrows §6's input list and is a departure.
- **Missing 2025 chip:** if a site has no 2025 NAIP, the most recent earlier year is used and
  flagged.
- **Parcel-only sites** (RP####, under construction, no footprint) are chipped the same way,
  at their parcel's representative point.

##### 3. Sentinel-2 input

- **Same series as the baseline:** the input reuses `baseline.band_cube` and
  `baseline.indices`, so the filling is identical to the baseline's.
- **Features:** a fixed 40-number summary: the median of NDVI, BSI, NDBI and brightness for
  each calendar year 2017–2026. They are standardized on the training folds only.
- **Not used:**
  - Sentinel-1 (§6 says "may"; it is not used);
  - the Satlas Sentinel-2 backbone.

##### 4. Classifier, variants and selection

- **Classifier:** L2 logistic regression (scikit-learn, `lbfgs`, class weights off).
- **Variants:**

  | Variant | Input |
  |---|---|
  | V1 | NAIP 2025 embedding only |
  | V2 | Sentinel-2 summary only |
  | V3 | both, concatenated |

  Each variant is tried with C ∈ {0.01, 0.1, 1.0}, so there are 9 configurations.
- **Folds:** exactly `baseline.folds`: the same 5 km blocks, the same 5 folds and seed. So each
  site's out-of-fold model prediction is paired with the baseline's.
- **Selection:**
  - the configuration with the highest out-of-fold DC F1 wins, at its own best threshold;
  - ties go to V1 before V2 before V3, then to the smaller C.
  - Choosing among 9 configurations on the same folds makes the winner's out-of-fold F1
    slightly optimistic. This is reported as such.
- **Threshold:** chosen on the pooled out-of-fold probabilities of the winning
  configuration.
  - It maximizes DC F1 over 0.05–0.95 in steps of 0.05. Ties go to the smaller threshold.
  - Loudoun training sites are about 47% DC, and the test frame is about 5% DC, so the
    model will likely over-flag on the test.
  - **No reweighting is done using the test-label count.**
- **Final model:** the winning configuration is refit on all 168 sites. The out-of-fold
  threshold is kept.

##### 5. Construction-start month (for §7)

- **Fixed rule, no tuning, applied only to sites the model calls DC:**
  - the start month is the month *m* (2018-01 to the last month minus 12) that maximizes
    mean NDVI over months m−12 to m−1, minus mean NDVI over months m to m+11;
  - year-long windows cancel the seasonal cycle.
- Every site the model calls DC gets a month, including sites built before 2017. Those are
  not scored under §7, which scores only sites whose bracket ends after 2017-01.

##### 6. Explicit features (§6), done as machine outputs

- **Why not hand counts:** the test DC label *is* "≥2 hand-counted tells", so scoring
  hand-annotated tells on the test would be circular. Instead:
  1. On the 168 Loudoun training sites, the labeler marks on NAIP 2025 which tells are
     present: cooling-unit rows, generator-yard enclosures, substation, loading docks or
     truck court. The labeler sees no model output.
  2. One logistic probe per tell (C = 0.1) is trained on the 2025 embedding.
  3. On the test set, each probe's probability alone is scored as a DC classifier. Its
     threshold is set on the Loudoun out-of-fold DC F1, by the same rule as above.
     Loading docks count as evidence *against* DC, so that probe's score is negated.
- **Small tells:** a tell with fewer than 10 positive training sites gets no probe. It is
  reported as "not built".

##### 7. Freeze bundle

The following are committed with SHA-256 hashes before the single test run:
- the head weights;
- the scaler;
- the preprocessing config (chip box, resolution, year rule, normalization);
- the threshold;
- the backbone checkpoint hash;
- package versions and seeds;
- the out-of-fold probabilities.

MPS is not bit-for-bit deterministic, so embeddings are computed once and their file is
hashed as well.

##### 8. Guards and disclosed mismatches

- **No test-area outputs:** no embedding, probability or month is computed on any T or S
  site before the freeze. The model module calls `baseline.check_train_only`.
- **Label mismatch:**
  - Training DC labels come from county layers, including 23 under-construction parcel sites
    that look like bare pads in 2025.
  - Test DC labels are hand-made counts of tells.
  - The model can learn "Loudoun construction site = DC", so out-of-fold scores are reported
    split by status and geometry.
- **Block size:**
  - §2 asks for validation on 2 km cells kept whole. Amendment 2 uses 5 km blocks, which do
    not nest exactly with 2 km cells.
  - Sites are assigned by a single point, so no site is ever split across folds, and 5 km
    blocks are the stricter choice.
  - This is disclosed here, not changed.

### Amendment 4 (adopted 2026-12-29, before any test-area output existed)

Adopted by the user by pressing "Start" on the audit page at 18:25:56 UTC, as drafted in
`docs/AMENDMENT_4_DRAFT.md` (commit af32441). The draft holds the full text. In short:

1. **The audit is blind first.** 135 sites came in a random order with no ID, label or note: the 99 of the first
   packet, 27 high-confidence sites added after the labeler's own repeat, and 9 swept objects outside the frame.
2. **A data center needs two tells**, as in §3.3. Equipment right beside the building on the same site counts.
   Bare or half-built ground is "not sure" unless two tells show.
3. **Mixed sites** are data centers if any building inside the outline is one. For point sites, that means
   buildings within 150 m.
4. **Differences got a second look** with both labels shown, and the auditor's final answer decides.
5. **Not sure keeps the first label**, with low confidence. Sites where the two answers differed also end as low
   confidence.
6. **Version 1 is never edited.** The settled labels are `data/labels/test_sites_v2.csv` and
   `data/labels/sweep_objects_v2.csv`.
7. **The 310 unaudited sites**, all high-confidence `other`, are reviewed only if one of the 26 random sites with
   that label ends as a data center. None did.
8. **The main test result uses version 2.** Version 1 is reported beside it.

**Changed the same day, after the blind round closed (18:47:05 UTC) and before any final answer (commit
648ccac):** rule 4 was cut from all 62 differences to the 23 that can change the main result, at the auditor's
request. The other 39 are warehouse against something else. They keep the first label with low confidence, and the
three-class table is given both ways. This change was made after the blind answers had been compared with the
first labels.

The outcome is in `docs/TEST_LABELS.md`.

### Amendment 5 (adopted 2026-12-29, before any test-area output existed)

Adopted when the user approved the single test run, recorded at 20:44 UTC, as drafted in
`docs/AMENDMENT_5_DRAFT.md` (commit d88e99a). The draft holds the full text. No threshold, weight, metric or win rule
changes. In short:

1. **Sites:** the 436 frame sites and S0001 are run. Sites labeled `cant_tell` are not scored, and their number is
   reported.
2. **Primary result as registered:** version 2 labels, frame sites with weight 1, S0001 with weight 50.175. S0001
   carries about 70% of the data center weight, so the frame-only result is always given right beside it.
3. **Also reported:** version 1 labels, high-confidence labels only, and a version without T0019.
4. **Construction start:** brackets from NAIP photos, labeled by Claude and not checked by the auditor. 14 of 23
   data centers are scored. Every timing score is given with a construction gravel lot read as graded ground
   (main) and as a car park.
5. **Three-class table:** neither method predicts `warehouse`, so that column is empty and its F1 of 0 counts in
   macro-F1.
6. **One run:** both methods are applied once, into one hashed file, and every score comes from that file.
