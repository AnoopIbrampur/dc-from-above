import pytest

from dcfa.permits import location_clauses, parse_clause


@pytest.mark.parametrize(
    "text,streets,city,zip_",
    [
        ("operate a data center located at 13775 McLearen Road Herndon, VA 20171 in accordance",
         ["13775 McLearen Road"], "Herndon", "20171"),
        ("facility located at Data Center 2 4871 Cox Road, Glen Allen, VA 23060 in accordance",
         ["4871 Cox Road"], "Glen Allen", "23060"),
        ("located at 23845 Erins Run Drive Sterling, VA 20166 in accordance",
         ["23845 Erins Run Drive"], "Sterling", "20166"),
        ("located at 800 Independence Boulevard Virginia Beach, VA 23455 in accordance",
         ["800 Independence Boulevard"], "Virginia Beach", "23455"),
        (("located at 9905 Godwin Dr and 10050 and 10051 Brickyard Way Manassas, Virginia 20110"
         " in accordance"),
         ["9905 Godwin Dr", "10050 Brickyard Way", "10051 Brickyard Way"], "Manassas", "20110"),
        ("located at 12100 Sunrise Valley Drive Reston, Fairfax County, VA 20191 in accordance",
         ["12100 Sunrise Valley Drive"], "Reston", "20191"),
        (("located at Peak 10, Inc., 8851 - B Park Central Drive, Suite 200 Richmond, VA 23227 in"
         " accordance"), ["8851 Park Central Drive"], "Richmond", "23227"),
        ("located at 101 Herbert Drive near Boydton, Virginia in accordance",
         ["101 Herbert Drive"], "Boydton", None),
    ],
)
def test_parse_clause(text, streets, city, zip_):
    (clause,) = location_clauses(text)
    got_streets, got_city, got_zip, coord = parse_clause(clause)
    assert (got_streets, got_city, got_zip, coord) == (streets, city, zip_, None)


def test_coordinates():
    (clause,) = location_clauses(
        "gen-sets located at Intersection of Bull Church Rd and Ladysmith Rd 38.020458,"
        " -77.486931 (Caroline County) in accordance")
    assert parse_clause(clause)[3] == (38.020458, -77.486931)


def test_no_address_in_park_description():
    (clause,) = location_clauses(
        "Solutions Center located on Technology Park Drive, at the Regional Business Technology"
        " Park in Lebanon, Russell County, Virginia in accordance")
    assert parse_clause(clause)[0] == []
