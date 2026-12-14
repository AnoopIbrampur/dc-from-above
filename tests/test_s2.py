import math

import pandas as pd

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
