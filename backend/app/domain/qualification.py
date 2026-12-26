"""Nigerian qualification rules. Pure logic: no database, web or source code here."""
import re
from dataclasses import dataclass

from app.domain.gazetteer import find_places

RULE_VERSION = "2.0"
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
    hits = []
    for source, content in (("title", title), ("abstract", abstract or "")):
        if match := COUNTRY.search(content):
            add("S", match.group(), source, "high")
        hits += [(place, matched, source) for place, matched in find_places(content)]
    names: dict[str, set[str]] = {}
    for place, _, _ in hits:
        if place.state:
            names.setdefault(place.state, set()).add(place.name)
    seen = set()
    for place, matched, source in hits:
        if (place.id, source) in seen:
            continue
        seen.add((place.id, source))
        supported = len(names.get(place.state, ())) > 1  # same-state context
        clear_title = source == "title" and not place.ambiguous
        add("S", matched, source, "medium" if supported or clear_title else "low",
            place_id=place.id, state=place.state)
    if not found:
        return None
    tier = max((e["tier"] for e in found), key=RANK.get)
    return Decision(tier, sorted({e["test"] for e in found}), found)
