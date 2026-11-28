"""Canonical Swedish `organisationsnummer` normalization and validation.

Domain invariant:
Every company key across all database tables, caches, API responses, and
external dataset joins MUST be normalized to exactly 10 digits (`^[0-9]{10}$`),
with hyphens/spaces and leading `16` century prefixes stripped, legal-entity
3rd digit >= 2 verified, and Luhn check digit validated.
Format as `XXXXXX-XXXX` ONLY at the final human-display layer.
"""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import AfterValidator

ORG_NR_RE = re.compile(r"^[0-9]{10}$")

OrgNrStatus = Literal[
    "valid",
    "valid_person_or_sole_prop",
    "missing",
    "invalid_format",
    "invalid_luhn",
]


def luhn_check(digits_10: str) -> bool:
    """Validate Swedish 10-digit organisationsnummer Luhn checksum."""
    if not ORG_NR_RE.fullmatch(digits_10):
        return False
    total = 0
    for idx, ch in enumerate(digits_10[:-1]):
        val = int(ch) * (2 if idx % 2 == 0 else 1)
        total += (val // 10) + (val % 10)
    check = (10 - (total % 10)) % 10
    return check == int(digits_10[-1])


def normalize_org_nr_with_status(raw: Any) -> tuple[str | None, OrgNrStatus]:
    """Normalize a raw Swedish organisationsnummer and return `(digits_or_None, status)`.

    Strips whitespace, hyphens, and optional `16` century prefix on 12-digit values.
    """
    if raw is None:
        return None, "missing"
    text = str(raw).strip()
    if not text:
        return None, "missing"

    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 12 and digits.startswith("16"):
        digits = digits[2:]
    if len(digits) != 10:
        return None, "invalid_format"
    if not luhn_check(digits):
        return None, "invalid_luhn"
    if int(digits[2]) < 2:
        return digits, "valid_person_or_sole_prop"
    return digits, "valid"


def normalize_org_nr(raw: Any, *, require_legal_entity: bool = True) -> str | None:
    """Return canonical 10-digit `org_nr` string or `None` if invalid/excluded."""
    digits, status = normalize_org_nr_with_status(raw)
    if status == "valid":
        return digits
    if not require_legal_entity and status == "valid_person_or_sole_prop":
        return digits
    return None


def validate_org_nr(value: str) -> str:
    """Pydantic validator enforcing canonical 10-digit legal-entity `org_nr`."""
    normalized = normalize_org_nr(value, require_legal_entity=True)
    if normalized is None:
        raise ValueError(f"Invalid canonical 10-digit Swedish org_nr: {value!r}")
    return normalized


def format_org_nr_display(org_nr: str) -> str:
    """Format canonical 10-digit `org_nr` as `XXXXXX-XXXX` for human display only."""
    clean = validate_org_nr(org_nr)
    return f"{clean[:6]}-{clean[6:]}"


OrgNr = Annotated[str, AfterValidator(validate_org_nr)]
