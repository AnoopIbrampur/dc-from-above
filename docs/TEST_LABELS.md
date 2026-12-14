# Test labels: record of the first full pass (2026-12-14)

This is the record that §3.2 and §3.2a of `PREREGISTRATION.md` call for. It was written before
any baseline or model was run on the test area. Nothing has been run there yet.

**Status: version 1, before the audit.** The user is auditing the labels. Their corrections go in a
separate column, not over these labels. The test run uses the audited version, which will be
committed with its own hashes. Nothing runs on the test area before that.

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
