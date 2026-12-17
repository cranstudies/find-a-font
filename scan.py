import io, re, os, zipfile
from pathlib import Path
from collections import defaultdict
from defusedxml.ElementTree import fromstring
from pypdf import PdfReader
from fontTools.ttLib import TTFont, TTCollection

formats = ".pdf .ai .svg .docx .pptx .xlsx .idml .psd .zip .ttf .otf .ttc".split()


def key(s):
    return re.sub(r"[\s_-]+", "", s.casefold()).removesuffix("regular")


def faces(b):
    stream = io.BytesIO(b)
    fonts = TTCollection(stream).fonts if b[:4] == b"ttcf" else [TTFont(stream)]
    for f in fonts:
        n = f["name"]
        family = n.getBestFamilyName()
        style = n.getBestSubFamilyName()
        names = {n.getDebugName(i) for i in (4, 6)}
        if family and style:
            names.add(family + " " + style)
        if "fvar" in f and family:
            for i in f["fvar"].instances:
                sub = n.getDebugName(i.subfamilyNameID)
                if sub:
                    names.add(family + " " + sub)
        yield n.getDebugName(6) or n.getDebugName(4), {key(x) for x in names if x}


def inventory(labels=None):
    roots = (
        [
            Path(os.environ["WINDIR"]) / "Fonts",
            Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Fonts",
        ]
        if os.name == "nt"
        else [Path("/usr/share/fonts")]
    )
    found = set()
    for root in roots:
        for p in root.rglob("*"):
            if p.suffix.lower() in (".ttf", ".ttc", ".otf"):
                try:
                    for ps, aliases in faces(p.read_bytes()):
                        if labels is not None and ps:
                            labels[key(ps)] = ps.replace("-", " ")
                        found.update(aliases)
                except Exception:
                    continue
    return found


def pdf(data):
    if b"%PDF-" not in data[:1024]:
        raise ValueError(
            "Re-save with Create PDF Compatible File enabled in Illustrator."
        )
    seen = set()

    def visit(resources):
        if not resources:
            return
        r = resources.get_object()
        if id(r) in seen:
            return
        seen.add(id(r))
        for ref in (r["/Font"] if "/Font" in r else {}).values():
            f = ref.get_object()
            name = re.sub("^[A-Z]{6}\\+", "", str(f.get("/BaseFont", "")).lstrip("/"))
            if not name:
                continue
            child = (
                f["/DescendantFonts"][0].get_object() if "/DescendantFonts" in f else f
            )
            d = child.get("/FontDescriptor", {})
            if d:
                d = d.get_object()
            yield name, (
                "Embedded"
                if any("/FontFile" + k in d for k in ("", "2", "3"))
                else "Referenced"
            )
        for ref in (r["/XObject"] if "/XObject" in r else {}).values():
            yield from visit(ref.get_object().get("/Resources"))

    for page in PdfReader(io.BytesIO(data)).pages:
        yield from visit(page.get("/Resources"))


def members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = z.infolist()
        if len(files) > 5000 or sum(f.file_size for f in files) > 250_000_000:
            raise ValueError("Archive too large")
        for f in files:
            if not f.is_dir():
                yield f.filename, lambda: z.read(f)


def read(ext, b):
    if ext in (".ai", ".pdf"):
        yield from pdf(b)
    elif ext in (".ttf", ".otf", ".ttc"):
        for name, _ in faces(b):
            yield name, "Font file"
    elif ext == ".psd":
        from psd_tools import PSDImage

        for layer in PSDImage.open(io.BytesIO(b)).descendants():
            if layer.kind == "type":
                for item in layer.resource_dict["FontSet"]:
                    yield str(item["Name"].value), "Text layer"
    elif ext == ".svg":
        root = fromstring(b)
        for el in root.iter():
            a = dict(el.attrib)
            for k, v in re.findall(r"([\w-]+)\s*:\s*([^;}]+)", a.get("style", "")):
                a[k] = v.strip()
            for family in [a.get("font-family", "")] + re.findall(
                r"font-family\s*:\s*([^;}]+)", el.text or ""
            ):
                name = family.split(",")[0].strip(" \"'")
                weight = a.get("font-weight", "normal")
                if name and name not in ("serif", "sans-serif", "monospace"):
                    style = {
                        "bold": "Bold",
                        "700": "Bold",
                        "400": "",
                        "normal": "",
                    }.get(weight, weight)
                    yield " ".join(
                        filter(
                            None,
                            [
                                name,
                                style,
                                "Italic" if a.get("font-style") == "italic" else "",
                            ],
                        )
                    ), "Declaration"
    else:
        for path, get in members(b):
            if not path.endswith(".xml"):
                continue
            for e in fromstring(get()).iter():
                tag = e.tag.split("}")[-1]
                for attr, value in e.attrib.items():
                    k = attr.split("}")[-1]
                    if (
                        (tag == "rFonts" and k in ("ascii", "hAnsi", "cs", "eastAsia"))
                        or k in ("typeface", "AppliedFont")
                        or (ext == ".xlsx" and tag in ("name", "rFont") and k == "val")
                        or (ext == ".idml" and tag == "Font" and k == "PostScriptName")
                    ):
                        if value and not value.startswith("+"):
                            yield value, "Declaration"
                if tag == "AppliedFont" and e.text:
                    yield e.text, "Declaration"


def scan(paths, scanned=None):
    rows = defaultdict(set)
    issues = []
    count = 0

    def one(label, ext, b):
        nonlocal count
        if ext == ".zip":
            for name, get in members(b):
                sub = Path(name).suffix.lower()
                if sub in formats and sub != ".zip":
                    one(label + " / " + name, sub, get())
            return
        count += 1
        if scanned is not None:
            scanned.append(label)
        try:
            hits = set(read(ext, b))
            if not hits:
                issues.append(label + " — No readable font references")
            for name, kind in hits:
                if name:
                    rows[name].add((label, kind))
        except Exception as e:
            issues.append(label + " — " + str(e))

    for path in map(Path, paths):
        for p in path.rglob("*") if path.is_dir() else [path]:
            if p.is_symlink() or not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext not in formats:
                if p == path:
                    issues.append(str(p) + " — Unsupported format")
                continue
            try:
                if p.stat().st_size > 150_000_000:
                    raise ValueError("Over 150 MB")
                one(str(p), ext, p.read_bytes())
            except Exception as e:
                issues.append(str(p) + " — " + str(e))
    return rows, issues, count
