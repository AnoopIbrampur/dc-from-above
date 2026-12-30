# The final test: Prince William and Fairfax

Run once on 2026-12-30, under the rules in `docs/PREREGISTRATION.md` (Amendments 1 to 5). The Sentinel-2 series was
committed before the run (`data/derived/s2/test/`), and the calls were committed before they were scored
(commit 066456f). Every table below comes from `data/test_run/scores.json`, printed by `python -m dcfa.final_report`.

## In short

- **The model beats the baseline.** The registered main result is an F1 of 0.784 against 0.347, a difference of 0.437
  (95% interval 0.374 to 0.497). It wins in all 12 registered versions.
- **One site drives the size of the main result.** S0001 carries about 70% of the data center weight and both methods
  found it. On the 434 ordinary sites the model's F1 is **0.479** (0.324 to 0.611), against 0.118 for the baseline.
- **Most of the model's flags on ordinary sites are wrong.** It found 17 of 22 data centers and raised 32 false alarms,
  so about one flag in three is a data center. It is a way to shorten a list, not to confirm a site. The baseline found
  the same number, 17, with 248 false alarms.
- **Construction start:** the model's month falls inside the photo bracket for 12 of 14 sites, against 7 of 14 for the
  baseline and about 25% by chance. With gravel lots read as car parks it is 11 against 6.

## What limits these results

- **The main F1 is optimistic as an area-wide number.** S0001 adds its weight as a find, but the other swept objects
  were never run, so no false alarm from the swept area is counted. The first pass labeled 20 swept objects outside the
  frame as warehouse or other. A single false alarm among them would lower the model's main precision from 0.677 to
  about 0.45, and its F1 from 0.784 to about 0.61. The baseline would also lose from its own false alarms there. This
  gap in the design was noticed after scoring, and those objects were not run afterwards.
- **The main intervals are too narrow.** S0001 is alone in its stratum, so every resample contains it once with the same
  weight. The intervals leave out how uncertain it is to scale up one find in 40 cells.
- **Few data centers.** The test has 23, and the plan asked for at least 30. The intervals are wide.
- **Labels.** Claude labeled the photos and one person audited part of them. They agreed on data center or not for 117
  of 133 audited sites (kappa 0.59), but most of that is agreement on sites that are not data centers. Before seeing the
  first label, the auditor confirmed 15 of the 23 frame sites labeled `dc`. The labels used here still rest mostly on
  the first labeler. Claude also made the tell marks and hand labels used in training, so the model may partly share
  that labeler's judgment. See `docs/TEST_LABELS.md`.
- **Start brackets are wide and unaudited.** The median bracket is 29 months, so a hit does not mean the exact month is
  right. Nine more data centers were already cleared before the first photo and could not be scored. No test of the
  difference in hit rates was registered, and 14 sites are too few to lean on it.
- **The history is not shown to matter for finding data centers.** The cooling-row probe alone, which uses only the
  photo, scores an F1 of 0.777 against the model's 0.784. This is not a clean comparison of the two inputs, and
  cooling rows are also one of the signs used to label a site a data center.
- **It is weaker than on the training county.** The Loudoun held-out F1 was 0.864, where about half the sites were data
  centers. Here about 5% of ordinary sites are, so false alarms weigh far more.

## Which sites it got wrong

This part was looked at after scoring, and changes nothing above.

- **False alarms (32):** 10 warehouses and 22 other sites. Many of the others are malls, office towers and campuses with
  parking garages. The highest scores went to a shopping mall (T0327, 0.95), a building pair with trailers at docks
  (T0027, 0.91) and a campus of long buildings with trailers at docks (T0038, 0.86). A likely reason, not tested, is
  that the Loudoun training sites hold few large dense buildings.
- **Missed (5):** T0015, T0041, T0058, T0073 and T0190. Four are low-confidence labels. T0073 is a high-confidence one.

## How the run went

- The download was interrupted once by a computer crash, and the reader was changed partway to re-read only a block
  that was cut off. Both are recorded in `docs/AMENDMENT_5_DRAFT.md`, §4. Nothing had been computed at that point.
