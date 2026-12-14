"""Training negatives (PREREGISTRATION §4): look-alikes from Loudoun's structures layer.

The layer has no warehouse code, only COM_LIGHT_IND_FLEX and COM_HEAVY_IND, which mix
warehouses, flex offices, plants and some data centers. So a seeded random sample from the
train area is labeled by hand on NAIP 2025 under §3.3, and only the hand label is used.
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd

from dcfa import geo, prereg
from dcfa.review import review_chip

GT = geo.ROOT / "data" / "ground_truth"
SAMPLE_N = 40
CHIP_HALF_M = 150


def draw_sample(n: int = SAMPLE_N) -> gpd.GeoDataFrame:
    s = gpd.read_file(GT / "loudoun_structures.geojson")
    pool = s[s.LU_USE.isin(["COM_LIGHT_IND_FLEX", "COM_HEAVY_IND"]) & (s.role == "train")]
    sample = pool.sample(n=min(n, len(pool)), random_state=prereg.SEED)
    return sample.sort_values("structure_id").reset_index(drop=True)


def main() -> None:
    sample = draw_sample()
    out = sample.assign(lon=sample.geometry.x.round(6), lat=sample.geometry.y.round(6))
    out[["structure_id", "LU_USE", "LU_NON_RES_SQ_FT", "lon", "lat"]].to_csv(
        GT / "negatives_sample.csv", index=False)
    for _, r in out.iterrows():
        review_chip(r.lon, r.lat, 2025, f"neg_{r.structure_id}", half_m=CHIP_HALF_M,
                    radius_m=40)
    print(pd.Series(out.LU_USE).value_counts().to_string())


if __name__ == "__main__":
    main()
