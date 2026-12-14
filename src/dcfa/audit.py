"""Audit packet for the test labels: native-resolution NAIP 2025 crops of the sites most worth a
second look, plus a CSV the auditor fills in.

Sites in the packet:
- every site labeled `dc`;
- every low-confidence or `cant_tell` site;
- a seeded random sample (AUDIT_RANDOM_N) of the remaining high-confidence sites.

Each crop is centred on the site and capped at MAX_SPAN_M so the pixels stay near native
resolution. Large sites therefore show only their centre; the full-site chip is in
data/cache/label_chips. The auditor writes in `audit_label` etc.; the original columns are
never edited, so the two passes give an agreement number.

Also draws the 10% self-relabel list (§3.3), seeded, for a pass on or after RELABEL_DUE.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

import geopandas as gpd
from PIL import Image, ImageDraw
from pyproj import Transformer

from dcfa import geo, naip, prereg

LABELS = geo.ROOT / "data" / "labels" / "test_sites.csv"
FRAME = geo.ROOT / "data" / "test_frame" / "frame_sites.geojson"
OUT = geo.ROOT / "docs" / "audit"
AUDIT_CSV = geo.ROOT / "data" / "labels" / "audit_v1.csv"
RELABEL_CSV = geo.ROOT / "data" / "labels" / "self_relabel_ids.csv"
RELABEL_DUE = "2026-12-21"
AUDIT_RANDOM_N = 30
MAX_SPAN_M = 400
PX = 1000


def audit_ids(rows: list[dict]) -> list[str]:
    must = [r["site_id"] for r in rows
            if r["label"] in ("dc", "cant_tell") or r["confidence"] == "low"]
    rest = sorted(r["site_id"] for r in rows if r["site_id"] not in set(must))
    rng = random.Random(prereg.SEED)
    return sorted(must) + sorted(rng.sample(rest, AUDIT_RANDOM_N))


def relabel_ids(rows: list[dict]) -> list[str]:
    ids = sorted(r["site_id"] for r in rows)
    n = round(len(ids) * prereg.RELABEL_FRACTION)
    return sorted(random.Random(prereg.SEED + 1).sample(ids, n))


def crop(site_id: str, geom_wgs, out: Path) -> Path | None:
    g = gpd.GeoSeries([geom_wgs], crs=geo.WGS84).to_crs(geo.UTM).iloc[0]
    x0, y0, x1, y1 = g.bounds
    half = min(MAX_SPAN_M / 2, max(x1 - x0, y1 - y0) / 2 + 40)
    c = g.centroid
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(c.x, c.y)
    arr = naip.read_mosaic(lon, lat, 2025, half)
    if arr is None:
        return None
    img = Image.fromarray(arr).resize((PX, PX))
    d = ImageDraw.Draw(img)
    shape = g if g.geom_type == "Polygon" else g.buffer(30).convex_hull
    ring = shape.exterior.coords
    d.line([((x - (c.x - half)) / (2 * half) * PX, ((c.y + half) - y) / (2 * half) * PX)
            for x, y in ring], fill=(255, 0, 255), width=2)
    d.rectangle([0, 0, 360, 18], fill=(0, 0, 0))
    d.text((4, 3), f"{site_id}  {int(2 * half)} m across  NAIP 2025", fill=(255, 255, 0))
    img.save(out)
    return out


def build() -> list[str]:
    with LABELS.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    by_id = {r["site_id"]: r for r in rows}
    ids = audit_ids(rows)
    frame = gpd.read_file(FRAME).set_index("site_id")
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in ids:
        p = OUT / f"{sid}.jpg"
        if not p.exists():
            tmp = crop(sid, frame.loc[sid, "geometry"], OUT / f"{sid}.png")
            if tmp:
                Image.open(tmp).convert("RGB").save(p, quality=80)
                tmp.unlink()
    with AUDIT_CSV.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["site_id", "why", "label", "status", "confidence", "tells", "note",
                    "audit_label", "audit_status", "audit_confidence", "audit_note"])
        for sid in ids:
            r = by_id[sid]
            why = ("dc" if r["label"] == "dc" else "cant_tell" if r["label"] == "cant_tell"
                   else "low" if r["confidence"] == "low" else "random")
            w.writerow([sid, why, r["label"], r["status"], r["confidence"], r["tells"],
                        r["note"], "", "", "", ""])
    with RELABEL_CSV.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["site_id", "due_on_or_after"])
        for sid in relabel_ids(rows):
            w.writerow([sid, RELABEL_DUE])
    return ids


if __name__ == "__main__":
    print(len(build()), "sites in the audit packet")
