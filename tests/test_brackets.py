from dcfa import brackets as b


def test_a_simple_bracket():
    m = [("2016-06-01", "undisturbed"), ("2018-07-01", "undisturbed"), ("2021-06-10", "cleared"), ("2023-05-01", "cleared")]
    assert b.bracket(m) == {"after": "2018-07-01", "by": "2021-06-10", "scored": "yes"}


def test_only_the_final_run_of_cleared_photos_counts():
    m = [("2016-06-01", "cleared"), ("2018-07-01", "undisturbed"), ("2021-06-10", "unreadable"), ("2023-05-01", "cleared")]
    assert b.bracket(m) == {"after": "2018-07-01", "by": "2023-05-01", "scored": "yes"}


def test_sites_that_are_not_scored():
    assert b.bracket([("2016-06-01", "cleared"), ("2025-06-01", "cleared")])["scored"] == "no: cleared before the first photo"
    assert b.bracket([("2016-06-01", "cleared"), ("2025-06-01", "undisturbed")])["scored"] == "no: not cleared by 2025"
    assert b.bracket([("2014-06-01", "undisturbed"), ("2016-06-01", "cleared")])["scored"] == "no: ends before 2017-02"


def test_months_and_misses():
    inside = b.months("2018-07-10", "2018-10-01")
    assert inside == ["2018-07", "2018-08", "2018-09", "2018-10"]
    assert b.months("2018-07-31", "2018-10-01")[0] == "2018-08"
    assert [b.miss(m, inside) for m in ("2018-05", "2018-07", "2018-10", "2019-01")] == [2, 0, 0, 3]
    assert b.null_hit_rate(inside) == 4 / 119
    assert b.null_hit_rate(b.months("2016-06-30", "2017-02-01")) == 2 / 119  # only months in the window


def test_every_final_data_center_has_a_footprint():
    f = b.footprints()
    assert len(f) == 23 and "S0001" in f and "T0019" not in f
    assert all(foot.area > 2_500 for _, foot in f.values())


def test_the_committed_brackets_come_from_the_committed_marks(tmp_path):
    rows = b.build(out=tmp_path / "again.csv")
    assert (tmp_path / "again.csv").read_text() == b.BRACKETS.read_text()
    lots = b.build(out=tmp_path / "lots.csv", lots_undisturbed=True)
    assert (tmp_path / "lots.csv").read_text() == b.BRACKETS_LOTS.read_text()
    assert [r["site_id"] for r, s in zip(rows, lots, strict=True) if r != s] == ["T0020", "T0056"]
    assert {r["site_id"] for r in rows} == set(b.footprints())
    assert sum(r["scored"] == "yes" for r in rows) == 14
    assert all("," not in line.split(",", 3)[3] for line in b.MARKS.read_text().splitlines())
