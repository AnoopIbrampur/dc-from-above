"""Checks on the hand-label files, so a malformed row fails CI."""

import csv
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEST_LABELS = ROOT / "data/labels/test_sites.csv"
FRAME = ROOT / "data/test_frame/frame_sites.geojson"

HEADER = ["site_id", "label", "status", "confidence", "tells", "note"]
LABELS = {"dc", "warehouse", "other", "cant_tell"}
STATUSES = {"built", "under_construction"}
CONFIDENCE = {"high", "low"}


def _rows():
    with TEST_LABELS.open(newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        return header, list(reader)


@pytest.mark.skipif(not TEST_LABELS.exists(), reason="no test labels yet")
def test_label_rows_are_well_formed():
    header, rows = _rows()
    assert header == HEADER
    for row in rows:
        assert len(row) == len(HEADER), row
        _site, label, status, conf, tells, _ = row
        assert label in LABELS, row
        assert status in STATUSES, row
        assert conf in CONFIDENCE, row
        assert tells.isdigit() and 0 <= int(tells) <= 4, row
        if label == "dc":
            assert int(tells) >= 2, row  # rule 3.3: a DC needs at least two tells


@pytest.mark.skipif(not TEST_LABELS.exists(), reason="no test labels yet")
def test_every_frame_site_labeled_once():
    _, rows = _rows()
    ids = [r[0] for r in rows]
    assert len(ids) == len(set(ids))
    frame = json.loads(FRAME.read_text())
    frame_ids = {f["properties"]["site_id"] for f in frame["features"]}
    assert set(ids) == frame_ids


SWEEP_CELLS = ROOT / "data/labels/sweep_cells_reviewed.csv"
SWEEP_OBJECTS = ROOT / "data/labels/sweep_objects.csv"


@pytest.mark.skipif(not SWEEP_OBJECTS.exists(), reason="no sweep labels yet")
def test_sweep_files_are_consistent():
    with SWEEP_CELLS.open(newline="") as fh:
        cells = list(csv.DictReader(fh))
    with SWEEP_OBJECTS.open(newline="") as fh:
        objs = list(csv.DictReader(fh))
    assert all(len(r) == 3 and None not in r for r in cells)
    assert all(len(r) == 9 and None not in r for r in objs)
    assert len({c["cell_id"] for c in cells}) == len(cells)
    per_cell = {c["cell_id"]: int(c["n_objects"]) for c in cells}
    for cid, n in per_cell.items():
        assert n == sum(o["cell_id"] == cid for o in objs), cid
    for o in objs:
        assert o["label"] in LABELS and o["status"] in STATUSES and o["confidence"] in CONFIDENCE
        assert 0 <= float(o["px"]) <= 1000 and 0 <= float(o["py"]) <= 1000


NEG_V2 = ROOT / "data/labels/train_negatives_v2.csv"
NEG_V2_SAMPLE = ROOT / "data/labels/train_negatives_v2_sample.csv"


@pytest.mark.skipif(not NEG_V2.exists(), reason="no Amendment 2 negatives yet")
def test_amendment2_negatives_match_the_draw():
    with NEG_V2.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    with NEG_V2_SAMPLE.open(newline="") as fh:
        drawn = {r["site_id"] for r in csv.DictReader(fh)}
    assert len(drawn) == 60
    assert {r["site_id"] for r in rows} == drawn and len(rows) == 60
    for r in rows:
        assert None not in r and len(r) == len(HEADER), r
        assert r["label"] in LABELS and r["status"] in STATUSES
        assert r["confidence"] in CONFIDENCE


def test_train_tells_cover_training_sites():
    import csv

    import geopandas as gpd

    from dcfa import tells

    with open(tells.LABELS, newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and list(rows[0]) == ["site_id", *tells.TELLS, "note"]
    for r in rows:
        assert all(r[t] in ("0", "1") for t in tells.TELLS), r
        assert None not in r, f"extra field (comma in note?) in {r['site_id']}"
    sites = gpd.read_file(tells.LABELS.parents[2] / "data" / "train" / "train_sites.geojson")
    keep = set(sites.site_id[sites.label != "cant_tell"])
    assert {r["site_id"] for r in rows} == keep


V2 = ROOT / "data/labels/test_sites_v2.csv"
SWEEP_V2 = ROOT / "data/labels/sweep_objects_v2.csv"
SOURCES = {"both", "auditor", "v1, not audited", "v1, auditor not sure", "v1, after a second look", "v1, auditor differed"}


def test_version_2_passes_the_same_checks():
    v1 = {r[0]: r for r in _rows()[1]}
    with V2.open(newline="") as fh:
        rows = list(csv.reader(fh))
    with SWEEP_V2.open(newline="") as fh:
        swept = list(csv.reader(fh))
    assert rows[0] == swept[0] == [*HEADER, "source"]
    assert [r[0] for r in rows[1:]] == list(v1)
    for _site, label, status, conf, tells, note, source in rows[1:] + swept[1:]:
        assert label in LABELS and status in STATUSES and conf in CONFIDENCE and source in SOURCES
        assert "," not in note and tells.isdigit()
        assert label != "dc" or int(tells) >= 2
    for r in rows[1:]:
        if r[6] not in ("auditor",):
            assert r[1] == v1[r[0]][1], r  # only the auditor's own answer can change a label


def test_version_2_is_what_the_answers_give(tmp_path):
    from dcfa import audit, audit_app, audit_result, audit_views

    out = [tmp_path / n for n in ("v2.csv", "sweep.csv", "summary.json")]
    audit_result.write(audit_views.sites(), json.loads(audit_app.ANSWERS.read_text()), audit.LABELS, *out)
    assert out[0].read_text() == V2.read_text() and out[1].read_text() == SWEEP_V2.read_text()


def test_recorded_label_hashes_match_the_files():
    import hashlib
    import re

    doc = (ROOT / "docs/TEST_LABELS.md").read_text()
    pairs = re.findall(r"^([0-9a-f]{64})  (\S+)$", doc, flags=re.MULTILINE)
    assert len(pairs) == 11
    for digest, name in pairs:
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
