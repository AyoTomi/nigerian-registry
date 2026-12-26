"""Generates geonames.csv from GeoNames (CC BY 4.0, https://www.geonames.org)."""
import argparse
import csv
import hashlib
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import httpx

URL = "https://download.geonames.org/export/dump/"
MIN_POPULATION = 1000
# Independent list of local government areas: geoBoundaries (GRID3), CC BY 4.0.
LGA_URL = ("https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbOpen/"
           "NGA/ADM2/geoBoundaries-NGA-ADM2_simplified.geojson")
LGA_TOTAL = 774


def rows(text: str):
    return (line.split("\t") for line in text.split("\n") if line)


def key_of(name: str) -> str:
    """Ignores case, spaces and punctuation when comparing names."""
    return "".join(c for c in name.casefold() if c.isalnum())


def foreign_names(world: str) -> set[str]:
    return {key_of(n) for r in rows(world) if r[8] != "NG" for n in (r[1], r[2])}


def add_missing_lgas(places: list[dict], lgas: list[str], foreign: set[str]) -> dict:
    """Adds official names that GeoNames lacks or spells differently."""
    known = {key_of(p["name"]) for p in places}
    missing = sorted({name.strip() for name in lgas if key_of(name) not in known})
    for name in missing:
        key = key_of(name)
        if key in known:
            continue
        known.add(key)
        places.append({"id": f"LGA-{key}", "name": name, "state": "", "aliases": "",
                       "ambiguous": "yes" if key in foreign else "no"})
    return {"official_lgas": len(lgas), "found_in_geonames": sum(
        key_of(n) not in {key_of(m) for m in missing} for n in lgas), "added": missing}


def spellings(name: str) -> str:
    """Hyphen, slash and space variants of one name."""
    variants = {name.replace("-", " "), name.replace("/", " "), name.replace(" ", "-")}
    return ";".join(sorted(variants - {name}))


def build(nigeria: str, world: str) -> list[dict]:
    foreign = foreign_names(world)
    local = list(rows(nigeria))
    states = {r[10]: r[2].removesuffix(" State") for r in local if r[7] == "ADM1"}
    out: dict[str, dict] = {}
    for r in sorted(local, key=lambda r: int(r[0])):
        code, name, state = r[7], r[2], states.get(r[10], "")
        if code == "ADM1":
            name = state if "Territory" in state else f"{state} State"
        elif not (code == "ADM2" or (r[6] == "P" and int(r[14] or 0) >= MIN_POPULATION)):
            continue
        if len(name) < 3:
            continue
        key = name.casefold()
        if key in out:
            if out[key]["state"] != state:
                out[key]["state"] = ""  # same name in several Nigerian states
            continue
        out[key] = {"id": f"GN-{r[0]}", "name": name, "state": state,
                    "ambiguous": "yes" if key_of(name) in foreign else "no", "aliases": ""}
    return list(out.values())


def download(filename: str) -> tuple[str, str]:
    response = httpx.get(URL + filename, timeout=300, follow_redirects=True)
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        text = archive.read(filename.replace(".zip", ".txt")).decode("utf-8")
    return text, hashlib.sha256(response.content).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True, help="data folder")
    args = parser.parse_args()
    (nigeria, ng_hash), (world, world_hash) = download("NG.zip"), download("cities500.zip")
    places = build(nigeria, world)
    response = httpx.get(LGA_URL, timeout=300, follow_redirects=True)
    response.raise_for_status()
    lgas = [f["properties"]["shapeName"] for f in response.json()["features"]]
    if len(lgas) != LGA_TOTAL:
        raise SystemExit(f"Expected {LGA_TOTAL} local government areas, got {len(lgas)}")
    coverage = add_missing_lgas(places, lgas, foreign_names(world))
    for place in places:
        place["aliases"] = spellings(place["name"])
    (args.out / "coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    counts = {"states": sum(p["name"].endswith(" State") for p in places),
              "places": len(places), "shared": sum(p["ambiguous"] == "yes" for p in places)}
    if counts["states"] < 36:
        raise SystemExit(f"Refusing to write an incomplete list: {counts}")
    with (args.out / "geonames.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["id", "name", "state", "ambiguous", "aliases"])
        writer.writeheader()
        writer.writerows(places)
    (args.out / "geonames_source.json").write_text(json.dumps(
        {"source": URL, "retrieved": str(date.today()), "NG.zip": ng_hash,
         "cities500.zip": world_hash, "lga_source": LGA_URL, **counts}, indent=2))
    print(counts)
    print(f"LGAs in GeoNames: {coverage['found_in_geonames']}/{LGA_TOTAL}; "
          f"names added: {len(coverage['added'])}")
