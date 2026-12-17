"""Search display names only. Never fuzzy-match a file for installation."""
import re
import unicodedata
from heapq import nsmallest
from rapidfuzz.distance import OSA
from scan import inventory, key
from sources import index


def normalize(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if c.isalnum())


def build(enabled, folder):
    labels, notes = {}, []
    local = inventory(labels)
    options = index(enabled, folder, None, notes)
    for alias, entries in options.items():
        source, family, style, _, _ = entries[0]
        style = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", style)
        label = family if style == "Regular" else family + " " + style
        if key(label) == alias:
            labels[alias] = label
    return {a: (normalize(label), label) for a, label in labels.items()}, local, options, notes


def suggest(query, labels, limit=12):
    q = normalize(query)
    if not q:
        return []
    length = len(q)
    budget = min(3, length // 4)

    def ranked():
        for alias, (name, label) in labels.items():
            if name == q:
                rank = (0, 0)
            elif name.startswith(q):
                rank = (1, 0)
            elif q in name:
                rank = (2, name.index(q))
            elif budget and len(name) >= length - budget:
                # Include transposed letters and partially typed names.
                distance = OSA.distance(q, name[:length], score_cutoff=budget)
                if distance > budget:
                    continue
                rank = (3, distance)
            else:
                continue
            yield rank, len(name), name, alias

    return [alias for *_, alias in nsmallest(limit, ranked())]
