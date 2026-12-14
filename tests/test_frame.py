import geopandas as gpd
from shapely.geometry import box

from dcfa import geo
from dcfa.frame import merge_sites, sweep_cells


def _b(x, y, source="microsoft"):
    return {"source": source, "area_m2": 10_000.0, "deq_point": None,
            "geometry": box(x, y, x + 100, y + 100)}


def test_merge_sites_single_linkage():
    rows = [_b(0, 0), _b(150, 0), _b(300, 0), _b(1000, 0, "county_fairfax")]
    g = gpd.GeoDataFrame(rows, crs=geo.UTM).to_crs(geo.WGS84)
    sites = merge_sites(g, gap_m=100)
    # gaps of 50 m chain the first three; the fourth is 600 m away
    assert sorted(sites.n_features) == [1, 3]


def test_sweep_cells_are_seeded_and_inside():
    split = gpd.GeoDataFrame(
        {"role": ["train", "buffer", "test"]},
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1), box(300_000, 4_300_000, 320_000, 4_320_000)],
        crs=geo.UTM).to_crs(geo.WGS84)
    a, n = sweep_cells(split, n=10, cell=1000)
    b, _ = sweep_cells(split, n=10, cell=1000)
    assert list(a.cell_id) == list(b.cell_id) and len(a) == 10
    assert 380 <= n <= 420  # about 20 x 20 cells
