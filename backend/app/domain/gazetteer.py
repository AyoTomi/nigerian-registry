"""Loads the Nigerian place list. To add a place, edit data/places.csv."""
import csv
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Place:
    id: str
    name: str
    state: str
    ambiguous: bool


def load(path: Path = Path(__file__).parent / "data" / "places.csv") -> dict[str, Place]:
    """Returns a lookup from each name or alias (lower case) to its place."""
    lookup: dict[str, Place] = {}
    ids: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["id"] in ids or row["ambiguous"] not in ("yes", "no"):
                raise ValueError(f"Invalid gazetteer row: {row['id']}")
            ids.add(row["id"])
            place = Place(row["id"], row["name"], row["state"], row["ambiguous"] == "yes")
            for name in [row["name"], *filter(None, (row["aliases"] or "").split(";"))]:
                if name.lower() in lookup:
                    raise ValueError(f"Duplicate place name: {name}")
                lookup[name.lower()] = place
    return lookup


PLACES = load()
PATTERN = re.compile(r"\b(" + "|".join(map(re.escape, PLACES)) + r")\b", re.IGNORECASE)


def find_place(text: str) -> tuple[Place, str] | None:
    """Returns the first clear place, or the first ambiguous one if there is no other."""
    matches = [(PLACES[m.group().lower()], m.group()) for m in PATTERN.finditer(text)]
    return min(matches, key=lambda hit: hit[0].ambiguous, default=None)
