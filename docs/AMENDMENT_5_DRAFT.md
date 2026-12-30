# Amendment 5: the choices the final test still left open

**Adopted 2026-12-29 at 20:44 UTC** (see `PREREGISTRATION.md`). Kept below as drafted.

**State when written:** the audited labels (version 2) are committed. No chip, embedding, Sentinel-2 series,
baseline output or model output exists for any test-area site, and no start-date photo has been opened. The
construction-start labels are made under section 2 below. The rest is adopted when the user approves the test run.

Nothing here changes a threshold, a weight, a metric or the rule for "model beats baseline".

## 1. Sites and weights

- **Sites run:** the 436 frame sites plus S0001. **Sites scored:** those not labeled `cant_tell`; the number left
  out is reported.
- **Primary result, as registered (§3.2a, §7):** version 2 labels, frame sites with weight 1, and S0001 with
  weight 2,007 / 40 = 50.175.
- **What that means:** S0001 alone carries about 70% of the data center weight (50.175 of 72.175).
  - A stratum with one site never changes in a stratified bootstrap, so the interval does not show how much the
    result depends on it.
  - Swept sites that are not data centers do not join the test, so S0001 can raise precision with no matching
    false alarms.
  - **The frame-only result is therefore always reported right next to the primary one**, whichever looks better.
- **Also reported:** version 1 labels; high-confidence labels only; and a version without T0019.
- **T0019 and T0020** are two points beside one campus. Amendment 4 asked for a version that counts the campus
  once. The audit left T0020 as a data center and made T0019 `other`, so that version drops T0019 and keeps
  T0020, under both label versions. The primary result keeps both sites.
- **Point sites:** Sentinel-2 is read over a 60 m-radius disc (Amendment 2). Photo chips stay centred on the point.

## 2. Construction start (§7), fixed before any of these photos was opened

- **Labeler:** Claude, who also made the first labels. The auditor has not checked these dates.
- **Sites:** the 22 frame sites labeled `dc` in version 2, and S0001.
- **Photos:** NAIP 2016, 2018, 2021, 2023 and 2025. NAIP 2014 is used only where 2016 is missing or unreadable.
- **The 2025 footprint** is the site's building outlines in `frame_buildings.geojson`. For T0020 it is the buildings
  seen within 150 m of the point. For S0001 it is its drawn outline.
- **Cleared** means that at least half of that footprint is graded or bare soil, a building pad, or the same
  building that stands there in 2025, finished or not.
- **Undisturbed** is everything else: woods, fields, car parks, and older buildings that were later replaced.
- **Bracket:** from the last undisturbed photo before the final run of cleared photos (exclusive) to the first
  photo of that run (inclusive), using the acquisition date of the tile over the site.
- **Not scored, but counted:** sites already cleared in the first photo, whose bracket ends before 2017-01, and sites
  where less than half is cleared even in 2025.
- **Added after the start dates were labeled, before any prediction existed:** at T0020 (2023) and T0056 (2021) the
  answer depends on whether a construction gravel lot counts as graded ground or as a car park. The main brackets
  count it as graded ground. Every timing score is also given with it read as a car park.
- **Months:** a predicted month is a hit if any day of it lies inside the bracket. The miss is the number of months
  to the nearest bracket month.
- **Predicted month:** the model's start month for sites it calls DC, and the baseline's clearing month for sites it
  calls DC. No prediction is a miss for the hit rate and is left out of the miss in months. Coverage is given
  beside both.
- **Null reference:** for each scored site, the bracket months between 2017-01 and 2026-11 divided by 119, averaged.

## 3. The three-class table

Neither method ever predicts `warehouse`. A site not called DC is counted as `other`, so the warehouse column is
empty. Warehouse precision and F1 are set to 0, and macro-F1 includes that 0. The table is given twice: with
the version 2 labels, and with the auditor's blind answers for the 39 warehouse or other differences that were
not reviewed.

## 4. How the run works

- The Sentinel-2 download is part of the test run. It does not start before the user approves the run.
- It can be stopped and continued: finished months are kept, a month that fails is not saved, and nothing is
  computed until all 119 months are there.
- **The Sentinel-2 reader was made lighter before the run.** It now downloads each needed block once instead of several
  times. Nine training months, rebuilt with it, gave the same values as the files both methods were tuned on.
- **Reader change during the download (2026-12-29, 24 of 119 months saved, nothing computed).** The computer crashed and
  the download was continued. At the same time the reader was changed (commit 300d685): when the host cuts a read off,
  only that block is read again, where before the whole month started over. A block that keeps failing still stops the
  month. Training month 2018-06, read again with it, is equal to the saved file for all 192 sites. The 24 months already
  saved (2017-01 to 2018-11 and 2019-02) were kept as they were.
- Where two overlapping tiles give a site the same number of clear pixels, which one is used is arbitrary, but the same
  every time for the same sites. The training series was made the same way.
- Both methods are applied once. Their outputs go into one file, whose hash is recorded. The runner refuses to
  overwrite it. All scores are computed from that file.
- If a code error forces a second run, both results are reported with the fix (§9).
- If a site has no NAIP 2025 chip, the most recent earlier year is used and flagged (Amendment 3 §2). Coverage is
  checked from the photo catalogue before the run.
- F1 intervals and the paired difference use 2,000 stratified resamples, seed 20261214. A resample with no DC
  predicted and none present counts as F1 = 0.
