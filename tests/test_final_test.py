"""The test runner is locked until approval, and its scores match hand sums and the frozen Loudoun numbers."""

import json
import math

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point, box

from dcfa import baseline, brackets, final_report, final_test, geo, model, s2_series


def test_nothing_runs_before_amendment_5_is_adopted():
    with pytest.raises(SystemExit):
        final_test.require_adopted("## Amendments\n### Amendment 4 (adopted 2026-12-29)")
    final_test.require_adopted("### Amendment 5 (adopted 2027-01-01)")


def test_test_sites_are_refused_without_the_flag(tmp_path):
    with pytest.raises(ValueError, match="non-training"):
        final_test.apply(final_test.chip_sites(), "test", tmp_path / "e.npz")


def test_points_become_60_m_discs_and_chips_keep_the_point():
    sites = final_test.chip_sites()
    assert len(sites) == 437 and sites.site_id.is_unique
    points = sites[sites.geometry.geom_type == "Point"]
    assert sorted(points.site_id) == ["T0019", "T0020"]
    s2 = final_test.s2_sites(sites).to_crs(geo.UTM).set_index("site_id")
    assert (s2.geometry.geom_type != "Point").all()
    for i in points.site_id:
        assert s2.area[i] == pytest.approx(math.pi * 60**2, rel=0.01)
        there = points.set_index("site_id").to_crs(geo.UTM).geometry[i]
        assert s2.geometry[i].centroid.distance(there) < 0.1
    other = sites[sites.geometry.geom_type != "Point"].to_crs(geo.UTM).set_index("site_id")
    assert (s2.area[other.index] - other.area).abs().max() < 1


def test_the_weight_is_the_exact_one():
    assert final_test.sweep_weight() == 2007 / 40
    v2 = final_test.load_labels("v2")
    assert len(v2) == 437 and (v2.label == "dc").sum() == 23
    assert v2[v2.stratum == "sweep"].site_id.tolist() == ["S0001"]


def test_weighted_scores_by_hand():
    y = np.array([True, True, False, False, True])
    m = np.array([True, False, True, False, True])
    w = np.array([1, 1, 1, 1, 10.0])
    s = np.array(["frame"] * 4 + ["sweep"])
    r = final_test.compare(y, {"model": m, "baseline": ~m}, w, s)
    assert r["model"]["precision"]["value"] == round(11 / 12, 4)
    assert r["model"]["recall"]["value"] == round(11 / 12, 4)
    assert r["model"]["sites"] == {"tp": 2, "fp": 1, "fn": 1}
    assert r["baseline"]["f1"]["value"] == round(2 / (2 + 1 + 11), 4)
    assert r["dc_weight"] == 12


def test_the_bootstrap_keeps_each_stratum_whole():
    s = np.array(["frame"] * 6 + ["sweep"])
    d = final_test.resample_counts(s, n=50)
    assert (d[:, :6].sum(axis=1) == 6).all() and (d[:, 6] == 1).all()
    assert (final_test.resample_counts(s, n=50) == d).all()


def test_the_frozen_loudoun_scores_come_back_out():
    t = pd.read_csv(model.OUT_DIR / "train_predictions.csv")
    r = final_test.compare(t.dc.to_numpy(), {"model": t.nested_pred_dc.to_numpy(), "baseline": t.baseline_oof_pred_dc.to_numpy()},
                           np.ones(len(t)), np.full(len(t), "frame"))
    assert round(r["model"]["f1"]["value"], 3) == 0.864 and r["baseline"]["f1"]["value"] == 0.6845
    assert r["model"]["sites"] == {"tp": 70, "fp": 13, "fn": 9}
    assert r["model_minus_baseline_f1"]["ci95"] == pytest.approx([0.10, 0.26], abs=0.02)
    assert r["model_beats_baseline"] is True


def test_equal_methods_do_not_beat_each_other():
    y = np.array([True, False] * 10)
    p = np.array([True, True] * 10)
    r = final_test.compare(y, {"model": p, "baseline": p}, np.ones(20), np.full(20, "frame"))
    assert r["model_beats_baseline"] is False


def test_three_class_table_with_the_empty_warehouse_column():
    lab = np.array(["dc", "warehouse", "other", "other"])
    r = final_test.three_class(lab, np.array([True, True, False, False]), np.ones(4))
    assert r["matrix"]["warehouse"] == {"dc": 1, "warehouse": 0, "other": 0}
    assert r["per_class"]["warehouse"] == {"precision": 0, "recall": 0, "f1": 0}
    assert r["macro_f1"] == round((2 / 3 + 0 + 1) / 3, 4)


