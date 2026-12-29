# Test labels: record of the first full pass (2026-12-14)

This is the record that §3.2 and §3.2a of `PREREGISTRATION.md` call for. It was written before
any baseline or model was run on the test area. Nothing has been run there yet.

**Status: audited. The test uses version 2**, described at the end of this page. Everything between here and there
is the record of version 1 as first written. No model or baseline has been run on the test area.

## Who labeled, and how

- **Labeler:** Claude (an AI model), working on the 2×2 contact sheets of NAIP 2025 chips
  (`dcfa.labeling`), one site per tile, with the site outline drawn on it.
  - Chips are cropped to each site's extent plus 60 m, so their resolution is often coarser
    than native 0.3 m. Low-confidence calls should be checked at native resolution.
  - Only NAIP 2025 was used. §3.3 says to use NAIP 2023 for context; this pass did not, which is
    a deviation.
  - No model, baseline or Sentinel-2 output existed or was shown.
- **Rules:** §3.3, unchanged. A DC needs at least two of the tells (a)–(d); every `dc` row has
  `tells` ≥ 2, and CI checks this.
- **Records seen while labeling:** the frame file carries a `deq_points` column, and the notes
  of T0135 and T0190 cite their DEQ point. So for the 8 sites with a DEQ point, the public
  record was visible when they were labeled. This is reported as a deviation from "public
  records are kept apart from the label". The other 428 sites carry no record.

## Frame (§3.2)

Every one of the 436 frame sites is labeled, so the "draw 100 more" rule has nothing left to
draw: **the frame is exhausted.**

| label | high | low | total |
|---|---|---|---|
| dc | 16 | 7 | 23 |
| warehouse | 31 | 15 | 46 |
| other | 336 | 28 | 364 |
| cant_tell | 0 | 3 | 3 |
| **total** | 383 | 53 | 436 |

Status: 432 built, 4 under construction.

**Minimum-size rule: not met.**
- §3.2 asks for ≥ 30 test DC sites. The frame holds **23** (16 high-confidence), plus 1 from
  the sweep stratum, for **24 in all**.
- As §3.2 says, the shortfall is reported, and the intervals will be wide.

## Sweep (§3.2a)

- All 40 cells were labeled: 42 objects of about 100 × 100 m or more, touching a cell. There
  are 2,007 eligible cells, so each sweep stratum site has weight 2,007 / 40 = 50.2.
- An object counts as **in the frame** if its labeled centre is within 100 m of a frame site.
  This threshold was fixed before matching.

| label | in frame | not in frame |
|---|---|---|
| dc | 0 | 1 |
| warehouse | 5 | 6 |
| other | 12 | 14 |
| cant_tell | 0 | 4 |

**Frame miss rate for DC sites: 1 of 1 swept DC sites (Clopper–Pearson 95% interval 0.025–1.0).**
- The one swept DC (cell C278000_4294000, Gainesville, Prince William) is built. It has
  rooftop cooling rows, a generator yard and a next-door substation.
- No Microsoft or county footprint of ≥ 2,500 m² lies within 200 m of it. That fits a building
  finished after those layers were made, and the Loudoun coverage check (§3.4) found the same
  gap.
- With n = 1 the interval is useless as an estimate. Still, the weight implies **about 50
  missed DC sites in the test area, against 23 in the frame.** The test set under-represents
  the newest data centers, and every result will say so.
- It joins the test set as its own stratum (weight 50.2) once a polygon has been digitized for
  it from NAIP 2025.

Sweep notes:
- Many in-frame and out-of-frame "other"/"warehouse" objects are edge-touching buildings, or
  buildings just over the size bar that the 10,000 m² frame rule leaves out.
- Three swept graded pads in the same Gainesville cell, one inside the DC campus, are
  `cant_tell` under construction.

## Known weak spots (to check in the audit)

- **Low-confidence "other" sites** are the likeliest missed DCs. The DC count is the binding
  constraint. Examples: T0181 (central bank of mechanical equipment), T0306, T0383, T0384, T0400,
  T0430.
- **Tells were counted by configuration judgment, not literally.** Taken literally, (a) + (d)
  would fit many schools and offices that have rooftop units and no docks. Two industrial sites,
  T0260 (power plant) and T0298 (plant with cooling-tower cells and a substation), are labeled
  `other` because their layout is not a data hall.

## Hashes (version 1)

Labels as of commit `cc7662e`:

```
dc70ecdc3f587802ec8da99d1d61b2d2611bfca7daa07433bcd2162c757a2178  data/labels/test_sites.csv
c51bfde2a690025629d4d46fd716797ed6fbebc84e3b3de3ad8bda9792e97e11  data/labels/sweep_objects.csv
3d1685671b208004ca9805b2b5c749cb9cb916a1b3b7de4c7d4645040a6f6aa4  data/labels/sweep_cells_reviewed.csv
```

## Version 2: after the audit (2026-12-29)

The user audited 135 sites under Amendment 4: first blind, then a second look at 23 differences.

