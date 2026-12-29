"""Turn the finished audit into version 2 of the test labels (Amendment 4).

    python -m dcfa.audit_result

Reads data/labels/audit_answers.json. Writes test_sites_v2.csv, sweep_objects_v2.csv and audit_summary.json next
to it. Version 1 is never edited.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from dcfa import audit, audit_app, audit_views

V2 = audit.LABELS.with_name("test_sites_v2.csv")
SWEEP_V2 = audit.LABELS.with_name("sweep_objects_v2.csv")
SUMMARY = audit.LABELS.with_name("audit_summary.json")
HEADER = ["site_id", "label", "status", "confidence", "tells", "note", "source"]
SIGNS = {"cooling": "cooling units", "generators": "generators", "substation": "substation",
         "no_docks": "few or no docks"}


class NotFinished(ValueError):
    pass


def settle(first: dict, blind: dict, final: dict | None) -> dict:
    """One site's version 2 row from the first label, the blind answer and the final answer if they differed."""
    row = {k: first[k] for k in HEADER[:-1]}
    if blind["label"] == "not_sure":
        return {**row, "confidence": "low", "source": "v1, auditor not sure"}
    if blind["label"] == first["label"]:
        return {**row, "source": "both"}
    if not audit_app.needs_second_look(first["label"], blind["label"]):
        return {**row, "confidence": "low", "source": "v1, auditor differed"}
    if final is None:
        raise NotFinished(f"{first['site_id']} still needs a final answer")
    if final["label"] in ("not_sure", first["label"]):
        return {**row, "confidence": "low", "source": "v1, after a second look"}
    saw = f": {' + '.join(SIGNS[t] for t in final['tells'])}" if final["tells"] else ""
    return {**row, "label": final["label"], "confidence": "low", "tells": str(len(final["tells"])),
            "note": f"auditor's label{saw}", "source": "auditor"}


def settle_all(sites: list[dict], answers: dict) -> dict[str, dict]:
    if not answers["blind_closed"]:
        raise NotFinished("the blind answers are not closed yet")
    return {s["site_id"]: settle(s, answers["blind"][s["site_id"]], answers["final"].get(s["site_id"]))
            for s in sites}


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa. None when both sides used one and the same label throughout."""
    n = len(pairs)
    if not n:
        return None
    agree = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(left[k] * right[k] for k in left) / n**2
    return None if chance == 1 else (agree - chance) / (1 - chance)


def summary(sites: list[dict], answers: dict, settled: dict[str, dict]) -> dict:
    """Agreement from the blind answers, by group, and what changed."""
    groups = {}
    for group in ("all", "dc", "cant_tell", "low", "random", "warehouse", "swept"):
        rows = [s for s in sites if group in ("all", s["group"])]
        pairs = [(s["label"], answers["blind"][s["site_id"]]["label"]) for s in rows]
        sure = [p for p in pairs if p[1] != "not_sure"]
        k = kappa(sure)
        groups[group] = {"sites": len(rows), "not_sure": len(pairs) - len(sure), "answered": len(sure),
                         "same": sum(a == b for a, b in sure), "kappa": None if k is None else round(k, 3)}
    changed = [{"site_id": s["site_id"], "group": s["group"], "first": s["label"],
                "final": settled[s["site_id"]]["label"]}
               for s in sites if settled[s["site_id"]]["label"] != s["label"]]
    kept = Counter((s["label"], answers["blind"][s["site_id"]]["label"]) for s in sites
                   if settled[s["site_id"]]["source"] == "v1, auditor differed")
    return {"started": answers["started"], "blind_closed": answers["blind_closed"], "agreement": groups,
            "changed": changed,
            "differences_not_reviewed": [{"first": f, "blind": b, "sites": n} for (f, b), n in sorted(kept.items())],
            "review_the_rest": any(c["group"] == "random" and c["first"] == "other" and c["final"] == "dc"
                                   for c in changed)}


def write(sites: list[dict], answers: dict, labels: Path = audit.LABELS, v2: Path = V2,
          sweep_v2: Path = SWEEP_V2, out: Path = SUMMARY) -> dict:
    settled = settle_all(sites, answers)
    with labels.open(newline="") as fh:
        rows = [settled.get(r["site_id"], {**r, "source": "v1, not audited"}) for r in csv.DictReader(fh)]
    _csv(v2, rows)
    _csv(sweep_v2, [settled[s["site_id"]] for s in sorted(sites, key=lambda s: s["site_id"]) if s["group"] == "swept"])
    result = summary(sites, answers, settled)
    result["test_sites"] = dict(Counter(r["label"] for r in rows))
    result["swept_data_centers"] = [i for i, r in settled.items() if i.startswith("S") and r["label"] == "dc"]
    out.write_text(json.dumps(result, indent=1) + "\n")
    return result


def _csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    print(json.dumps(write(audit_views.sites(), json.loads(audit_app.ANSWERS.read_text())), indent=1))
