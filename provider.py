import hashlib, json, re, urllib.request, urllib.parse, ctypes, os
from pathlib import Path
from scan import key, faces, inventory
from functools import lru_cache


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    with urllib.request.build_opener(NoRedirect).open(url, timeout=25) as r:
        b = r.read(20_000_001)
        if len(b) > 20_000_000:
            raise ValueError("Download exceeds 20 MB")
        return b


@lru_cache
def catalog():
    path = Path(__file__).with_name("catalog.json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return live_catalog()


def live_catalog():
    result = {}
    for f in json.loads(fetch("https://fonts.google.com/metadata/fonts"))[
        "familyMetadataList"
    ]:
        if not f.get("isOpenSource"):
            continue
        for code in f["fonts"]:
            weight = {
                "100": "Thin",
                "200": "ExtraLight",
                "300": "Light",
                "400": "",
                "500": "Medium",
                "600": "SemiBold",
                "700": "Bold",
                "800": "ExtraBold",
                "900": "Black",
            }.get(code.rstrip("i"))
            if weight is None:
                continue
            family = f["family"]
            style = weight + ("Italic" if code.endswith("i") else "")
            result[key(family + style)] = (family, style or "Regular")
    return result


@lru_cache(maxsize=32)
def listing(slug):
    return json.loads(
        fetch("https://api.github.com/repos/google/fonts/contents/ofl/" + slug)
    )


@lru_cache(maxsize=8)
def download(name):
    family, style = catalog()[key(name)]
    slug = re.sub("[^a-z0-9]", "", family.lower())
    files = listing(slug)
    if not any(x["name"] == "OFL.txt" for x in files):
        raise ValueError("No OFL license found")
    for x in files:
        filename = x["name"]
        if not filename.endswith(".ttf") or "/" in filename:
            continue
        if "[" in filename:
            if ("Italic" in filename) != style.endswith("Italic"):
                continue
        elif key(filename[:-4]) != key(name):
            continue
        b = fetch(
            "https://raw.githubusercontent.com/google/fonts/main/ofl/"
            + slug
            + "/"
            + urllib.parse.quote(filename)
        )
        digest = hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
        if digest != x["sha"]:
            raise ValueError("Repository checksum mismatch")
        ps, aliases = next(faces(b))
        if ps and key(name) in aliases:
            return ps, b, aliases
    raise ValueError("No verified face in the OFL folder")


REG = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"


def directory():
    if os.name != "nt":
        raise OSError("Installation requires Windows")
    return Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Fonts"


def broadcast():
    ctypes.windll.user32.SendNotifyMessageW(0xFFFF, 0x001D, 0, 0)


def install(data, installed):
    import winreg

    ps, b, aliases = data
    if installed & aliases:
        raise ValueError(
            "One or more faces already present. Skipped to avoid conflicts."
        )
    root = directory()
    root.mkdir(parents=True, exist_ok=True)
    ext = ".otf" if b[:4] == b"OTTO" else ".ttf"
    p = root / ("FindAFont-" + hashlib.sha256(b).hexdigest() + ext)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as reg:
        label = ps + (" (OpenType)" if ext == ".otf" else " (TrueType)")
        try:
            winreg.QueryValueEx(reg, label)
        except FileNotFoundError:
            pass
        else:
            raise ValueError("Already registered")
        with p.open("xb") as file:
            file.write(b)
        loaded = False
        try:
            loaded = ctypes.windll.gdi32.AddFontResourceW(str(p))
            if not loaded:
                raise OSError("Windows rejected this font")
            winreg.SetValueEx(reg, label, 0, winreg.REG_SZ, str(p))
        except Exception:
            if loaded:
                ctypes.windll.gdi32.RemoveFontResourceW(str(p))
            p.unlink()
            raise
    installed.update(aliases)
    broadcast()


def history():
    import winreg

    root = directory()
    result = {}
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as reg:
        for i in range(winreg.QueryInfoKey(reg)[1]):
            label, value, _ = winreg.EnumValue(reg, i)
            if not isinstance(value, str):
                continue
            p = Path(value)
            if (
                p.parent == root
                and re.fullmatch(r"FindAFont-[a-f0-9]{64}\.(?:ttf|otf)", p.name)
                and p.is_file()
                and not p.is_symlink()
            ):
                if hashlib.sha256(p.read_bytes()).hexdigest() == p.stem[10:]:
                    result[label] = p
    return result


def undo(label):
    import winreg

    p = history()[label]
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as reg:
        if winreg.QueryValueEx(reg, label)[0] != str(p):
            raise ValueError("Registration changed")
        removed = ctypes.windll.gdi32.RemoveFontResourceW(str(p))
        winreg.DeleteValue(reg, label)
        try:
            p.unlink()
        except Exception:
            winreg.SetValueEx(reg, label, 0, winreg.REG_SZ, str(p))
            if removed:
                ctypes.windll.gdi32.AddFontResourceW(str(p))
            raise
    broadcast()
