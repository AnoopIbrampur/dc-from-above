"""Construction-start brackets for the test data centers (§7, Amendment 5 §2).

    python -m dcfa.brackets photos     # one strip of NAIP photos per site, for hand labeling
    python -m dcfa.brackets build      # data/labels/start_marks.csv -> start_brackets.csv

Hand marks are one row per site and year: cleared, undisturbed or unreadable.
"""

from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import pandas as pd
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry.base import BaseGeometry

from dcfa import audit, audit_result, audit_views, geo, naip, prereg

YEARS = (2016, 2018, 2021, 2023, 2025)
MARKS = geo.ROOT / "data" / "labels" / "start_marks.csv"
DATES = geo.ROOT / "data" / "labels" / "start_photo_dates.csv"
BRACKETS = geo.ROOT / "data" / "labels" / "start_brackets.csv"
BRACKETS_LOTS = BRACKETS.with_name("start_brackets_lots.csv")
# "cleared" only because a construction gravel lot counts as graded ground; read as a car park it would not
LOT_MARKS = {("T0020", "2023"), ("T0056", "2021")}
PHOTO_DIR = geo.ROOT / "data" / "cache" / "start_photos"
STATES = ("cleared", "undisturbed", "unreadable")
MARGIN_M = 60
PX = 620
WINDOW = ("2017-01", "2026-11")


def footprints() -> dict[str, tuple[BaseGeometry, BaseGeometry]]:
    """site_id -> (site outline, 2025 footprint) in UTM for every version 2 data center."""
    with audit_result.V2.open(newline="") as fh:
        ids = [r["site_id"] for r in csv.DictReader(fh) if r["label"] == "dc"]
    frame = gpd.read_file(audit.FRAME).to_crs(geo.UTM).set_index("site_id").geometry
    parts = gpd.read_file(geo.ROOT / "data" / "test_frame" / "frame_buildings.geojson").to_crs(geo.UTM)
    out = {}
    for i in ids:
        g = frame[i]
        if g.geom_type == "Point":
            g = g.buffer(prereg.DEQ_RADIUS_M)
            out[i] = (g, g)
        else:
            out[i] = (g, parts[parts.representative_point().within(g.buffer(1))].union_all())
    s = gpd.read_file(audit_views.SWEEP_DC).to_crs(geo.UTM).set_index("site_id").geometry
    return out | {i: (g, g) for i, g in s.items()}


def _panel(site_id: str, outline: BaseGeometry, foot: BaseGeometry, year: int) -> tuple[Image.Image, str]:
    """One photo with the footprint drawn on it, and its date. Kept on disk, so a stopped run can go on."""
    kept = list(PHOTO_DIR.glob(f"{site_id}_{year}_*.png"))
    if kept:
        return Image.open(kept[0]).convert("RGB"), kept[0].stem.split("_")[2].replace("none", "")
    x0, y0, x1, y1 = outline.bounds
    cx, cy, half = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2 + MARGIN_M
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(cx, cy)
    img = Image.new("RGB", (PX, PX))
    items = [f for f in naip.items_at(lon, lat) if f["properties"]["datetime"].startswith(str(year))]
    date = items[-1]["properties"]["datetime"][:10] if items else ""
    arr = naip.read_mosaic(lon, lat, year, half, PX) if date else None
    if arr is not None:
        img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    for poly in getattr(foot, "geoms", [foot]):
        d.line([((x - cx + half) / (2 * half) * PX, (cy + half - y) / (2 * half) * PX)
                for x, y in poly.exterior.coords], fill=(255, 0, 255), width=1)
    d.rectangle([0, 0, 250, 16], fill=(0, 0, 0))
    d.text((4, 2), f"{site_id}  {date or f'{year}: no photo'}  {2 * half:.0f} m", fill=(255, 255, 0))
    img.save(PHOTO_DIR / f"{site_id}_{year}_{date or 'none'}.png")
    return img, date


def photos() -> None:
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    sites = footprints()
    jobs = [(i, y) for i in sites for y in YEARS]
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(jobs, ex.map(lambda j: _panel(j[0], *sites[j[0]], j[1]), jobs), strict=True))
    for i in sites:
        strip = Image.new("RGB", (PX * len(YEARS), PX))
        for k, y in enumerate(YEARS):
            strip.paste(got[i, y][0], (k * PX, 0))
        strip.save(PHOTO_DIR / f"{i}.jpg", quality=90)
    with DATES.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["site_id", "year", "date"])
        w.writerows([i, y, got[i, y][1]] for i, y in jobs)
    print(len(sites), "sites; without a photo:", [j for j in jobs if not got[j][1]])


def bracket(marks: list[tuple[str, str]]) -> dict:
    """(date, state) pairs -> the bracket. `scored` says why a site is left out when it is."""
    seq = sorted((d, s) for d, s in marks if d and s != "unreadable")
    if not seq or seq[-1][1] != "cleared":
        return {"after": "", "by": "", "scored": "no: not cleared by 2025"}
    k = len(seq) - 1
    while k > 0 and seq[k - 1][1] == "cleared":
        k -= 1
    if k == 0:
        return {"after": "", "by": seq[0][0], "scored": "no: cleared before the first photo"}
    after, by = seq[k - 1][0], seq[k][0]
    return {"after": after, "by": by, "scored": "yes" if by[:7] > WINDOW[0] else "no: ends before 2017-02"}


def months(after: str, by: str) -> list[str]:
    """Every month with a day in (after, by]."""
    first = pd.Timestamp(after) + pd.Timedelta(days=1)
    return pd.period_range(first, pd.Timestamp(by), freq="M").strftime("%Y-%m").tolist()


def miss(month: str, inside: list[str]) -> int:
    """Months from the predicted month to the nearest bracket month; 0 inside."""
    m, a, b = (pd.Period(x, "M").ordinal for x in (month, inside[0], inside[-1]))
    return max(a - m, m - b, 0)


def null_hit_rate(inside: list[str]) -> float:
    """The chance that a month drawn uniformly from the pinned window falls in the bracket."""
    window = pd.period_range(*WINDOW, freq="M").strftime("%Y-%m")
    return len(set(inside) & set(window)) / len(window)


def build(marks: Path = MARKS, dates: Path = DATES, out: Path = BRACKETS, lots_undisturbed: bool = False) -> list[dict]:
    """The bracket table. With `lots_undisturbed`, the marks in LOT_MARKS are read the other way."""
    with dates.open(newline="") as fh:
        when = {(r["site_id"], r["year"]): r["date"] for r in csv.DictReader(fh)}
    by_site: dict[str, list[tuple[str, str]]] = {}
    with marks.open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["state"] not in STATES:
                raise ValueError(f"unknown state: {r}")
            key = (r["site_id"], r["year"])
            state = "undisturbed" if lots_undisturbed and key in LOT_MARKS else r["state"]
            by_site.setdefault(r["site_id"], []).append((when[key], state))
    rows = [{"site_id": i, **bracket(m)} for i, m in by_site.items()]
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, ["site_id", "after", "by", "scored"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    if sys.argv[1:] == ["photos"]:
        photos()
    elif sys.argv[1:] == ["build"]:
        build(out=BRACKETS_LOTS, lots_undisturbed=True)
        print(json.dumps(build(), indent=1))
    else:
        print(__doc__)
