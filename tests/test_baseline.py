"""Unit tests for the rule baseline, on synthetic series only (no satellite data)."""

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from dcfa import baseline as b

T = (0.35, 0.05, 0.12)  # t1 NDVI, t2 BSI, t3 brightness


def ix(ndvi, bsi, bright):
    a = lambda v: np.asarray([v], dtype=float)
    return {"ndvi": a(ndvi), "bsi": a(bsi), "bright": a(bright)}


VEG = (0.7, -0.2, 0.05)
BARE = (0.1, 0.2, 0.10)
ROOF = (0.1, -0.05, 0.20)


def series(*months):
    return ix(*zip(*months, strict=True))


def test_clearing_then_roof_is_dc():
    s = series(VEG, VEG, BARE, BARE, BARE, ROOF, ROOF, ROOF)
    clear, roof = b.detect(s, *T)
    assert clear[0] == 2 and roof[0] == 5
    assert b.predict(s, *T)[0]


def test_one_month_dip_does_not_trigger():
    s = series(VEG, BARE, VEG, VEG, ROOF, ROOF)
    clear, roof = b.detect(s, *T)
    assert clear[0] == -1 and roof[0] == -1


def test_roof_before_clearing_is_not_dc():
    s = series(ROOF, ROOF, ROOF, VEG, VEG)
    assert not b.predict(s, *T)[0]


def test_roof_must_follow_clearing():
    s = series(ROOF, ROOF, VEG, BARE, BARE, VEG)
    clear, roof = b.detect(s, *T)
    assert clear[0] == 3 and roof[0] == -1


def test_clearing_in_first_month_counts():
    s = series(BARE, BARE, ROOF, ROOF)
    clear, roof = b.detect(s, *T)
    assert clear[0] == 0 and roof[0] == 2


def test_one_month_roof_does_not_count():
    s = series(BARE, BARE, ROOF, BARE)
    assert not b.predict(s, *T)[0]


def test_fill_interior_linear_and_edges_nearest():
    months = ["2017-01", "2017-02", "2017-03", "2017-04", "2017-05"]
    rows = []
    for m, v, n in [("2017-02", 0.1, 5), ("2017-03", 0.5, 0), ("2017-04", 0.3, 5)]:
        rows.append({"site_id": "R0001", "month": m, "n_clear": n,
                     **{band: v for band in b.BANDS}})
    c = b.band_cube(pd.DataFrame(rows), ["R0001"], months)
    np.testing.assert_allclose(c["B04"][0], [0.1, 0.1, 0.2, 0.3, 0.3])


def test_bsi_formula():
    c = {k: np.array([[v]]) for k, v in
         {"B02": 0.1, "B03": 0.1, "B04": 0.2, "B08": 0.3, "B11": 0.4, "B12": 0.3}.items()}
    out = b.indices(c)
    assert out["bsi"][0, 0] == pytest.approx((0.6 - 0.4) / 1.0)
    assert out["ndvi"][0, 0] == pytest.approx(0.1 / 0.5)
    assert out["bright"][0, 0] == pytest.approx(0.4 / 3)


def test_grid_order_and_tie_break():
    pts = b.grid()
    assert len(pts) == 7 * 7 * 7
    assert pts[0] == (0.20, -0.10, 0.08) and pts[1] == (0.20, -0.10, 0.10)
    assert pts[7] == (0.20, -0.05, 0.08) and pts[49] == (0.25, -0.10, 0.08)
    assert b.best([0.1, 0.5, 0.5, 0.2]) == 1


def test_f1():
    y = np.array([True, True, False, False])
    assert b.f1(np.array([True, False, True, False]), y) == pytest.approx(0.5)
    assert b.f1(np.zeros(4, bool), y) == 0.0


def test_rejects_test_ids():
    g = gpd.GeoDataFrame({"site_id": ["R0001", "T0001"]},
                         geometry=[Point(-77.5, 39.0), Point(-77.5, 39.0)], crs="EPSG:4326")
    with pytest.raises(ValueError, match="non-training"):
        b.check_train_only(g)
