import os
import sqlite3

import pytest

from dcfa import sources


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("BUILT", "BUILT"),
        ("BULT/UNDER CONSTRUCTION", "BUILT/UNDER CONSTRUCTION"),
        (" built/under construction ", "BUILT/UNDER CONSTRUCTION"),
        (None, "UNKNOWN"),
    ],
)
def test_normalize_built_status(raw, expected):
    assert sources.normalize_built_status(raw) == expected


def test_train_and_test_areas_do_not_overlap():
    assert not set(sources.TRAIN_FIPS) & set(sources.TEST_FIPS)


def test_site_locality_join(tmp_path):
    db = tmp_path / "p.db"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE unit_versions (site_id TEXT);
        CREATE TABLE listings (source TEXT, listing_key TEXT, locality TEXT);
        INSERT INTO unit_versions VALUES ('VA-100'), ('VA-100'), ('VA-200'), ('VA-300');
        INSERT INTO listings VALUES ('va_deq', '100-1', 'Loudoun Co.'),
                                    ('va_deq', '200-3', 'Fairfax Co.'),
                                    ('va_deq', '1000-1', 'Wrong Co.');
        """
    )
    con.commit()
    con.close()
    got = sources.generator_sites_by_locality(db)
    assert got == {"Loudoun Co.": 1, "Fairfax Co.": 1, "unmatched": 1}


network = pytest.mark.skipif(os.environ.get("DCFA_NETWORK") != "1", reason="set DCFA_NETWORK=1")


@pytest.mark.network
@network
def test_live_loudoun_parcels():
    assert sources.check_loudoun()["dc_parcels"] > 100