def test_timing_by_hand():
    rows = [{"site_id": "A", "after": "2018-07-10", "by": "2018-10-01"}, {"site_id": "B", "after": "2018-07-10", "by": "2018-10-01"},
            {"site_id": "C", "after": "2018-07-10", "by": "2018-10-01"}]
    r = final_test.timing(rows, {"A": "2018-08", "B": "2019-02", "C": ""})
    assert (r["hits"], r["hit_rate"], r["coverage"]) == (1, round(1 / 3, 4), round(2 / 3, 4))
    assert (r["miss_months_median"], r["null_hit_rate"], r["median_bracket_months"]) == (2, round(4 / 119, 4), 4)


def test_the_run_is_saved_once_and_cannot_be_edited(tmp_path, monkeypatch):
    monkeypatch.setattr(brackets, "BRACKETS", model.OUT_DIR / "freeze.json")  # any file with a hash
    pred = pd.DataFrame({"site_id": ["A"], "chip_year": [2025]})
    final_test.save_once(pred, tmp_path)
    assert final_test.load_predictions(tmp_path).site_id.tolist() == ["A"]
    with pytest.raises(SystemExit):
        final_test.save_once(pred, tmp_path)
    (tmp_path / "predictions.csv").write_text("site_id,chip_year\nB,2025\n")
    with pytest.raises(SystemExit):
        final_test.load_predictions(tmp_path)


def test_every_registered_score_comes_out_on_made_up_calls():
    """All label versions and cuts run on the real label files with made-up calls, never with real outputs."""
    labels = {v: final_test.load_labels(v) for v in ("v2", "v1")}
    ids = labels["v2"].site_id
    made_up = np.random.default_rng(0).random(len(ids))
    pred = pd.DataFrame({"site_id": ids, "model_dc": made_up > 0.9, "baseline_dc": made_up > 0.6,
                         "model_month": np.where(made_up > 0.9, "2020-05", ""), "baseline_month": np.where(made_up > 0.6, "2017-03", ""),
                         "probe_cooling_rows_score": made_up})
    rows = [{"site_id": "T0004", "after": "2018-07-10", "by": "2021-06-01", "scored": "yes"},
            {"site_id": "T0015", "after": "", "by": "2016-06-01", "scored": "no: cleared before the first photo"}]
    out = final_test.score(pred, labels, rows, {"cooling_rows": 0.2}, final_test.with_auditor_classes(labels["v2"]), rows * 2)
    assert out["left_out_cant_tell"] == {"v2": 2, "v1": 3}
    assert (out["v2|all|weighted"]["n_sites"], out["v2|all|weighted"]["n_dc"]) == (435, 23)
    assert out["v2|all|weighted"]["dc_weight"] == 72.175
    assert (out["v2|all|frame_only"]["n_dc"], out["v1|all|frame_only"]["n_dc"]) == (22, 23)
    assert (out["v2|high_confidence|frame_only"]["n_dc"], out["v1|high_confidence|frame_only"]["n_dc"]) == (15, 16)
    assert out["v2|campus_once|weighted"]["n_sites"] == 434 and out["v1|campus_once|frame_only"]["n_dc"] == 22
    a, b = (out["three_class"][f"{k}|model|frame_only"]["matrix"] for k in ("version_2", "auditor_classes"))
    assert sum(b["warehouse"].values()) - sum(a["warehouse"].values()) == 35 - 3
    assert out["construction_start"]["model|all"]["sites"] == 1 and len(out["brackets_not_scored"]) == 1
    assert out["construction_start_lots_undisturbed"]["baseline|all"]["sites"] == 2
    text = final_report.report(json.loads(json.dumps(out)))
    assert text.count("| Model |") == 2 * 2 * 3 + 2 * 3 and "nan" not in text.lower()


def test_a_failed_download_leaves_no_month_behind_and_stops_the_run(tmp_path, monkeypatch):
    def broken(month, sites):
        raise OSError("read failed")

    monkeypatch.setattr(s2_series, "OUT_ROOT", tmp_path)
    monkeypatch.setattr(s2_series, "month_table", broken)
    monkeypatch.setattr(s2_series.time, "sleep", lambda s: None)
    sites = gpd.GeoDataFrame({"site_id": ["P"]}, geometry=[Point(-77.5, 38.8)], crs=geo.WGS84)
    sites.to_file(tmp_path / "s.geojson", driver="GeoJSON")
    s2_series.run(tmp_path / "s.geojson", "t", ["2020-01"])
    assert list((tmp_path / "t").iterdir()) == []
    with pytest.raises(ValueError, match="month files missing"):
        final_test.apply(sites, "t", tmp_path / "e.npz", allow_test=True)


def test_a_made_up_area_split_is_not_needed_for_polygons():
    g = gpd.GeoDataFrame({"site_id": ["P", "Q"]}, geometry=[Point(300000, 4300000), box(300000, 4300000, 300200, 4300100)], crs=geo.UTM)
    out = final_test.s2_sites(g.to_crs(geo.WGS84)).to_crs(geo.UTM)
    assert out.area.round(-2).tolist() == [11300, 20000]
    assert baseline.WINDOW == brackets.WINDOW
