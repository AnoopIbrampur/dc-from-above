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
            # rule 3.3: a DC needs at least two tells, unless the status is
            # under construction (tells may not exist yet; such rows are low)
            assert int(tells) >= 2 or status == "under_construction", row


@pytest.mark.skipif(not TEST_LABELS.exists(), reason="no test labels yet")
def test_every_frame_site_labeled_once():
    _, rows = _rows()
    ids = [r[0] for r in rows]
    assert len(ids) == len(set(ids))
    frame = json.loads(FRAME.read_text())
    frame_ids = {f["properties"]["site_id"] for f in frame["features"]}
    assert set(ids) == frame_ids
