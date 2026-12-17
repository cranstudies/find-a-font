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
