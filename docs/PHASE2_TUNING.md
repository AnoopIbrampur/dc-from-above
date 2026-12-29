# Phase 2: rule baseline, tuned on Loudoun only

Written 2026-12-14. The thresholds below were frozen and committed (commit `d611cb4`) before
the baseline touched any site in Prince William or Fairfax. **Nothing has been run on the test
area.** The test run also waits on the audit of the test labels (`data/labels/audit_v1.csv`).

## Frozen thresholds

| | value |
|---|---|
| t1, NDVI below | **0.40** |
| t2, BSI above (clearing) / below (roof) | **0.10** |
| t3, visible brightness above | **0.10** |

- Source: `data/baseline/thresholds.json`, SHA-256
  `2d24da1a23413127a1d7e416fb6ed7c6d206b13bb85f2402f23092af3408d161`.
- That file holds the SHA-256 of the full grid (`cv_grid.csv`), the per-fold picks
  (`folds.csv`) and the per-site training predictions (`train_predictions.csv`).
- Code: `src/dcfa/baseline.py`. It was committed with its unit tests (`3dcfd0b`) before any
  score was computed. Rerun with `python -m dcfa.baseline`.

## Scores (Loudoun training sites only)

There are 168 sites: 79 DC (42 built, 37 under construction) and 89 not DC (65 other,
24 warehouse).

| | F1 | precision | recall | TP | FP | FN |
|---|---|---|---|---|---|---|
| **Out-of-fold** (tune on 4 folds, score the 5th, pooled) | **0.684** | 0.593 | 0.810 | 64 | 44 | 15 |
| In-sample (all sites, the selection objective) | 0.731 | 0.610 | 0.911 | 72 | 46 | 7 |
| *Context: call every site DC* | 0.640 | 0.470 | 1.000 | 79 | 89 | 0 |

- **Read the out-of-fold row.**
  - The in-sample F1 is the number the thresholds were chosen to maximize, so it is
    optimistic.
  - For a rule with no fitted parameters, "F1 pooled over the folds" (Amendment 2) at a fixed
    threshold set is the same as F1 on all sites. So the folds do not change which
    thresholds are frozen.
  - The out-of-fold estimate is reported separately, as the honest number.
- **Per-fold picks** (`folds.csv`):
  - three of five folds picked the frozen set;
  - one picked t1 0.25 and t3 0.14;
  - one picked t3 0.08.
  - Held-out F1 by fold: 0.75, 0.73, 0.67, 0.50, 0.67. The folds are small (20–52 sites).
- **Ties:** three grid points tie at the best score: t1 0.40, 0.45 and 0.50, with the same t2
  and t3. The preregistered tie-break (smaller t1 first) picked 0.40.
- **The baseline barely beats calling everything DC** on these sites. Half of the training
  sites are DC, far more than in the test frame (23 of 436), so the comparison only sets
  scale.
- **Non-DC sites flagged as DC: 46 of 89 (52%).** The test frame is about 95% non-DC.
  If that rate carries over, test precision will be low. This is a caution, not a test
  result.

## Known weakness, found after freezing and not patched

- **What happened:**
  - 46 of the 118 sites the rule calls DC have their "clearing" in **2017-01**, the first
    month of the series.
  - They split evenly: 23 false positives (half of all 46) and 23 true positives (a third of
    all 72).
  - Counting any clearing month in 2017, the figures are 32 false positives and 30 true
    positives.
- **The likely cause:**
  - Winter vegetation loss: NDVI below 0.40 and bare-looking soil in January.
  - The two empty months right after it (below) make it worse. They are filled from January
    and April, so January's winter values satisfy the 2-month hold.
  - The rule as preregistered has no seasonal adjustment and no burn-in.
- **What is done about it:** under §9, the rule is **not
  changed** after seeing per-site results.
  - It is reported as a weakness of the preregistered baseline.
  - The Phase 3 model may handle seasonality. Whether it does is a test question, not a
    tuning one.
- **What it means for the true positives:** many training DC sites are probably "found" for
  the wrong reason, because the January artifact fires on sites built before 2017 as well.

## Choices the preregistration left open, fixed in code before scoring

1. **Missing months:** a month is missing only when the site has no row or `n_clear == 0`.
   No minimum clear fraction was added.
2. **Fill order:** bands are filled first, then indices are computed (§5.1 before §5.2).
   - Interior gaps are filled linearly in time.
   - Leading and trailing gaps take the nearest observed month, because they cannot be
     filled linearly.
3. **Months with no scene:** **2017-02** and **2017-03** have no Sentinel-2 L2A scene under
   the scene-cloud cap for this area. They are treated as months with no clear pixel and
   filled.
4. **Index formulas:**
   - BSI = ((B11 + B04) − (B08 + B02)) / ((B11 + B04) + (B08 + B02));
   - NDVI = (B08 − B04) / (B08 + B04);
   - brightness = mean(B02, B03, B04) in surface reflectance.
   - NDBI is computed but, as in §5, not used by the rule.
5. **Holding:** "holding for 2 months" is checked on the filled series. A clearing that
   starts in 2017-01 counts.
6. **Roof:** the roof run must start strictly after the clearing month.
7. **Expected false negatives (by design):**
   - a DC built before 2017 shows no clearing, so it is a false negative;
   - a cleared site with no roof yet is also a false negative.
8. **Site-area condition:** as Amendment 2 states, the "≥ 10,000 m²" condition is taken as met
   by the frame's construction. The rule runs on site medians. This is a simplification.
9. **Folds:** a block is the cell of a site's representative point on a 5 km UTM 18N grid.
   Blocks are shuffled with seed 20261214 and dealt to folds in turn.

## Fixes made during this phase (all before scoring)

- **Training-area guard.** The baseline refuses any site whose ID is not a training ID, or
  that lies outside the train role.
  - On first run it caught **RN95436**, an older hand-labeled negative (other).
  - Its fallback footprint lay 60% inside the 2 km buffer, which is used nowhere.
  - `train_sites` now drops every site outside the train role. Training sites went from
    169 to 168. No other site changed.
- **ID pattern.** The guard's ID pattern was widened to allow RN IDs of any length.

## Not done here

- No baseline output exists for any test-area site.
- The test run happens once, after:
  - the audited labels are committed with new hashes;
  - the Phase 3 model is frozen.

**Correction, 2026-12-29:** the out-of-fold F1 is 128 / 187 = 0.6845. This page and `PHASE3.md` first printed 0.685,
which was rounded twice. No score or threshold changed. Amendment 3 still shows 0.685, as adopted.
