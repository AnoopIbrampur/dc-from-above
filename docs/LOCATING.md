# Locating the DEQ generator sites

Written 2026-12-14, before any review chip was looked at.

## Steps

1. **Address from the permit, never the mailing address.** `dcfa.permits` reads the permit's
   own "authorized to ... located at/in/on ..." clause. It parses street addresses (including
   lists such as "10050 and 10051 Brickyard Way"), the city and ZIP, or coordinates printed in
   the permit. Only the parsed parts are stored.
2. **Census batch geocoder** (`dcfa.geocode`). A point counts as confident only if:
   - Census returns Match;
   - the house number is the same as the permit's;
   - the county is the one on the DEQ listing;
   - the ZIP is the same, when the permit gives one.
3. **Photo check, on NAIP 2025.** A 500 m chip is drawn around each confident point, with a
   150 m circle (the preregistered DEQ radius) around the geocode. Each point gets one verdict:
   - **confirmed:** a building inside or touching the circle shows at least two data-center
     tells from PREREGISTRATION §3.3 (cooling-unit rows, a generator yard, an on-site
     substation, few loading docks), **or** a construction site there shows generator pads or
     a substation being built.
   - **plausible:** a large building touches the circle, but fewer than two tells are visible.
   - **rejected:** no large building or construction site touches the circle. The geocode
     landed somewhere else.

   A site is **located** if at least one of its points is confirmed. Plausible sites are
   reported separately and are not used as located sites. The verdicts are written to
   `data/ground_truth/deq_photo_check.csv`.

## Amendment 2026-12-14: rule gap found during review

The rule above defines **rejected** as "no large building or construction site touches the
circle", but it has no verdict for a construction site with no data-center tells yet. While
reviewing, four points (3 sites: VA-52173, VA-74332, VA-74348) were first marked rejected even
though their notes describe construction sites. That contradicts the rule's own wording, so they
are recoded to a fourth verdict:

- **construction_no_tells:** a graded pad or active earthwork touches the circle, but no
  generator pads, substation or building are visible yet.

These sites are **not** counted as located (the located count stays 8). They are kept apart
because they are the kind of site the Phase 4 timing analysis needs. VA-74341 (a clear-cut
forest, not graded) stays rejected.

## Who checks

The photo check was done by Claude (an AI model) reading the chips, under the rules above.
The chips are reproducible with `dcfa.review.review_chip`, so anyone can re-check a verdict.