- Most sites had no usable image in some months. October 2021 has no image of one tile under the 60% cloud limit, so 75
  sites have no value that month. Gaps are filled as in training. Every site has at least 108 clear months of 119.
- All 437 sites had a 2025 aerial photo. Both methods were applied once, and no second run was needed.

This test area is now used up. Any changed model needs a new one.

## All registered tables

### Main result: audited labels, all sites

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.677 (0.601 to 0.755) | 0.931 (0.869 to 0.985) | 0.784 (0.727 to 0.839) | 18 | 32 | 5 |
| frame + S0001 (weight 50.175) | Baseline | 0.213 (0.188 to 0.241) | 0.931 (0.866 to 0.985) | 0.347 (0.312 to 0.383) | 18 | 248 | 5 |
| frame sites only | Model | 0.347 (0.217 to 0.478) | 0.773 (0.591 to 0.938) | 0.479 (0.324 to 0.611) | 17 | 32 | 5 |
| frame sites only | Baseline | 0.064 (0.036 to 0.094) | 0.773 (0.577 to 0.938) | 0.118 (0.067 to 0.169) | 17 | 248 | 5 |

### Model against baseline, every version

| Labels | Cut | Sites | Number | Data centers | Model F1 minus baseline F1 | Beats baseline |
| --- | --- | --- | --- | --- | --- | --- |
| Audited labels (version 2) | all sites | frame + S0001 (weight 50.175) | 435 | 23 | 0.437 (0.374 to 0.497) | yes |
| Audited labels (version 2) | all sites | frame sites only | 434 | 22 | 0.360 (0.234 to 0.471) | yes |
| Audited labels (version 2) | high-confidence labels only | frame + S0001 (weight 50.175) | 364 | 16 | 0.447 (0.389 to 0.509) | yes |
| Audited labels (version 2) | high-confidence labels only | frame sites only | 363 | 15 | 0.384 (0.247 to 0.515) | yes |
| Audited labels (version 2) | without T0019 | frame + S0001 (weight 50.175) | 434 | 23 | 0.441 (0.381 to 0.502) | yes |
| Audited labels (version 2) | without T0019 | frame sites only | 433 | 22 | 0.367 (0.238 to 0.483) | yes |
| First labels (version 1) | all sites | frame + S0001 (weight 50.175) | 434 | 24 | 0.440 (0.380 to 0.501) | yes |
| First labels (version 1) | all sites | frame sites only | 433 | 23 | 0.375 (0.252 to 0.490) | yes |
| First labels (version 1) | high-confidence labels only | frame + S0001 (weight 50.175) | 384 | 17 | 0.445 (0.384 to 0.503) | yes |
| First labels (version 1) | high-confidence labels only | frame sites only | 383 | 16 | 0.381 (0.251 to 0.501) | yes |
| First labels (version 1) | without T0019 | frame + S0001 (weight 50.175) | 433 | 23 | 0.441 (0.383 to 0.502) | yes |
| First labels (version 1) | without T0019 | frame sites only | 432 | 22 | 0.367 (0.244 to 0.485) | yes |

#### Audited labels (version 2), high-confidence labels only

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.696 (0.618 to 0.782) | 0.985 (0.953 to 1.000) | 0.816 (0.758 to 0.873) | 15 | 28 | 1 |
| frame + S0001 (weight 50.175) | Baseline | 0.228 (0.202 to 0.256) | 0.969 (0.922 to 1.000) | 0.369 (0.334 to 0.406) | 14 | 214 | 2 |
| frame sites only | Model | 0.333 (0.196 to 0.486) | 0.933 (0.778 to 1.000) | 0.491 (0.320 to 0.643) | 14 | 28 | 1 |
| frame sites only | Baseline | 0.057 (0.029 to 0.089) | 0.867 (0.666 to 1.000) | 0.107 (0.056 to 0.162) | 13 | 214 | 2 |

