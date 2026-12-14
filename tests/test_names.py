import pytest

from dcfa.names import REDACTED, is_organization, safe_owner


@pytest.mark.parametrize(
    "name",
    [
        "DIGITAL DULLES LLC",
        "Amazon Data Services, Inc.",
        "QTS Investment Properties Ashburn, L.L.C.",
        "NORTHERN VIRGINIA ELECTRIC COOPERATIVE CO",
        "LOUDOUN COUNTY BOARD OF SUPERVISORS",
        "PROLOGIS",
        "CONDOMINIUM COMMON ELEMENT",
    ],
)
def test_organizations_pass(name):
    assert is_organization(name)
    assert safe_owner(name) == name


@pytest.mark.parametrize(
    "name",
    [
        "SMITH JOHN A",
        "Jane Q Public",
        "DOE JOHN & MARY ETUX",
        "SMITH FAMILY TRUST",
        "ESTATE OF JOHN DOE",
        "",
        None,
        float("nan"),
    ],
)
def test_people_and_blanks_are_redacted(name):
    assert not is_organization(name)
    assert safe_owner(name) == REDACTED
