# The labeler's own repeat (§3.3)

**If you are about to audit the labels, read this afterwards. It says where the first labels look weak.**

Done 2026-12-29 on the 44 sites drawn in `data/labels/self_relabel_ids.csv`, 15 days after the first pass. The
same labeler (Claude) saw the NAIP 2025 photos in a new random order with the IDs covered. The repeat labels were
committed (a30a6c7) before they were compared with the first ones.

| | Sites | Same label | Cohen's kappa |
|---|---|---|---|
| All | 44 | 41 | 0.78 |
| Without three sites whose first label had been read again that day (T0068, T0298, T0384) | 41 | 38 | 0.75 |

This is one labeler agreeing with itself, not agreement between people.

| Site | First label | Repeat | Already in the audit packet |
|---|---|---|---|
| T0033 | warehouse, high confidence | data center, high confidence | no |
| T0137 | warehouse, low confidence | other, low confidence | yes |
| T0392 | warehouse, low confidence | other, low confidence | yes |

T0033 matters most. It is a long plain-roofed building with a line of generator enclosures along one side and few
or no docks. If the auditor agrees, a data center was missed in a label marked high confidence. Only 5
high-confidence warehouses outside the packet were in the repeat, so 1 of 5 is a rough figure. It was still enough to
send all 27 of them to the audit. The 29 high-confidence "other" sites outside the packet all kept their label.

`test_sites.csv` has not been changed. The audit decides all three.
