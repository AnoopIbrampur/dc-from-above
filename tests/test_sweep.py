from shapely.geometry import box

from dcfa import sweep


def test_cell_box_adds_margin():
    cx, cy, half = sweep.cell_box(box(266000, 4304000, 267000, 4305000))
    assert (cx, cy) == (266500, 4304500)
    assert half == 500 + sweep.MARGIN_M


def test_pixel_to_utm_corners_and_centre():
    cx, cy, half = 266500.0, 4304500.0, 650.0
    assert sweep.pixel_to_utm(cx, cy, half, 0, 0) == (cx - half, cy + half)
    assert sweep.pixel_to_utm(cx, cy, half, sweep.IMG_PX, sweep.IMG_PX) == (cx + half, cy - half)
    assert sweep.pixel_to_utm(cx, cy, half, sweep.IMG_PX / 2, sweep.IMG_PX / 2) == (cx, cy)
