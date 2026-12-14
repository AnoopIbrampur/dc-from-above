"""The preregistration and the code must state the same frozen numbers."""

from pathlib import Path

from dcfa import prereg, sources

DOC = (Path(__file__).resolve().parents[1] / "docs" / "PREREGISTRATION.md").read_text()
FLAT = " ".join(DOC.split())


def _fmt(n):
    return f"{n:,}" if isinstance(n, int) else str(n)


def test_frozen_numbers_appear_in_document():
    for value in [
        prereg.MIN_FOOTPRINT_M2, prereg.DEQ_MIN_FOOTPRINT_M2,
        prereg.RANDOM_SAMPLE_N, prereg.FALLBACK_FRAME_MAX, prereg.TOP_UP_N, prereg.MIN_TEST_DC_SITES,
        prereg.BOOTSTRAP_N, prereg.DISCOVERY_TOP_K,
    ]:
        assert f"**{_fmt(value)}" in DOC, value
    assert f"**{prereg.SEED}**" in DOC
    assert f"**{prereg.BUFFER_KM} km**" in DOC
    assert f"**{prereg.CLUSTER_M} m**" in DOC
    assert f"**{prereg.DEQ_RADIUS_M} m**" in DOC
    assert f"**{int(prereg.RELABEL_FRACTION * 100)}%**" in DOC
    assert f"**{prereg.RELABEL_GAP_DAYS} days**" in DOC
    assert f"**{prereg.S2_START}**" in DOC


def test_split_fips_match_document():
    assert "Loudoun (51107)" in DOC
    for fips in sources.TEST_FIPS:
        assert f"({fips})" in DOC


def test_amendment_1_constants_in_document():
    assert f"**{prereg.SWEEP_CELLS}** cells of **{prereg.SWEEP_CELL_M:,} m**" in DOC
    for status in prereg.PLANNED_STATUSES:
        assert status in FLAT
