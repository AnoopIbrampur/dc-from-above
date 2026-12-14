# Amendment 1: test-frame source (evidence)

Status: **adopted 2026-12-14** by the project owner, and copied into PREREGISTRATION.md
under Amendments, which is the binding text. This file keeps the evidence.

The amendment rests only on Loudoun (training-side) numbers and on layer metadata. No
test-area site has been labeled. The 7 test-area DEQ points were viewed in Phase 1 for
locating, and this proposal does not depend on them.

## Why

The PREREGISTRATION §3.4 check showed that the preregistered frame source (Microsoft
footprints at least 10,000 m²) misses nearly every recent data center, because Microsoft's
imagery ends in 2021.

| Loudoun data centers covered by the frame rule | Microsoft (prereg) | County layer | County + Microsoft |
|---|---|---|---|
| Parcels, built | 61/103 | 76/103 | 80/103 (78%) |
| Parcels, under construction | 2/29 | 5/29 | 6/29 (21%) |
| Structures, building permit before 2021 | 94/133 | 100/133 | 104/133 (78%) |
| **Structures, building permit 2021 or later** | **1/84 (1%)** | 34/84 | **35/84 (42%)** |
| Structures, permit 2021 / 2022 / 2023 | 0/13, 0/21, 0/18 | 8/13, 15/21, 11/18 | |
| Structures, permit 2024 / 2025 | 0/14, 1/18 | 0/14, 0/18 | |

The county layers are maintained by the counties' GIS offices, independent of this project's
baseline and model:

| County | Buildings | Of which 10,000 m² or more | Newest dates |
|---|---|---|---|
| Fairfax | 282,839 | 330 | effective dates to 2024-03 |
| Prince William | 197,577 | 205 | created dates to 2026-08 |
| Loudoun | 144,680 | 254 | updated to 2025-02 |

Merging touching footprint parts changed almost nothing (see `data/derived/frame_coverage_loudoun.json`).

## Proposed change to §3.1

The frame becomes the union of the following. Sites are then merged at 100 m as before.

1. **County footprints** of at least 10,000 m²: the Fairfax and Prince William layers.
2. **Microsoft footprints** of at least 10,000 m², as preregistered. These are the only source
   for Manassas city, Manassas Park and Fairfax city, which the county layers do not cover.
3. **Planned buildings** of at least 10,000 m²:
   - Fairfax's "Buildings Planned" layer, with STATUS in Plan Approved, Start Construction,
     Framing Complete, Final Inspection or Ready for Occupancy (**26** records at 10,000 m² or
     more in true area; an earlier draft said about 270, which came from a prefilter in
     web-Mercator units that inflate areas about 1.6× here);
   - Prince William's footprints with StructureStatus = Pending (1 record).

   This part **cannot be validated on Loudoun**, because no equivalent Loudoun layer was found.
   That limit is stated in the results.
4. **DEQ sites**, as preregistered (footprints of at least 2,500 m² within 150 m of a
   geocoded point).

## Proposed new §3.2a: a sweep to measure what the frame misses

- **The sample:** 40 one-km grid cells drawn at random (seed 20261214) from the test area.
- **The labeling:** every large structure (at least 10,000 m²) and every construction site in
  those cells is labeled by hand on NAIP 2025 under §3.3, whether or not it is in the frame.
- **What it gives:**
  - an estimate of the frame's miss rate in the test area, with a 95% interval;
  - any data centers it finds join the test set as a separate stratum, weighted by inverse
    inclusion probability.
- **Constraint:** the sweep uses no model, baseline or satellite-index output.

## Known limit that remains

In Loudoun, no frame source catches data centers permitted in 2024–2025. They are mostly
still under construction, or finished after the footprint layers were last updated. The test
set will therefore under-represent the newest sites. This limit is reported next to every
timing result.
