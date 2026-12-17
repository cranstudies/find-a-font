import os
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import fontzip
from test_app import sample

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from app import QApplication, Window, QDialog, QListWidget, QCheckBox, QPushButton, Qt


class DaFont(unittest.TestCase):
    def test_query(self):
        query = fontzip.family_name("Happy & Co-Bold")
        url = urlsplit(fontzip.search_url(query))
        self.assertEqual(url.netloc, "www.dafont.com")
        self.assertEqual(parse_qs(url.query), {"q": ["Happy & Co"]})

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
        fonts, notes = self.read({"test.ttf":sample()})
        def approve(dialog):
            btn = next(b for b in dialog.findChildren(QPushButton) if b.text()=="Install selected")
            self.assertFalse(btn.isEnabled())
            dialog.findChild(QListWidget).item(0).setCheckState(Qt.Checked)
            self.assertFalse(btn.isEnabled())
            dialog.findChild(QCheckBox).setChecked(True)
            self.assertTrue(btn.isEnabled())
            return QDialog.Accepted
        with patch.object(QDialog,"exec_",approve), patch.object(w,"message",side_effect=[False,True]), patch.object(w,"work") as work:
            w.review_zip((fonts,notes,set()))
            work.assert_not_called()
            w.review_zip((fonts,notes,set()))
            work.assert_called_once()
            with patch("app.inventory",return_value=set()), patch("provider.install") as install:
                work.call_args.args[1]()
                install.assert_called_once()
        w.close()
