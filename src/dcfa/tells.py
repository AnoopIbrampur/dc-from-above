"""Hand-marked tells on Loudoun training sites (Amendment 3 §6).

Each training site is shown on NAIP 2025 over its full extent plus a 40 m margin, at up to
1,000 px (about 0.3-1 m/px), outline drawn, with no model, baseline or Sentinel-2 output.
The labeler marks which tells are present (0/1) in data/labels/train_tells.csv:

    cooling_rows    rows of identical rooftop or ground-level cooling units
    generator_yard  rows of generator enclosures / a fenced generator yard
    substation      an electrical substation on or touching the site
    docks           loading docks or a truck court (evidence against a data center)
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
from PIL import Image, ImageDraw
from pyproj import Transformer

from dcfa import geo, naip

TELLS = ("cooling_rows", "generator_yard", "substation", "docks")
CHIP_DIR = geo.ROOT / "data" / "cache" / "tell_chips"
LABELS = geo.ROOT / "data" / "labels" / "train_tells.csv"
MARGIN_M = 40
MIN_HALF_M = 100
MAX_PX = 1000


def render(site_id: str, geom_wgs) -> Path | None:
    out = CHIP_DIR / f"{site_id}.png"
    if out.exists():
        return out
    g = gpd.GeoSeries([geom_wgs], crs=geo.WGS84).to_crs(geo.UTM).iloc[0]
    x0, y0, x1, y1 = g.bounds
    half = max(MIN_HALF_M, max(x1 - x0, y1 - y0) / 2 + MARGIN_M)
    c = g.envelope.centroid
    lon, lat = Transformer.from_crs(geo.UTM, geo.WGS84, always_xy=True).transform(c.x, c.y)
    arr = naip.read_mosaic(lon, lat, 2025, half)
    if arr is None:
        return None
    img = Image.fromarray(arr)
    px = min(MAX_PX, img.size[0])
    img = img.resize((px, px))
    d = ImageDraw.Draw(img)
    shapes = [g] if g.geom_type == "Polygon" else (
        list(g.geoms) if g.geom_type == "MultiPolygon" else [g.buffer(30)])
    for s in shapes:
        d.line([((x - (c.x - half)) / (2 * half) * px, ((c.y + half) - y) / (2 * half) * px)
                for x, y in s.exterior.coords], fill=(255, 0, 255), width=2)
    d.rectangle([0, 0, 330, 18], fill=(0, 0, 0))
    d.text((4, 3), f"{site_id}  {int(2 * half)} m across  NAIP 2025", fill=(255, 255, 0))
    CHIP_DIR.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    from dcfa import baseline

    sites = baseline.load_sites().sample(frac=1, random_state=0)  # shuffle: no label order
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda r: render(*r), zip(sites.site_id, sites.geometry,
                                                    strict=True)))
    print(sum(p is not None for p in got), "of", len(got))
    (CHIP_DIR / "order.txt").write_text("\n".join(sites.site_id) + "\n")
