import geopandas as gpd
from shapely.geometry import Point, box

from dcfa import geo


def _toy_counties():
    # Two 20 km squares side by side in UTM metres: Loudoun on the left, a test county right.
    g = gpd.GeoDataFrame(
        {"GEOID": ["51107", "51059"], "NAME": ["Loudoun", "Fairfax"]},
        geometry=[box(300_000, 4_300_000, 320_000, 4_320_000),
                  box(320_000, 4_300_000, 340_000, 4_320_000)],
        crs=geo.UTM,
    )
    return g.to_crs(geo.WGS84)


def test_split_buffer_is_2km_strip_of_loudoun():
    split = geo.build_split(_toy_counties()).set_index("role")
    assert abs(split.loc["buffer", "area_km2"] - 40.0) < 0.5  # 2 km x 20 km
    assert abs(split.loc["train", "area_km2"] - 360.0) < 0.5
    utm = split.to_crs(geo.UTM)
    assert utm.loc["train"].geometry.intersection(utm.loc["test"].geometry).area < 1


def test_assign_role():
    split = geo.build_split(_toy_counties())
    pts = gpd.GeoDataFrame(
        geometry=[Point(305_000, 4_310_000), Point(319_000, 4_310_000),
                  Point(330_000, 4_310_000), Point(400_000, 4_310_000)],
        crs=geo.UTM,
    )
    assert geo.assign_role(pts, split) == ["train", "buffer", "test", "outside"]
