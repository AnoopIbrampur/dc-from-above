from dcfa.msbuildings import quadkey, tiles_for_bbox


def test_quadkey_matches_bing_tiling():
    assert quadkey(-77.487, 39.043, 9) == "032010023"  # Ashburn, checked against the store


def test_tiles_drop_leading_zero_and_cover_box():
    tiles = tiles_for_bbox((39.0, -77.5, 39.1, -77.4))
    assert tiles == ["32010023"]
