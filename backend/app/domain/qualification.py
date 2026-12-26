"""Nigerian qualification rules. Pure logic: no database, web or source code here."""
import re
from dataclasses import dataclass

from app.domain.gazetteer import find_place

RULE_VERSION = "1.2"
COUNTRY = re.compile(r"\bnigerian?s?\b", re.IGNORECASE)
RANK = {"low": 1, "medium": 2, "high": 3}


@dataclass(frozen=True)
class Decision:
    tier: str
    tests: list[str]
    evidence: list[dict]


def qualify(title: str, abstract: str | None,
            institutions: list[tuple[str, str | None]]) -> Decision | None:
    found: list[dict] = []

    def add(test, value, source, tier, **detail):
        found.append({"test": test, "matched_value": value,
                      "evidence_source": source, "tier": tier, **detail})

    for name, country in sorted(set(institutions), key=str):
        if (country or "").upper() == "NG":
            add("I", name, "author_affiliation", "high")
    for source, content, place_tier in (("title", title, "medium"),
                                        ("abstract", abstract or "", "low")):
        if match := COUNTRY.search(content):
            add("S", match.group(), source, "high")
        elif hit := find_place(content):
            place, matched = hit
            add("S", matched, source, "low" if place.ambiguous else place_tier,
                place_id=place.id, state=place.state)
    if not found:
        return None
    tier = max((e["tier"] for e in found), key=RANK.get)
    return Decision(tier, sorted({e["test"] for e in found}), found)