#### Audited labels (version 2), without T0019

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.684 (0.606 to 0.764) | 0.931 (0.867 to 0.985) | 0.789 (0.733 to 0.845) | 18 | 31 | 5 |
| frame + S0001 (weight 50.175) | Baseline | 0.214 (0.189 to 0.241) | 0.931 (0.869 to 0.985) | 0.348 (0.314 to 0.384) | 18 | 247 | 5 |
| frame sites only | Model | 0.354 (0.220 to 0.488) | 0.773 (0.583 to 0.944) | 0.486 (0.328 to 0.620) | 17 | 31 | 5 |
| frame sites only | Baseline | 0.064 (0.037 to 0.095) | 0.773 (0.588 to 0.938) | 0.119 (0.070 to 0.171) | 17 | 247 | 5 |

#### First labels (version 1), all sites

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.687 (0.612 to 0.768) | 0.932 (0.874 to 0.986) | 0.791 (0.734 to 0.849) | 19 | 31 | 5 |
| frame + S0001 (weight 50.175) | Baseline | 0.216 (0.191 to 0.245) | 0.932 (0.874 to 0.985) | 0.351 (0.316 to 0.389) | 19 | 247 | 5 |
| frame sites only | Model | 0.367 (0.232 to 0.511) | 0.783 (0.607 to 0.947) | 0.500 (0.348 to 0.639) | 18 | 31 | 5 |
| frame sites only | Baseline | 0.068 (0.039 to 0.100) | 0.783 (0.600 to 0.944) | 0.125 (0.074 to 0.178) | 18 | 247 | 5 |

#### First labels (version 1), high-confidence labels only

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.685 (0.609 to 0.765) | 0.985 (0.953 to 1.000) | 0.808 (0.750 to 0.862) | 16 | 30 | 1 |
| frame + S0001 (weight 50.175) | Baseline | 0.224 (0.198 to 0.252) | 0.970 (0.927 to 1.000) | 0.363 (0.329 to 0.401) | 15 | 223 | 2 |
| frame sites only | Model | 0.333 (0.200 to 0.476) | 0.938 (0.800 to 1.000) | 0.492 (0.327 to 0.632) | 15 | 30 | 1 |
| frame sites only | Baseline | 0.059 (0.032 to 0.090) | 0.875 (0.700 to 1.000) | 0.111 (0.061 to 0.164) | 14 | 223 | 2 |

#### First labels (version 1), without T0019

| Sites | Method | Precision | Recall | F1 | Found | False alarms | Missed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frame + S0001 (weight 50.175) | Model | 0.684 (0.612 to 0.768) | 0.931 (0.869 to 0.985) | 0.789 (0.734 to 0.847) | 18 | 31 | 5 |
| frame + S0001 (weight 50.175) | Baseline | 0.214 (0.189 to 0.241) | 0.931 (0.869 to 0.986) | 0.348 (0.314 to 0.384) | 18 | 247 | 5 |
| frame sites only | Model | 0.354 (0.229 to 0.491) | 0.773 (0.579 to 0.941) | 0.486 (0.339 to 0.623) | 17 | 31 | 5 |
| frame sites only | Baseline | 0.064 (0.037 to 0.094) | 0.773 (0.583 to 0.947) | 0.119 (0.070 to 0.169) | 17 | 247 | 5 |

### Three classes

**Model, version 2, frame + S0001 (weight 50.175)** (macro-F1 0.567)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 67.175 | 0 | 5 | 0.677 | 0.931 | 0.784 |
| warehouse | 10 | 0 | 36 | 0.000 | 0.000 | 0.000 |
| other | 22 | 0 | 344 | 0.893 | 0.940 | 0.916 |

**Model, version 2, frame sites only** (macro-F1 0.465)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 17 | 0 | 5 | 0.347 | 0.773 | 0.479 |
| warehouse | 10 | 0 | 36 | 0.000 | 0.000 | 0.000 |
| other | 22 | 0 | 344 | 0.893 | 0.940 | 0.916 |

**Baseline, version 2, frame + S0001 (weight 50.175)** (macro-F1 0.301)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 67.175 | 0 | 5 | 0.213 | 0.931 | 0.347 |
| warehouse | 31 | 0 | 15 | 0.000 | 0.000 | 0.000 |
| other | 217 | 0 | 149 | 0.882 | 0.407 | 0.557 |

**Baseline, version 2, frame sites only** (macro-F1 0.225)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 17 | 0 | 5 | 0.064 | 0.773 | 0.118 |
| warehouse | 31 | 0 | 15 | 0.000 | 0.000 | 0.000 |
| other | 217 | 0 | 149 | 0.882 | 0.407 | 0.557 |

