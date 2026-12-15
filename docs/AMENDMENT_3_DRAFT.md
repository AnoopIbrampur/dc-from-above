# Amendment 3 (DRAFT, not adopted): the Phase 3 model made concrete

**Status:** draft. Nothing in it has been adopted. No model has been trained, no embedding
has been computed, and torch is not installed. Once adopted, it is appended to
`docs/PREREGISTRATION.md` with its adoption date.

## Reason

§6 names the inputs and a default backbone, but it leaves open how the model is fit, which
variants are tried, how the threshold is set, and how the "explicit features" are made.
Leaving those open until results are seen would let them be tuned on the test. This
amendment fixes them, using Loudoun only, before any model output exists.

## State when drafted (2026-12-14)

- Test labels v1 are committed. The user's audit of them is pending.
- The test run is blocked until the audited labels are committed with new hashes.
- The Phase 2 baseline is frozen (`data/baseline/thresholds.json`, out-of-fold DC F1 0.685
  on 168 Loudoun sites).
- No Phase 3 code, weights or outputs exist.

## Changes and decisions

### 1. Backbone: frozen, not fine-tuned (a departure from §6)

- **Weights:** SatlasPretrain `Aerial_SwinB_SI` (Swin-v2-Base, single image, RGB, input /255).
- **No fine-tuning.** The backbone is used **frozen**, as a feature extractor.
  - Fine-tuning about 88 M parameters on 168 sites (79 DC) would overfit. Block-CV over a few
    folds could not detect that reliably.
  - The site-level feature is the global average of the last backbone stage.
- **Licence correction:** §6 says SatlasPretrain is Apache-2.0. That holds for the code. The
  **weights are released under ODC-BY**, which requires attribution. The README and Pages
  site will credit them.
- **Downloads needed (user approval asked separately):**
  - PyTorch wheel, about 139 MB;
  - `satlaspretrain-models` from PyPI;
  - `aerial_swinb_si.pth`, 504 MB, from huggingface.co/allenai/satlas-pretrain.

### 2. NAIP chips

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

### 3. Sentinel-2 input

- **Same series as the baseline:** the input reuses `baseline.band_cube` and
  `baseline.indices`, so the filling is identical to the baseline's.
- **Features:** a fixed 40-number summary: the median of NDVI, BSI, NDBI and brightness for
  each calendar year 2017–2026. They are standardized on the training folds only.
- **Not used:**
  - Sentinel-1 (§6 says "may"; it is not used);
  - the Satlas Sentinel-2 backbone.

### 4. Classifier, variants and selection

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

### 5. Construction-start month (for §7)

- **Fixed rule, no tuning, applied only to sites the model calls DC:**
  - the start month is the month *m* (2018-01 to the last month minus 12) that maximizes
    mean NDVI over months m−12 to m−1, minus mean NDVI over months m to m+11;
  - year-long windows cancel the seasonal cycle.
- Every site the model calls DC gets a month, including sites built before 2017. Those are
  not scored under §7, which scores only sites whose bracket ends after 2017-01.

### 6. Explicit features (§6), done as machine outputs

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

### 7. Freeze bundle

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

### 8. Guards and disclosed mismatches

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
