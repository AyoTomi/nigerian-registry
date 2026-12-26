"""Nigerian place lookup. places.csv is edited by hand; geonames.csv is generated."""
import csv
import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).parent / "data"
WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
MAX_WORDS = 4


@dataclass(frozen=True)
class Place:
    id: str
    name: str
    state: str
    ambiguous: bool


def load(data: Path = DATA) -> dict[str, Place]:
    """Hand-edited entries are read first, so they override generated ones."""
    ignored = {w.casefold() for w in (data / "ignore.txt").read_text("utf-8").split("\n") if w}
    lookup: dict[str, Place] = {}
    for filename in ("places.csv", "geonames.csv"):
        path = data / filename
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                place = Place(row["id"], row["name"], row["state"], row["ambiguous"] == "yes")
                for name in [row["name"], *(row.get("aliases") or "").split(";")]:
                    if name and name.casefold() not in ignored:
                        lookup.setdefault(name.casefold(), place)
    return lookup


PLACES = load()


def find_places(text: str, places: dict[str, Place] = PLACES) -> list[tuple[Place, str]]:
    """Longest match first. A name must start with a capital letter."""
    words = list(WORD.finditer(text))
    found, i = [], 0
    while i < len(words):
        for size in range(min(MAX_WORDS, len(words) - i), 0, -1):
            phrase = text[words[i].start():words[i + size - 1].end()]
            if phrase[0].isupper() and (place := places.get(phrase.casefold())):
                found.append((place, phrase))
                i += size - 1
                break
        i += 1
    return found
