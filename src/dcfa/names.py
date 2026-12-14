"""Keep individuals' names out of everything we publish.

Public records (parcel Owner fields, permit addressees) sometimes name a person. We only
publish an owner/entity string if it is clearly an organization; anything else is replaced
with a placeholder before it reaches a table, a map or the site.
"""

from __future__ import annotations

import re

REDACTED = "[individual or unknown owner]"

_ORG_TOKENS = {
    "LLC", "L.L.C.", "INC", "INC.", "INCORPORATED", "CORP", "CORP.", "CORPORATION", "CO",
    "CO.", "COMPANY", "LP", "L.P.", "LLP", "LTD", "LTD.", "LIMITED", "TRUST", "REIT", "PLC",
    "HOLDINGS", "PARTNERS", "PARTNERSHIP", "FUND", "GROUP", "ASSOCIATES", "VENTURES",
    "PROPERTIES", "PROPERTY", "REALTY", "DEVELOPMENT", "DATA", "CENTER", "CENTERS", "CAMPUS",
    "COUNTY", "AUTHORITY", "BOARD", "COMMONWEALTH", "UNIVERSITY", "ASSOCIATION", "BANK",
    "ENERGY", "POWER", "ELECTRIC", "TECHNOLOGIES", "SERVICES", "SYSTEMS", "INFRASTRUCTURE",
    "CONDOMINIUM", "OWNERS", "ELEMENT",
}
# One-word company names seen in public records, checked by hand.
KNOWN_COMPANIES = {"PROLOGIS"}
# Family trusts / estates are usually a person's name in disguise.
_PERSONAL_HINTS = re.compile(r"\b(ESTATE OF|FAMILY TRUST|LIVING TRUST|REVOCABLE|ET AL|ETUX|ET UX|TRUSTEE)\b")


def is_organization(name: object) -> bool:
    """True only when the string carries an organization marker and no personal hint."""
    if not isinstance(name, str) or not name.strip():
        return False
    up = name.upper()
    if _PERSONAL_HINTS.search(up):
        return False
    if up.strip() in KNOWN_COMPANIES:
        return True
    tokens = set(re.findall(r"[A-Z][A-Z.&]*", up))
    return bool(tokens & _ORG_TOKENS)


def safe_owner(name: object) -> str:
    return name.strip() if is_organization(name) else REDACTED
