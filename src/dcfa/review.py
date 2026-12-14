"""Review chips for the photo check: NAIP with the point marked and a radius circle drawn."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from dcfa import geo, naip

REVIEW_DIR = geo.ROOT / "data" / "cache" / "review"


def review_chip(lon: float, lat: float, year: int, tag: str, half_m: float = 250,
                radius_m: float = 150, size: int = 700) -> Path | None:
    src = naip.chip(lon, lat, year, half_m=half_m, tag=tag)
    if src is None:
        return None
    img = Image.open(src).convert("RGB").resize((size, size))
    d = ImageDraw.Draw(img)
    c, r = size / 2, radius_m / (2 * half_m) * size
    d.ellipse([c - r, c - r, c + r, c + r], outline=(255, 0, 255), width=3)
    d.line([c - 12, c, c + 12, c], fill=(255, 0, 255), width=3)
    d.line([c, c - 12, c, c + 12], fill=(255, 0, 255), width=3)
    d.text((8, 8), f"{tag} NAIP {year}  {int(2 * half_m)} m", fill=(255, 255, 0))
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = REVIEW_DIR / f"{tag}_{year}.png"
    img.save(out)
    return out
