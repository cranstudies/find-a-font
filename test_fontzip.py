import os
import tempfile
import unittest
import zipfile
from unittest.mock import patch
import sources, dafont
import fontzip
from test_app import sample

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from app import QApplication, Window


class DaFont(unittest.TestCase):
    def test_provider(self):
        with self.assertRaises(ValueError):
            dafont.archive("../other")
        with patch("provider.catalog",return_value={"lobster":("Lobster","Regular")}):
            choices = sources.index(sources.ALL,"",{"lobster"},[])["lobster"]
            self.assertEqual([e[0] for e in choices], [sources.GOOGLE, dafont.SOURCE])

    def read(self, contents):
        with tempfile.TemporaryDirectory() as root:
            p = os.path.join(root, "download.zip")
            with zipfile.ZipFile(p, "w") as z:
                for name, body in contents.items():
                    z.writestr(name, body)
            return fontzip.read_archive(p)

    def test_import(self):
        entries, text = self.read({"any.ttf":sample(), "license.txt":"Check terms",
                                   "bad.ttf":b"garbage", "../../file.exe":b"ignored"})
        self.assertEqual(len(entries), 1)
        self.assertIn("Check terms", text)
        self.assertIn("file.exe", text)

    def test_invalid_archive(self):
        with self.assertRaises(ValueError):
            self.read({"bad.ttf":b"invalid"})
        with self.assertRaises(ValueError):
            self.read({str(i):b"" for i in range(301)})

    def test_approval(self):
        app = QApplication.instance() or QApplication([])
        w = Window()
        files = self.read({"test.ttf":sample(), "LICENSE.txt":"Designer notes"})
        entry = ("DaFont","CranTestSample","Regular","test","")
        entries = {"CranTestSample":entry,"Wrong":entry,"Other":("Google Fonts","Other","Regular","","")}
        with patch("dafont.archive",return_value=files):
            result = w.prepare_fonts(entries)
        self.assertEqual(list(result[0]), ["CranTestSample"])
        self.assertIn("Designer notes", result[1]["CranTestSample"])
        self.assertIn("Wrong", result[2][0])
        with patch.object(w,"approve_fonts",side_effect=[False,True]), patch.object(w,"work") as work:
            w.confirm_fonts(entries,result)
            work.assert_not_called()
            w.confirm_fonts(entries,result)
            work.assert_called_once()
            with patch("app.inventory",return_value=set()), patch("provider.install") as install, patch("provider.download",return_value="other"):
                work.call_args.args[1]()
                self.assertEqual(install.call_count,2)
                self.assertEqual(install.call_args_list[0].args[0], result[0]["CranTestSample"])
                self.assertEqual(install.call_args.args[0],"other")
        w.close()
