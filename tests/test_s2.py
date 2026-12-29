import math

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

from dcfa import s2


def test_indices_on_known_values():
    d = s2.indices(pd.DataFrame([{"B02": 0.1, "B03": 0.1, "B04": 0.1, "B08": 0.3,
                                  "B11": 0.2, "B12": 0.1}]))
    assert math.isclose(d.ndvi[0], 0.5)
    assert math.isclose(d.ndbi[0], -0.2)
    assert math.isclose(d.bsi[0], -0.1 / 0.7)
    assert math.isclose(d.bright[0], 0.1)


def test_offset_by_processing_baseline():
    assert s2._offset({"properties": {"s2:processing_baseline": "05.10"}}) == 1000
    assert s2._offset({"properties": {"s2:processing_baseline": "02.12"}}) == 0


def test_months_are_complete_only():
    from datetime import date
    m = s2.months("2017-01", date(2017, 4, 1))
    assert m == ["2017-01", "2017-02", "2017-03"]


@pytest.mark.parametrize("res", [10, 20])
def test_the_local_copy_reads_exactly_like_the_file(tmp_path, res):
    """Boxes inside one block, across blocks, at the image edge and partly outside give the same pixels."""
    n = 1100
    data = np.random.default_rng(res).integers(1, 9000, (n, n)).astype("uint16")
    path, tr = tmp_path / "band.tif", from_origin(300_000, 4_300_000, res, res)
    with rasterio.open(path, "w", driver="GTiff", width=n, height=n, count=1, dtype="uint16", crs="EPSG:32618",
                       transform=tr, tiled=True, blockxsize=256, blockysize=256, compress="deflate") as f:
        f.write(data, 1)
    e = 300_000 + n * res
    boxes = [(300_410, 4_299_010, 300_630, 4_299_250), (302_500, 4_297_300, 302_710, 4_297_570),
             (e - 130, 4_299_000, e, 4_299_110), (299_950, 4_299_900, 300_090, 4_300_040), (300_010, 4_298_010, 300_020, 4_298_020)]
    mem = s2.local_copy(str(path), boxes)
    with rasterio.open(path) as a, mem.open() as b:
        assert 0 < len(s2.needed_blocks(a, boxes)) < 25
        for x0, y0, x1, y1 in boxes:
            shape = (round((y1 - y0) / 10), round((x1 - x0) / 10))
            got = [f.read(1, window=from_bounds(x0, y0, x1, y1, f.transform), out_shape=shape, boundless=True,
                          fill_value=0) for f in (a, b)]
            assert np.array_equal(*got) and got[0].any()
