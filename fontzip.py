"""Read only selected file types in memory. Never extract or execute archive members."""
from pathlib import Path
from urllib.parse import urlencode
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import re
from scan import faces


def search_url(term):
    term = " ".join(term.split())
    if not term or len(term) > 150:
        raise ValueError("Enter a font name up to 150 characters.")
    return "https://www.dafont.com/search.php?" + urlencode({"q": term})


def family_name(name):
    return re.sub(r"[- ](?:Regular|BoldItalic|Bold|Italic|Medium|Light|Black|SemiBold|ExtraBold|Thin|Oblique)$", "", name, flags=re.I)


def read_archive(path):
    if Path(path).stat().st_size > 60_000_000:
        raise ValueError("Choose a font ZIP under 60 MB.")
    fonts, documents, skipped = [], [], []
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 300 or sum(f.file_size for f in entries) > 100_000_000:
            raise ValueError("Font ZIP exceeds 300 entries or 100 MB unpacked.")
        for f in entries:
            if f.is_dir() or f.filename.startswith("__MACOSX/"):
                continue
            name = Path(f.filename).name
            suffix = Path(name).suffix.lower()
            if f.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or f.flag_bits & 1:
                skipped.append(name)
                continue
            if suffix in (".txt", ".md") or name.lower() in ("license", "readme", "ofl"):
                if f.file_size > 250_000 or len(documents) >= 12:
                    skipped.append(name)
                    continue
                raw = archive.read(f)
                try:
                    body = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    body = raw.decode("cp1252", errors="replace")
                documents.append(name + "\n\n" + body)
            elif suffix in (".ttf", ".otf") and f.file_size <= 20_000_000:
                data = archive.read(f)
                if data[:4] not in (b"OTTO", b"\x00\x01\x00\x00"):
                    skipped.append(name)
                    continue
                try:
                    ps, aliases = next(faces(data))
                except Exception:
                    skipped.append(name)
                    continue
                if not ps or not ps.isprintable() or len(ps) > 180 or not aliases:
                    skipped.append(name)
                    continue
                fonts.append((name, (ps, data, aliases)))
            else:
                skipped.append(name)
    if not fonts:
        raise ValueError("No readable TTF or OTF fonts in this ZIP. Check the download.")
    if not documents:
        documents.append("No readable license text found. Check the designer’s terms before installing.")
    if skipped:
        documents.append("Other files not opened (check separately for terms):\n" + "\n".join(skipped))
    return fonts, "\n\n———\n\n".join(documents)