| label | high | low | total |
|---|---|---|---|
| dc | 15 | 7 | 22 |
| warehouse | 27 | 19 | 46 |
| other | 321 | 45 | 366 |
| cant_tell | 0 | 2 | 2 |
| **total** | 363 | 73 | 436 |

With S0001 from the sweep, the test has **23 data centers. The planned minimum was 30**, so the intervals will be wide.

**What the audit changed:** four labels.

| Site | Version 1 | Version 2 |
|---|---|---|
| T0019 | dc | other |
| T0102 | cant_tell | other |
| S0003 | cant_tell | other |
| S0004 | cant_tell | other |

**How far the two labelers agreed before seeing each other's labels:**

| Question | Same | Cohen's kappa |
|---|---|---|
| Data center or not | 117 of 133 | 0.59 |
| Data center, warehouse or something else | 71 of 133 | 0.30 |

Two sites were "not sure" and are left out. First labels of `cant_tell` count as not a data center in the first
row and as a mismatch in the second.

**How independent the audit was.** It is a weaker check than the four changes suggest:

- Of the 16 blind differences on data center or not, **15 went back to the first label** once it was shown. The
  exception is T0019.
- In the blind round the auditor confirmed 15 of the 23 frame sites first labeled `dc`, and S0001. They also called
  8 other sites data centers: 4 first labeled warehouse and 4 first labeled other. All 8 were reversed in the second look.
- 3 of those 8 were among the 26 random high-confidence `other` sites. None stayed a data center, so rule 7 did not
  call for a review of the other 310.
- The blind round was quick, with a median of 3 seconds per photo.
- So version 2 still rests mostly on the first labeler's reading of the photos.

**T0033** stays `warehouse`. The auditor chose that blind. The first labeler's own repeat had called it a data center
(`docs/SELF_RELABEL.md`), so the two disagree about it.

### Hashes (version 2)

```
7c6e0078e5b79bf095420a771c0ed9fe5d1c56282fed0707f286af7aef5564d0  data/labels/test_sites_v2.csv
1cecfb98aab641dcfdf80d72f98ed2035991c6df687719a59ebf171badb868ac  data/labels/sweep_objects_v2.csv
c162dd168b4657547f4770b75bd21ed53267035c01cedffbb16efdbde586771c  data/labels/audit_answers.json
2abdc76a9fee9a868d952ea8f9bc2d98af281f06556e5bad566b8abccb654589  data/labels/audit_summary.json
dd7b8783f1dd86fbedfe7778bd06eeb63640854a40f506fe3f3b6e64bfd20e1a  data/labels/self_relabel.csv
```

## Construction-start brackets (2026-12-29)

Made by the first labeler under Amendment 5 §2, from NAIP 2016, 2018, 2021, 2023 and 2025. The rules were committed
(238afc0) before any of these photos was opened. No Sentinel-2 series or model output existed. The auditor has not
checked them.

- **23 data centers looked at, 14 scored.** The other 9 were already cleared or built in July 2016: T0004, T0015, T0028,
  T0035, T0037, T0041, T0058, T0068 and T0190.
- **When the 14 were cleared:** 2 between the 2016 and 2018 photos, 6 between 2018 and 2021, 5 between 2021 and 2023,
  and 1 between 2023 and 2025.
- **The brackets are wide:** the median covers 29 months. A month picked at random from 2017-01 to 2026-11 falls
  inside about 25% of the time, so a hit rate has to be read against that.

Judgment calls that matter:

- **S0001:** the woods were cleared between 2016 and 2018, but in 2021 most of the outline was grass, trees and road. The
  rule uses the last undisturbed photo, so the bracket is 2021 to 2023. A method that reports the first clearing will miss
  it.
- **T0135** has 14 building outlines, and about a third of their area is older buildings that still stand. Half of
  it is cleared only in the 2025 photo, so the bracket is 2023 to 2025.
- **T0020 and T0056 depend on how a construction gravel lot is read.** The rule lists car parks as undisturbed. Both
  sites had a gravel lot with parked cars, on ground already graded for the same project, and I counted it as cleared.
  - T0020, 2023 photo: counted as cleared, the bracket is 2018 to 2021. Read as a car park, it is 2023 to 2025.
  - T0056, 2021 photo: counted as cleared (one hall plus the lot, about 60% of the footprint), the bracket is 2016 to
    2018. Read as a car park, it is 2021 to 2023.
  - Every timing score will be given both ways. The second set of brackets is in `start_brackets_lots.csv`.

### Hashes (start dates)

```
e2e55e167809ea86aba1e2830a9753af6a762197d59278d3e477605a4c7feb35  data/labels/start_marks.csv
9665bda19c5d3dd6865d00518a627b540aff2d14e3354f90019cf5849fef58ee  data/labels/start_photo_dates.csv
4096f6b00839dab30b13ae776d142692a5360632663ed0b787fc61107d971074  data/labels/start_brackets.csv
af0637e4860d22548465e2f03e1091d1d07e2491469f27d864c3e0451c978065  data/labels/start_brackets_lots.csv
```
