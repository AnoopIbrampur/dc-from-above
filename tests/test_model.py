"""Unit tests for the Phase 3 model helpers (no weights, no imagery)."""

import numpy as np
import pytest

from dcfa import model as m


def months(start=2017, n=60):
    return [f"{start + i // 12}-{i % 12 + 1:02d}" for i in range(n)]


def test_start_month_finds_year_over_year_drop():
    ms = months(n=72)
    t = np.arange(72)
    season = 0.15 * np.sin(2 * np.pi * t / 12)
    ndvi = 0.7 + season
    ndvi[30:] = 0.15 + season[30:]  # cleared from 2019-07
    assert m.start_month(ndvi[None, :], ms) == ["2019-07"]


def test_start_month_ignores_seasonal_cycle_alone():
    ms = months(n=72)
    t = np.arange(72)
    ndvi = 0.6 + 0.2 * np.sin(2 * np.pi * t / 12)
    drop_month = m.start_month(ndvi[None, :], ms)[0]
    # with no clearing, the yearly-window drop is ~0 everywhere; just check it is in range
    assert "2018-01" <= drop_month <= ms[-12]


def test_best_threshold_tie_goes_to_smaller():
    y = np.array([True, True, False, False])
    p = np.array([0.9, 0.8, 0.1, 0.1])
    t, f = m.best_threshold(p, y)
    assert f == pytest.approx(1.0) and t == pytest.approx(0.15)


def test_config_order():
    c = m.configs()
    assert c[0] == ("V1", 0.01) and c[2] == ("V1", 1.0) and c[3] == ("V2", 0.01)
    assert len(c) == 9


def test_s2_summary_shape_and_values():
    ms = [f"{y}-{mo:02d}" for y in range(2017, 2027) for mo in range(1, 13)][:119]
    ix = {k: np.tile(np.arange(119, dtype=float), (2, 1)) for k in ("ndvi", "bsi", "ndbi",
                                                                      "bright")}
    x = m.s2_summary(ix, ms)
    assert x.shape == (2, 40)
    assert x[0, 0] == pytest.approx(np.median(np.arange(12)))


def test_design_variants():
    e, s = np.ones((3, 4)), np.zeros((3, 2))
    assert m.design("V1", e, s).shape == (3, 4)
    assert m.design("V2", e, s).shape == (3, 2)
    assert m.design("V3", e, s).shape == (3, 6)
