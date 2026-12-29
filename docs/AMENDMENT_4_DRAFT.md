# Amendment 4: how the audit of the test labels works

**Adopted 2026-12-29 at 18:25:56 UTC** (see `PREREGISTRATION.md`). Kept below as drafted, with one dated change.

**State when written:** no baseline or model output exists for any test-area site. No audit answer has
been given. This draft is adopted when the auditor presses "Start" on the audit page, which shows these
rules, and that time is recorded with the answers.

## Why the audit packet changes

- **The most heavily weighted label was not in it.** The packet was drawn from the frame only, so the one
  swept data center (S0001, weight 50.2) was never up for audit. The packet's own rule (every `dc`,
  `cant_tell` or low-confidence label) now covers swept objects outside the frame too.
- **27 more high-confidence sites joined the audit.** The labeler's own repeat (below) disagreed with a
  high-confidence label that the packet had left out, so every unaudited site of that kind is now included. The
  auditor should not be primed, so the kind is named only in `docs/SELF_RELABEL.md`, to be read after the audit.
  That makes 135 sites: 99 from the packet, 27 added here and 9 swept objects.
- **Some photos could not be judged.** T0019 and T0020 are points on a road, shown 80 m across. 24 sites were
  wider than their photo. Every site now also has a whole-site view.
- **NAIP 2023** is shown as context, as §3.3 asks. The first pass skipped it.
- **The packet showed the labels.** The audit is now blind first.

## The rules

1. **Blind first.** Sites come in a random order (seed 20261214) with no ID, label, note, group or DEQ record.
   The auditor picks data center, warehouse, something else, or not sure.
2. **Data center needs two tells**, as in §3.3. The auditor ticks the ones they see. The outline marks the building
   or buildings to judge. Cooling units, generators or a substation right beside them on the same site count too,
   because §3.3 puts the generator yard beside the building. For bare ground or a half-built site, the answer is
   not sure unless two tells are visible.
3. **Mixed sites.** A site is a data center if any building inside the outline meets the two-tell rule. The first
   pass worked this way. For the two point sites, the buildings that count are those within 150 m of the point,
   the same distance §3.1 uses.
4. **Second look.** Only the sites where the two answers differ come back, with both labels and the first note
   shown. Parts of a note that cite a public record are hidden (T0019, T0020, T0135, T0190), because §3.3 keeps
   records apart from the label. The auditor's final answer replaces the first label.
5. **Not sure keeps the first label**, with its confidence set to low. It does not turn a site into `cant_tell`,
   because that would drop it from the scoring.
   A site where the two blind answers differ also ends as low confidence, whoever is right. Everywhere else the
   first confidence and status stay.
6. **Files.** `test_sites.csv` (version 1) is never edited. The result is `test_sites_v2.csv`, held to the same
   checks. An audited swept object that ends as a data center joins the sweep stratum with weight 50.2, and one
   that ends as anything else leaves it.
7. **When the rest must be reviewed.** The 310 sites left out of the audit are all high-confidence `other`. The 26
   random sites with that label stand in for them. If any of the 26 ends as a data center, the auditor also reviews
   the 310 before the test run. Even 0 of 26 leaves room for an error rate of about 11%, and the result will say
   so. A data center found among the 27 added sites does not trigger this, because every site of that kind is
   already in the audit.
8. **Agreement** is computed from the blind answers and reported by group: data center, can't tell, low
   confidence, random, the 27 added sites and swept.

## Change made between the two rounds (2026-12-29)

**Rule 4 now covers 23 sites, not 62.** The auditor pressed Start at 18:25:56 UTC, finished the blind round at
18:44:56 and closed it at 18:47:05. They then asked not to go through all 62 differences. Before any final answer was given,
the second look was limited to the differences that can change the main result:

- 16 where one side said data center and the other did not;
- 7 the first labeler had marked `cant_tell`, which decides whether a site is scored at all.

The other 39 are warehouse against something else: 36 first labeled other and 3 first labeled warehouse. The main
result only asks data center or not, so they cannot change it. They keep the first label with low confidence. The
secondary three-class table will be given twice, once with the first labels and once with the auditor's answers
for these 39.

What this change could have been influenced by:

- It was made after the blind answers had been compared with the first labels, so it was not blind to them.
- It was made before any baseline or model output existed for a test site.
- Agreement (rule 8) still uses all 135 blind answers.

**Pace.** The blind round took 19 minutes, with a median of 3 seconds per photo. 22 answers came within about 2
seconds of the one before. 13 of those matched the first label, so they were not looked at twice.

## How the test will use it

- **The main result uses version 2.** The version 1 result is reported next to it.
- **T0019 and T0020** are 128 m apart beside one campus, so the frame counts that campus twice. The main result
  keeps both, as the frame rule says. A second version counts them once.

## The labeler's own repeat (§3.3)

The 44 sites in `self_relabel_ids.csv` have been due since 2026-12-21. They are labeled again by the first
labeler (Claude), shuffled and with IDs hidden, and committed before the agreement is computed.

**Done 2026-12-29:** 41 of 44 the same, kappa 0.78 (38 of 41 and 0.75 without the three sites whose first label
had been seen again). The three differences are all in the audit. Details are in `docs/SELF_RELABEL.md`.

## What each side had already seen

- The repository is public and its old audit packet lists the first labels. The auditor was told in chat that
  T0020 was labeled a data center and that its photo showed a road.
- While the page was being tested, the auditor's screen could show a few of the photos. One test screen showed the
  photo, first label and note of S0001, the site with weight 50.2. The auditor was also told that a mismatch in
  the repeat had led to 27 similar sites being added, without the class. The
  chat history of this work also holds first labels in its tool output, so the audit page asks the auditor not to
  look there.
- Before repeating the 44, the labeler had read the first labels of some of them again while preparing this
  audit. Those sites are named with the result, and the agreement is given with and without them.

## Still needed before the test run

- The construction-start brackets of §7 were never labeled. They are made once the list of data centers is
  final, still before any output exists.
- The test run needs its own go-ahead.
