import io, unittest, zipfile, os
from unittest.mock import patch
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject as D, NameObject as N
from scan import read, scan, key, faces
import provider


def archive(path, data):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(path, data)
    return b.getvalue()


def sample():
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    fb = FontBuilder(1000, isTTF=True)
    names = [".notdef", "space", "A"]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({32: "space", 65: "A"})
    fb.setupGlyf({x: TTGlyphPen(None).glyph() for x in names})
    fb.setupHorizontalMetrics({x: (500, 0) for x in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable(
        dict(
            familyName="CranTestSample",
            styleName="Regular",
            fullName="CranTestSample Regular",
            psName="CranTestSample-Regular",
            uniqueFontIdentifier="CranTestSample2026",
        )
    )
    fb.setupOS2()
    fb.setupPost()
    fb.setupMaxp()
    b = io.BytesIO()
    fb.save(b)
    return b.getvalue()


class Checks(unittest.TestCase):
    def test_ai(self):
        w = PdfWriter()
        p = w.add_blank_page(100, 100)
        p[N("/Resources")] = D(
            {
                N("/Font"): w._add_object(
                    D({N("/F1"): D({N("/BaseFont"): N("/ABCDEF+Lato-Bold")})})
                )
            }
        )
        b = io.BytesIO()
        w.write(b)
        self.assertEqual(list(read(".ai", b.getvalue())), [("Lato-Bold", "Referenced")])

    def test_native(self):
        with self.assertRaises(ValueError):
            list(read(".ai", b"not PDF"))

    def test_xml(self):
        for fmt, xml in [
            (".docx", '<rFonts ascii="Test"/>'),
            (".pptx", '<latin typeface="Test"/>'),
            (".idml", "<AppliedFont>Test</AppliedFont>"),
            (".xlsx", '<name val="Test"/>'),
        ]:
            self.assertEqual(
                list(read(fmt, archive("test.xml", xml))), [("Test", "Declaration")]
            )

    def test_svg(self):
        rows, issues, count = scan(["example.svg"])
        self.assertIn("Lato Bold", rows)
        self.assertEqual((len(rows), count, issues), (5, 1, []))

    def test_face(self):
        self.assertIn(key("CranTestSample"), next(faces(sample()))[1])
        self.assertNotEqual(key("Lato"), key("Lato Bold"))

    def test_checksum(self):
        with patch.object(
            provider, "catalog", return_value={"lato": ("Lato", "Regular")}
        ), patch.object(
            provider,
            "listing",
            return_value=[
                {"name": "OFL.txt"},
                {"name": "Lato-Regular.ttf", "sha": "bad"},
            ],
        ), patch.object(
            provider, "fetch", return_value=b"corrupt"
        ):
            with self.assertRaisesRegex(ValueError, "checksum"):
                provider.download("Lato")

    @unittest.skipUnless(
        os.name == "nt" and os.getenv("GITHUB_ACTIONS") == "true",
        "Disposable Windows CI only",
    )
    def test_install(self):
        ps, b, a = provider.download("Bungee-Regular")
        self.assertIn(key("Bungee-Regular"), a)
        label = ps + " (TrueType)"
        provider.install((ps, b, a), provider.inventory())
        try:
            self.assertIn(label, provider.history())
        finally:
            provider.undo(label)
        self.assertNotIn(label, provider.history())

class SourcesTest(unittest.TestCase):
    def test_priority(self):
        import sources
        with patch.object(provider, "catalog", return_value={"firasans": ("Fira Sans", "Regular")}):
            opts = sources.index(sources.ALL, "", {"firasans"}, [])
            self.assertEqual([v[0] for v in opts["firasans"]], ["Google Fonts", "Mozilla Fira"])
            self.assertEqual(sources.index(["Adobe Source"], "", {"sourceserif4display"}, [])["sourceserif4display"][0][0], "Adobe Source")

    def test_local(self):
        import tempfile, sources
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "local.ttf"
            file.write_bytes(sample())
            opts = sources.index([sources.LOCAL], folder, {"crantestsample"}, [])
            choice = opts["crantestsample"][0]
            self.assertEqual(sources.acquire("CranTestSample", choice)[1], file.read_bytes())
            file.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sources.acquire("CranTestSample", choice)
