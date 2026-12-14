# Phase 1: Ground truth (2026-12-14)

No baseline or model has been run. No test-area site has been labeled yet: the test frame
waits on the amendment decision in §4.

## 1. The DEQ generator sites: 8 of 46 located

| Step | Sites |
|---|---|
| permit-pipeline generator sites | 46 |
| facility address or coordinates found in the permit text (`dcfa.permits`) | 41 (40 street, 1 coordinates) |
| at least one confident Census geocode (`dcfa.geocode`, rules in docs/LOCATING.md) | 24 |
| photo check on NAIP 2025: **confirmed** (2+ data-center tells at the point) | **8** |
| photo check: plausible (large building, fewer than 2 tells; not counted as located) | 9 |
| photo check: construction site, no tells yet (not counted as located; see LOCATING.md amendment) | 3 |
| photo check: rejected | 4 |

**Located sites by county:**

| County | Located | Role |
|---|---|---|
| Loudoun | 3 | train |
| Prince William | 2 | **test** |
| Fairfax | 1 | **test** |
| Mecklenburg | 1 | outside the study area |
| Chesterfield | 1 | outside the study area |

**All 10 test-area generator sites:**

| Result | Sites |
|---|---|
| Confirmed | VA-74239 (Fairfax), VA-74241 and VA-74349 (Prince William) |
| Plausible | VA-71804, VA-72296, VA-74336 (Fairfax) |
| Construction, no tells yet | VA-74332 (Fairfax): active earthwork at the address |
| Not geocoded | VA-74262, VA-74342 (Prince William), VA-74118 (Manassas city) |

**Why sites were lost:**

- **No address in the permit (5 sites):** the clause names a technology park, a highway
  intersection, or "near Boydton". All 5 are outside Northern Virginia.
- **Census found no match for any address (16 sites):** mostly new streets in new data-center parks, such as
  Hyperspace Lane, Memphis Plaza and Deacon Falls Drive. TIGER lags construction.
- **County mismatch (1 site):** for VA-74262, Census puts 9905 Godwin Dr in Manassas city,
  while the DEQ listing says Prince William; its other two addresses had no match. The rule
  drops the point rather than guess which is right. (Both are test area.)

**Caveats:**

- **One campus may appear twice.** VA-74241 (13760 University Blvd) and VA-74349 (13720
  University Blvd) are 40 numbers apart and both point at the same campus. The test frame's
  100 m site merge will likely make them one site.
- **VA-74241 is a borderline call.** The data-center building only touches the 150 m circle.

## 2. Loudoun ground truth

| Layer | Count |
|---|---|
| Data-center parcels | 139: 103 built, 7 built/under construction, 29 under construction (129 train, 10 buffer) |
| `COM_DATA_CENTER` structures | 223 (197 train, 26 buffer) |
| `COM_LIGHT_IND_FLEX` / `COM_HEAVY_IND` structures | 607 / 14 |

- **Owner names:** 8 parcel owners are replaced with a placeholder because they are not
  clearly organizations. All 8 were blank in the source; no person was named.
- **Dates (unverified):** 217 of 223 data-center structures have a building-permit date. 184
  have a plausible year built; the rest use placeholders such as `1000`.

## 3. Training negatives: 40 hand-labeled

A random sample (seed 20261214) of 40 `COM_LIGHT_IND_FLEX` and `COM_HEAVY_IND` structures in
the train area, labeled on NAIP 2025 under PREREGISTRATION §3.3:

| Label | High confidence | Low confidence | Total |
|---|---|---|---|
| warehouse | 13 | 10 | 23 |
| other | 11 | 5 | 16 |
| data center | 0 | 1 | 1 |

The one data center (structure 80891) is coded "heavy industrial" by the county. It shows a
rooftop cooling grid and has no loading docks. **The county's industrial codes are not usable
as labels:** about 40% of the "light industrial/flex" sample is not a warehouse.

**OSM negatives are missing.** Overpass answered "at capacity" (HTTP 502/504) all day, and
two public mirrors were broken. The OSM puller (`dcfa.osm`) is written and will run once a
server answers.

## 4. Frame coverage check (PREREGISTRATION §3.4): the frame rule fails for recent sites

The rule as preregistered is "Microsoft footprint of at least 10,000 m²". Applied to Loudoun:

| Loudoun data centers | Covered by the frame rule |
|---|---|
| Parcels, built | 61 / 103 (59%) |
| Parcels, under construction | **2 / 29 (7%)** |
| Structures, building permit before 2021 | 94 / 133 (71%) |
| Structures, building permit 2021 or later | **1 / 84 (1%)** |

The Microsoft footprints were detected on 2014–2021 imagery, so they almost entirely miss
recent data centers. Used as preregistered, the test frame would contain almost no
data centers built since 2021. Those are exactly the ones the timing metric needs. The
preregistration says a fix must come as a dated amendment, before any test labeling. That
choice is left to the project owner.

## 5. Who labeled

All photo verdicts and negative labels were made by Claude (an AI model) reading NAIP chips,
under the written rules. Every chip can be regenerated with `dcfa.review.review_chip`, and
each row has a note giving its evidence.
