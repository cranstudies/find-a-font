"""Exercise the management dialog without changing the installed font inventory."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from app import QApplication, QDialog, QTableWidget, Window


class InstalledFonts(unittest.TestCase):
    def test_view_cancel_and_remove(self):
        application = QApplication.instance() or QApplication([])
        window = Window()
        entries = {"Zulu (TrueType)": Path("z.ttf"), "Abel (TrueType)": Path("a.ttf")}

        def inspect(dialog):
            table = dialog.findChild(QTableWidget)
            self.assertEqual(table.rowCount(), 2)
            undo.assert_not_called()
            table.cellWidget(1, 3).click()
            undo.assert_not_called()
            self.assertEqual(table.rowCount(), 2)
            table.cellWidget(1, 3).click()
            undo.assert_called_once_with("Zulu (TrueType)")
            self.assertEqual(table.rowCount(), 1)
            self.assertEqual(table.item(0, 0).text(), "Abel")
            return 0

        with (
            patch("provider.history", return_value=entries),
            patch("provider.undo") as undo,
            patch.object(window, "message", side_effect=[False, True]),
            patch.object(QDialog, "exec_", inspect),
        ):
            window.history()
        window.close()


class FontSearch(unittest.TestCase):
    def test_ranking(self):
        import fontsearch
        labels = {a: (a, a) for a in ("montserratbold", "montserrat", "montserratitalic", "abel")}
        for query in ("montser", "Monsterrat", "Montserat", "MONTSERRAT"):
            self.assertEqual(fontsearch.suggest(query, labels)[0], "montserrat")
        self.assertEqual(fontsearch.suggest("montserrat-bold", labels)[0], "montserratbold")
        self.assertEqual(fontsearch.suggest("zzzzzzzzz", labels), [])
        self.assertEqual(fontsearch.suggest("", labels), [])

    def test_search_preserves_scan(self):
        from app import Qt
        application = QApplication.instance() or QApplication([])
        window = Window()
        window.paths = ["example.svg"]
        window.count = 1
        window.rows = {"Abel": {("example.svg", "Declaration")}}
        window.local = set()
        window.cache = {"abel": [("Google Fonts", "Abel", "Regular", "", "")]}
        window.render()
        window.select()
        window.directory = ({"bungee": ("bungee", "Bungee")}, set(),
                            {"bungee": [("Google Fonts", "Bungee", "Regular", "", "")]}, [])
        window.add_font("Bungee")
        window.add_font("Bungee")
        self.assertEqual(window.names, ["Abel", "Bungee"])
        self.assertEqual(window.table.item(0, 0).checkState(), Qt.Checked)
        self.assertEqual(window.table.item(1, 0).checkState(), Qt.Unchecked)
        self.assertEqual(window.paths, ["example.svg"])
        window.clear_results()
        self.assertFalse(window.manual)
        window.close()

    def test_status_order_and_colors(self):
        application = QApplication.instance() or QApplication([])
        window = Window()
        window.rows = {"Abel": {("first.pdf", "Embedded")}, "Zulu": {("second.pdf", "Referenced")}}
        window.local = {"abel"}
        window.render()
        self.assertEqual(window.names, ["Zulu", "Abel"])
        missing, installed = (window.table.item(i, 1) for i in range(2))
        self.assertIn("Not installed", missing.text())
        self.assertIn("Installed", installed.text())
        self.assertNotEqual(missing.background().color(), installed.background().color())
        window.close()
