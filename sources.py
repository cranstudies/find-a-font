"""Offline source selection and validated acquisition."""
from pathlib import Path
import hashlib
from urllib.parse import quote
from scan import faces, key
import provider, dafont
from publishers import releases

GOOGLE = "Google Fonts"
LOCAL = "My font folder"
ALL = tuple(dict.fromkeys([GOOGLE, *(row[0] for row in releases), dafont.SOURCE, LOCAL]))


def index(enabled, folder, wanted, notes):
    options = {}
    def add(alias, entry):
        if wanted is None or alias in wanted:
            options.setdefault(alias, []).append(entry)

    if GOOGLE in enabled:
        try:
            for alias, (family, style) in provider.catalog().items():
                add(alias, (GOOGLE, family, style, "", ""))
        except Exception as exc:
            notes.append(f"Google catalog error — {exc}")
    for source, url, digest in releases:
        if source not in enabled:
            continue
        name = Path(url).stem
        family, _, style = name.partition("-")
        entry = (source, family, style or "Regular", url, digest)
        add(key(name), entry)
        if style.endswith("It"):
            add(key(family + style[:-2] + "Italic"), entry)
    if dafont.SOURCE in enabled:
        try:
            directory = dafont.catalog()
            for alias in directory if wanted is None else wanted:
                for entry in dafont.candidates(alias, directory):
                    add(alias, entry)
        except Exception as exc:
            notes.append(f"DaFont catalog error — {exc}")
    if LOCAL in enabled and folder:
        root = Path(folder)
        if not root.is_dir():
            notes.append("Font folder unavailable — " + folder)
            return options
        for p in sorted(root.rglob("*")):
            if p.suffix.lower() not in (".ttf", ".otf") or p.is_symlink():
                continue
            try:
                if not p.is_file() or p.stat().st_size > 20_000_000:
                    continue
                data = p.read_bytes()
                if data[:4] not in (b"OTTO", b"\x00\x01\x00\x00"):
                    continue
                ps, aliases = next(faces(data))
                if ps:
                    for alias in (aliases if wanted is None else aliases & wanted):
                        add(alias, (LOCAL, ps, "Regular", str(p), hashlib.sha256(data).hexdigest()))
            except Exception as exc:
                notes.append(f"{p} — {exc}")
    return options


def acquire(name, entry):
    source, _, _, location, digest = entry
    if source == dafont.SOURCE:
        return dafont.resolve(name, entry)[0]
    if source == GOOGLE:
        return provider.download(name)
    if source == LOCAL:
        with Path(location).open("rb") as stream:
            data = stream.read(20_000_001)
        actual = hashlib.sha256(data).hexdigest()
    else:
        if (source, location, digest) not in releases:
            raise ValueError("Unknown publisher file")
        data = provider.fetch("https://raw.githubusercontent.com/" + quote(location))
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != digest:
        raise ValueError("File has changed. Rescan or choose another source.")
    ps, aliases = next(faces(data))
    if not ps or key(name) not in aliases:
        raise ValueError("Font name mismatch. Choose another source.")
    return ps, data, aliases
