"""Facility locations from DEQ permit text (already OCR'd by permit-pipeline).

`site_entities.address` in permit-pipeline is the company's MAILING address, so it is never
used. Instead we read the permit's own "authorized to ... located at <facility>" clause.

Only the parsed address parts are stored. The surrounding text is not: permit letters name
DEQ staff and company contacts.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dcfa.sources import PERMITS_DB

OCR_DIR = PERMITS_DB.parent / "ocr"
MAX_PAGES = 6

_CLAUSE = re.compile(r"located[\s.:]+(?:at|in|on)[\s.:]+", re.IGNORECASE)
_CLAUSE_END = re.compile(
    r"\s(?:in accordance|This permit|This amended|Approved|is issued)|\((?=[A-Za-z ]*County\))",
    re.IGNORECASE,
)
_SUFFIX = (r"Drive|Dr|Road|Rd|Street|St|Boulevard|Blvd|Parkway|Pkwy|Lane|Ln|Court|Ct|Way|"
           r"Avenue|Ave|Plaza|Highway|Hwy|Place|Pl|Circle|Cir|Terrace|Run|Pike|Trail|Turnpike")
# "10050 and 10051 Brickyard Way", "7475 and 7741 Deacon Falls Drive", "8851 - B Park Central"
_STREET = re.compile(
    rf"(?P<nums>\d{{1,6}}(?:\s*-\s*[A-Z]\b)?(?:\s*(?:,|and|&)\s*\d{{1,6}})*)\s+"
    rf"(?P<name>(?:(?:[NSEW]\.?\s)?[A-Z][A-Za-z.']*\s){{1,5}}(?:{_SUFFIX}))\.?\b"
)
_STATE = re.compile(r",?\s*\b(?:VA|Virginia)\b\.?,?\s*(?P<zip>\d{5})?(?![A-Za-z])")
_COUNTY = re.compile(r"\b[A-Z][a-z]+ County,\s*")
_SUFFIX_WORDS = {w.lower() for w in _SUFFIX.split("|")}
_COORD = re.compile(r"\b(3[6-9]\.\d{4,})\s*,\s*(-7[5-9]\.\d{4,})\b")


@dataclass
class Location:
    site_id: str
    page: str | None = None
    method: str = "none"  # street | coordinates | none
    streets: list[str] = field(default_factory=list)
    city: str | None = None
    zip: str | None = None
    lat: float | None = None
    lon: float | None = None
    note: str = ""

    def addresses(self) -> list[str]:
        tail = ", ".join(x for x in (self.city, "VA", self.zip) if x)
        return [f"{s}, {tail}" for s in self.streets]

    def row(self) -> dict:
        d = asdict(self)
        d["streets"] = " | ".join(self.streets)
        return d


def location_clauses(text: str) -> list[str]:
    flat = " ".join(text.split())
    out = []
    for m in _CLAUSE.finditer(flat):
        rest = flat[m.end(): m.end() + 400]
        end = _CLAUSE_END.search(rest)
        out.append(rest[: end.start()] if end else rest[:250])
    return out


def city_zip(clause: str) -> tuple[str | None, str | None]:
    """City = up to two capitalized words right before the last state mention."""
    text = _COUNTY.sub("", clause)
    states = [m for m in _STATE.finditer(text) if not text[m.end():m.end() + 1].isalpha()]
    if not states:
        return None, None
    last = states[-1]
    words = re.sub(r"[,.]", " ", text[: last.start()]).split()
    city: list[str] = []
    for w in reversed(words):
        if len(city) == 2 or not w[:1].isupper() or w.lower() in _SUFFIX_WORDS or w.isdigit():
            break
        city.insert(0, w)
    return (" ".join(city) or None), last.group("zip")


def parse_clause(clause: str) -> tuple[list[str], str | None, str | None, tuple | None]:
    """Streets, city, zip and (lat, lon) found in one location clause."""
    coord = _COORD.search(clause)
    streets = []
    for m in _STREET.finditer(clause):
        name = m.group("name").strip()
        nums = re.findall(r"\d{1,6}", m.group("nums"))
        streets += [f"{n} {name}" for n in nums]
    city, zip_ = city_zip(clause)
    return streets, city, zip_, (float(coord.group(1)), float(coord.group(2))) if coord else None


def locate_site(site_id: str, shas: list[str], ocr_dir: Path = OCR_DIR) -> Location:
    best = Location(site_id)
    for sha in shas:
        for page in sorted((ocr_dir / sha).glob("page-*.txt"))[:MAX_PAGES * 2]:
            for clause in location_clauses(page.read_text(errors="ignore")):
                streets, city, zip_, coord = parse_clause(clause)
                if coord:
                    return Location(site_id, page.name, "coordinates", lat=coord[0], lon=coord[1])
                if streets and city:
                    cand = Location(site_id, page.name, "street", streets, city, zip_)
                    if best.method == "none" or (zip_ and not best.zip):
                        best = cand
    if best.method == "none":
        best.note = "no street address or coordinates in a 'located at/in/on' clause"
    return best


def site_documents(db: Path = PERMITS_DB) -> dict[str, list[str]]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("SELECT DISTINCT site_id, source_sha FROM unit_versions ORDER BY 1, 2")
    out: dict[str, list[str]] = {}
    for site, sha in rows:
        out.setdefault(site, []).append(sha)
    con.close()
    return out


def site_localities(db: Path = PERMITS_DB) -> dict[str, str]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        """SELECT DISTINCT u.site_id,
                  (SELECT l.locality FROM listings l WHERE l.source LIKE 'va%'
                     AND l.listing_key LIKE replace(u.site_id, 'VA-', '') || '-%' LIMIT 1)
           FROM unit_versions u""").fetchall()
    con.close()
    return dict(rows)


def main() -> None:
    import pandas as pd

    from dcfa.geo import ROOT

    docs, locality = site_documents(), site_localities()
    rows = []
    for site, shas in docs.items():
        r = locate_site(site, shas).row()
        r["locality"] = locality.get(site)
        rows.append(r)
    df = pd.DataFrame(rows)[["site_id", "locality", "method", "streets", "city", "zip", "lat",
                             "lon", "page", "note"]]
    out = ROOT / "data" / "ground_truth" / "deq_site_addresses.csv"
    df.to_csv(out, index=False)
    print(df.drop(columns=["note", "page"]).to_string(index=False))
    print(df.method.value_counts().to_string())


if __name__ == "__main__":
    main()