**Model, auditor classes, frame + S0001 (weight 50.175)** (macro-F1 0.551)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 67.175 | 0 | 5 | 0.677 | 0.931 | 0.784 |
| warehouse | 10 | 0 | 68 | 0.000 | 0.000 | 0.000 |
| other | 22 | 0 | 312 | 0.810 | 0.934 | 0.868 |

**Model, auditor classes, frame sites only** (macro-F1 0.449)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 17 | 0 | 5 | 0.347 | 0.773 | 0.479 |
| warehouse | 10 | 0 | 68 | 0.000 | 0.000 | 0.000 |
| other | 22 | 0 | 312 | 0.810 | 0.934 | 0.868 |

**Baseline, auditor classes, frame + S0001 (weight 50.175)** (macro-F1 0.288)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 67.175 | 0 | 5 | 0.213 | 0.931 | 0.347 |
| warehouse | 44 | 0 | 34 | 0.000 | 0.000 | 0.000 |
| other | 204 | 0 | 130 | 0.769 | 0.389 | 0.517 |

**Baseline, auditor classes, frame sites only** (macro-F1 0.212)

| True class | called dc | called warehouse | called other | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| dc | 17 | 0 | 5 | 0.064 | 0.773 | 0.118 |
| warehouse | 44 | 0 | 34 | 0.000 | 0.000 | 0.000 |
| other | 204 | 0 | 130 | 0.769 | 0.389 | 0.517 |

### Construction start, gravel lots read as graded ground (main)

| Method | Label confidence | Sites | Hits | Hits by chance | With a predicted month | Median miss (months) | 90th percentile miss | Median bracket (months) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Model | all | 14 | 12 (86%) | 25% | 93% | 0 | 0 | 29 |
| Model | high | 12 | 11 (92%) | 25% | 92% | 0 | 0 | 29 |
| Model | low | 2 | 1 (50%) | 24% | 100% | 1.5 | 2.7 | 29 |
| Baseline | all | 14 | 7 (50%) | 25% | 100% | 5.5 | 52.1 | 29 |
| Baseline | high | 12 | 7 (58%) | 25% | 100% | 0 | 52.7 | 29 |
| Baseline | low | 2 | 0 (0%) | 24% | 100% | 16.5 | 20.9 | 29 |

### Construction start, gravel lots read as car parks

| Method | Label confidence | Sites | Hits | Hits by chance | With a predicted month | Median miss (months) | 90th percentile miss | Median bracket (months) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Model | all | 14 | 11 (79%) | 24% | 93% | 0 | 32 | 26 |
| Model | high | 12 | 10 (83%) | 25% | 92% | 0 | 0 | 27.5 |
| Model | low | 2 | 1 (50%) | 18% | 100% | 31 | 55.8 | 22 |
| Baseline | all | 14 | 6 (43%) | 24% | 100% | 16.5 | 55.1 | 26 |
| Baseline | high | 12 | 6 (50%) | 25% | 100% | 11 | 52.7 | 27.5 |
| Baseline | low | 2 | 0 (0%) | 18% | 100% | 46 | 74 | 22 |

### Single-feature probes

| Probe used alone | Precision | Recall | F1 |
| --- | --- | --- | --- |
| cooling_rows | 0.674 (0.601 to 0.755) | 0.917 (0.854 to 0.972) | 0.777 (0.719 to 0.835) |
| generator_yard | 0.635 (0.559 to 0.712) | 0.917 (0.852 to 0.972) | 0.750 (0.693 to 0.808) |
| docks | 0.154 (0.135 to 0.174) | 1.000 (1.000 to 1.000) | 0.267 (0.238 to 0.296) |

Left out as `cant_tell`: 2 sites under version 2 and 3 under version 1.

Start dates not scored: T0004: cleared before the first photo; T0015: cleared before the first photo; T0028: cleared before the first photo; T0035: cleared before the first photo; T0037: cleared before the first photo; T0041: cleared before the first photo; T0058: cleared before the first photo; T0068: cleared before the first photo; T0190: cleared before the first photo.

