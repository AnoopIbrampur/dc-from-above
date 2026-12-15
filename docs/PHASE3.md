# Phase 3: the model, frozen on Loudoun only

Written 2026-12-15. The rules come from Amendment 3 in `docs/PREREGISTRATION.md`, adopted
2026-12-15 before any training. Everything here uses the 168 Loudoun training sites.

**Nothing has been computed on any test-area site:**
- no chip;
- no embedding;
- no satellite series;
- no prediction.

The single test run still waits on the audited test labels.

## Frozen model

| | |
|---|---|
| Variant | **V3**: NAIP 2025 embedding plus the Sentinel-2 yearly summary |
| Head | standardize, then L2 logistic regression, **C = 0.01** |
| Decision threshold | **0.50** |
| Backbone | SatlasPretrain `Aerial_SwinB_SI`, frozen. Weights SHA-256 `f8abf21c…db036`. Weights licence ODC-BY |
| Chips | 512 m box at the site's representative point, NAIP 2025, resampled (BOX) to 1.0 m/px, RGB / 255 |
| Sentinel-2 window | **2017-01 to 2026-11**, pinned. The baseline and the model both refuse any other window |

- **The freeze bundle** is `data/model/freeze.json`. It records the hashes of:
  - `head.pkl` (`09ee46ba…`);
  - `cv_grid.csv`;
  - `train_predictions.csv`;
  - the training embeddings.
- **Rerunning the fit** reproduces every hash.
- **The apply path** (`dcfa.model.predict`) checks the head hash and the window before it runs. To test it, I re-rendered and re-embedded all 168 training chips on MPS and ran them through it (`data/model/apply_check.json`):
  - embedding difference: **0.0**;
  - probability difference: **0.0**;
  - mismatched calls: **0**.
- **The frozen baseline** reapplied through the same window with 0 mismatches.

## Loudoun scores (168 sites: 79 DC, 89 not DC)

| | DC F1 | precision | recall | TP | FP | FN |
|---|---|---|---|---|---|---|
| **Model, nested held-out** (choice and threshold picked inside each outer fold) | **0.864** | 0.843 | 0.886 | 70 | 13 | 9 |
| Model, held-out but chosen on the same folds (optimistic) | 0.871 | 0.845 | 0.899 | 71 | 13 | 8 |
| **Baseline, held-out** (Phase 2) | **0.685** | 0.593 | 0.810 | 64 | 44 | 15 |

- **Like-for-like comparison:** the nested model row against the baseline row. Both choose their settings without seeing the fold they are scored on.
- **Paired, site by site (descriptive only):**
  - the model is right where the baseline is wrong on 47 sites;
  - the reverse holds on 10 sites.
- **Resampling the sites:** an iid site resample (2,000 draws, seed 20261214) gives a 95% interval for the F1 difference of **[0.10, 0.26]**.
- **This is not the §7 test.**
  - The §7 test is stratified, runs on Prince William and Fairfax, and happens once.
  - Loudoun is about 47% DC. The test frame is about 5% DC. Precision there will be lower.
- **Nested picks by fold:**
  - every outer fold picked V3, with C 0.01 in four folds and 0.1 in one;
  - thresholds ranged from 0.30 to 0.65;
  - held-out F1 by fold: 0.84, 1.00, 0.87, 0.71, 0.88.
- **Variant grid** (out-of-fold F1 at each configuration's best threshold, `cv_grid.csv`):
  - NAIP only (V1): 0.83, 0.86, 0.84;
  - Sentinel-2 only (V2): 0.77, 0.80, 0.81;
  - both (V3): **0.87**, 0.85, 0.83.

## Explicit features (§6, Amendment 3 §6)

**Marking:** I marked tells by hand on NAIP 2025 for all 168 training sites (`data/labels/train_tells.csv`).
- The marks were committed before I compared them with any label.
- To keep the marking blind, sites were shuffled with a fixed seed and shown with sequence numbers. Site IDs were hidden because their prefixes hint at the label source.
- I used the same rule for "touching" throughout: a substation counts only if nothing, not even a perimeter road, separates it from the site.

**Probes:** each tell gets a probe trained on the 2025 embedding. Each probe was then scored on its own as a DC detector, held out:

| Tell | Positive sites | Probe built | Held-out DC F1 alone | Precision | Recall |
|---|---|---|---|---|---|
| Cooling-unit rows | 52 | yes | 0.723 | 0.737 | 0.709 |
| Generator yards | 52 | yes | 0.771 | 0.797 | 0.747 |
| Substation | 4 | **no** (under the minimum of 10) | — | — | — |
| Docks / truck court (negated) | 33 | yes | 0.676 | 0.525 | 0.949 |

Each probe's DC threshold was chosen on the out-of-fold DC F1. The thresholds are frozen in `head.pkl`.

## Construction-start month

- **Rule:** the largest drop in year-over-year NDVI, frozen in Amendment 3 §5. It has no Loudoun reference to score against. The structure-permit dates are unverified, and that secondary check was not run.
- **Early-limit check:** of the 75 sites the frozen model calls DC in sample, 3 have a start month of 2018-01, the earliest month allowed. That is the counterpart of the baseline's January-2017 pile-up, and it is much smaller.
- **Spread:** start months for DC sites run from 2018 to 2025. 2021 is the most common year.

## Caveats, found after freezing and not acted on

1. **Construction looks like DC, and the model never had to tell them apart.**
   - Not one training negative is under construction.
   - The model calls 22 of 23 parcel-only under-construction DC sites and 14 of 14 footprint ones DC.
   - Some of that may be "Loudoun construction site = DC". How the model treats non-DC construction is untested, and the test set will show it.
2. **Possible label noise in the county layers:**
   - My tell marks flag four county-labeled built DC sites as looking like a warehouse, retail, an office or a merged warehouse cluster: R0022, R0094, R0107 and R0128.
   - Three of them are among the model's 8 false negatives.
   - **R0062**, which I labeled "warehouse" in Amendment 2, scores 0.905.
   - None was relabeled. Changing labels after seeing model output would bias the comparison.
3. **Agreement between the marks and the labels (descriptive):**
   - built DC sites with both cooling rows and a generator yard: 35 of 42;
   - non-DC sites with either tell: 1 of 89.
4. **The tell marks and the training labels are both mine**, made on the same photos the backbone sees. The probes learn my judgment of what a tell looks like. On the test set they are scored against my test labels, which are also mine and are being audited.

## Departures, all disclosed in Amendment 3

- The backbone is used **frozen**, not fine-tuned.
- Only the 2025 NAIP chip feeds the classifier.
- Sentinel-1 and the Satlas Sentinel-2 backbone are not used.

## Next

Stop for review. The single test run happens after the audited test labels are committed with new hashes. It will:
1. download the test sites' NAIP 2025 chips and Sentinel-2 series, in the pinned window;
2. apply `baseline.apply_frozen` and `model.predict(..., allow_test=True)` once;
3. score both under §7: stratified paired bootstrap, 2,000 resamples, seed 20261214.
