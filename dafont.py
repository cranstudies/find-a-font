"""DaFont lookup uses a local name index. Downloads always go to the publisher."""
import io
import json
import re
from functools import lru_cache
from pathlib import Path

import fontzip
import provider
from scan import key

SOURCE = "DaFont"
ID = re.compile(r"[a-zA-Z0-9_-]{1,140}")
STYLES = ("BoldItalic", "SemiBold", "ExtraBold", "Bold", "Italic", "Oblique",
          "Light", "Medium", "Thin", "Black", "Condensed", "Heavy", "Display")


@lru_cache(maxsize=1)
def catalog():
    file = Path(__file__).with_name("dafont-index.json")
    if not file.exists():
        raise ValueError("DaFont index missing. Run build_dafont.py for source builds.")
    data = {}
    for family, slug in json.loads(file.read_text("utf-8")):
        if ID.fullmatch(slug):
            data.setdefault(key(family), []).append((SOURCE, family, "Regular", slug, ""))
    return data


def candidates(alias, directory):
    if alias in directory:
        return directory[alias]
    for style in STYLES:
        if alias.endswith(style.lower()):
            base = alias[:-len(style)]
            if base in directory:
                return [(SOURCE, entry[1], style, entry[3], "") for entry in directory[base]]
    return []


@lru_cache(maxsize=3)
def archive(slug):
    if not ID.fullmatch(slug):
        raise ValueError("Invalid DaFont identifier")
    data = provider.fetch("https://dl.dafont.com/dl/?f=" + slug)
    return fontzip.read_archive(io.BytesIO(data))


def resolve(name, entry):
    slug = entry[3]
    fonts, terms = archive(slug)
    hits = [data for _, data in fonts if key(name) in data[2]]
    if not hits:
        available = ", ".join(data[0] for _, data in fonts[:12])
        raise ValueError("No exact face in DaFont download. Found: " + available)
    if len({font[0] for font in hits}) != 1:
        raise ValueError("Ambiguous match. Search by the exact font style.")
    chosen = next((d for d in hits if d[1][:4] == b"OTTO"), hits[0])
    page = "https://www.dafont.com/" + slug.replace("_", "-") + ".font"
    return chosen, page + "\n\n" + terms
