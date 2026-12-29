"""Photos for the blind audit (Amendment 4). Nothing on them names the site or its label.

Three views per site, saved under data/cache/audit_views:
- close: NAIP 2025 near native resolution, at most 400 m across (from the first packet where it exists);
- whole: NAIP 2025 over the whole site and its surroundings, at about 0.6 m per pixel;
- before: NAIP 2023, for context, made only when the auditor asks for it.
"""

from __future__ import annotations

import csv
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry import Point

from dcfa import audit, geo, labeling, naip, prereg

VIEW_DIR = geo.ROOT / "data" / "cache" / "audit_views"
SWEEP = geo.ROOT / "data" / "labels" / "sweep_objects_matched.csv"
SWEEP_DC = geo.ROOT / "data" / "labels" / "sweep_dc_sites.geojson"
VIEWS = ("close", "whole", "before")
POINT_RADIUS_M = prereg.DEQ_RADIUS_M  # buildings this close to a point site count as the site
OBJECT_RADIUS_M = 60                  # swept objects have a centre but no outline
WHOLE_MIN_HALF_M = 200
WHOLE_MARGIN_M = 80
M_PER_PX = 0.6


def swept_out_of_frame() -> list[dict]:
    """Swept objects outside the frame that the packet's rule covers, with IDs S0001, S0002, ..."""
    with SWEEP.open(newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["in_frame"] == "False"
                and (r["label"] in ("dc", "cant_tell") or r["confidence"] == "low")]
    rows.sort(key=lambda r: (r["label"] != "dc", r["cell_id"], int(r["obj"])))
    return [{**r, "site_id": f"S{i:04d}"} for i, r in enumerate(rows, 1)]


def unaudited_warehouses() -> list[dict]:
    """High-confidence warehouses the packet left out. The repeat labels found a miss there (SELF_RELABEL.md)."""
    with audit.AUDIT_CSV.open(newline="") as fh:
        packet = {r["site_id"] for r in csv.DictReader(fh)}
    with audit.LABELS.open(newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["label"] == "warehouse" and r["site_id"] not in packet]


def sites() -> list[dict]:
    """Every site to audit: id, group, first label, note, outline in UTM, and how the outline is drawn."""
    frame = gpd.read_file(audit.FRAME).to_crs(geo.UTM).set_index("site_id")
    out = []
    with audit.AUDIT_CSV.open(newline="") as fh:
        rows = [{**r, "group": r["why"]} for r in csv.DictReader(fh)]
    rows += [{**r, "group": "warehouse"} for r in unaudited_warehouses()]
    for r in rows:
        g = frame.loc[r["site_id"], "geometry"]
        point = g.geom_type == "Point"
        out.append({**r, "kind": "point" if point else "outline", "geom": g.buffer(POINT_RADIUS_M) if point else g})
    drawn = gpd.read_file(SWEEP_DC).to_crs(geo.UTM).set_index("site_id").geometry
    for r in swept_out_of_frame():
        known = r["site_id"] in drawn.index
        g = drawn[r["site_id"]] if known else Point(float(r["x_utm"]), float(r["y_utm"])).buffer(OBJECT_RADIUS_M)
        out.append({**r, "group": "swept", "kind": "outline" if known else "object", "geom": g})
    random.Random(prereg.SEED).shuffle(out)
    return out


def path(site_id: str, view: str) -> Path:
    return VIEW_DIR / f"{site_id}_{view}.jpg"


def _draw(img: Image.Image, geom, cx: float, cy: float, half: float, text: str) -> Image.Image:
    px = img.size[0]
    d = ImageDraw.Draw(img)
    d.line([((x - (cx - half)) / (2 * half) * px, ((cy + half) - y) / (2 * half) * px)
            for x, y in geom.exterior.coords], fill=(255, 0, 255), width=2)
    return _caption(img, text)


def _caption(img: Image.Image, text: str) -> Image.Image:
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 360, 18], fill=(0, 0, 0))
    d.text((4, 3), text, fill=(255, 255, 0))
    return img


def _fetch(geom, half: float, year: int, px: int | None) -> tuple[np.ndarray | None, float, float]:
    c = geom.centroid
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(c.x, c.y)
    return naip.read_mosaic(lon, lat, year, half, px), c.x, c.y


def render(site: dict, view: str) -> Path | None:
    """One view, made if it is missing. Reuses photos already on disk; each new one is about 4 MB."""
    out = path(site["site_id"], view)
    if out.exists():
        return out
    g, sid = site["geom"], site["site_id"]
    x0, y0, x1, y1 = g.bounds
    span = max(x1 - x0, y1 - y0)
    year = 2023 if view == "before" else 2025
    half = (min(audit.MAX_SPAN_M / 2, span / 2 + 40) if view == "close"
            else max(WHOLE_MIN_HALF_M, span / 2 + WHOLE_MARGIN_M))
    old = None
    if site["kind"] == "outline" and view == "close":
        old = audit.OUT / f"{sid}.jpg"
    elif site["kind"] == "outline" and view == "whole" and span <= audit.MAX_SPAN_M - 80:
        old = labeling.CHIP_DIR / f"{sid}_2025.png"
        half = labeling.site_half_m(g) if old.exists() else half
    if old is not None and old.exists():
        img = _caption(Image.open(old).convert("RGB"), f"{year}, {int(2 * half)} m across")
    else:
        px = None if view == "close" else round(2 * half / M_PER_PX)
        arr, cx, cy = _fetch(g, half, year, px)
        if arr is None:
            return None
        img = _draw(Image.fromarray(arr).resize((max(1000, px or 0),) * 2), g, cx, cy, half,
                    f"{year}, {int(2 * half)} m across")
    VIEW_DIR.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=85)
    return out


def render_all(workers: int = 4) -> list[tuple[str, str]]:
    """The two 2025 views of every site. The 2023 view is made when the auditor asks for it."""
    todo = [(s, v) for s in sites() for v in ("close", "whole")]
    with ThreadPoolExecutor(workers) as ex:
        done = list(ex.map(lambda sv: render(*sv), todo))
    return [(s["site_id"], v) for (s, v), p in zip(todo, done, strict=True) if p is None]


if __name__ == "__main__":
    print("views missing:", render_all() or "none")
