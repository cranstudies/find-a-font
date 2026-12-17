import sys, os, csv
from pathlib import Path
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontDatabase
from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QFileDialog,
    QMessageBox,
    QInputDialog,
)
import provider, sources
from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QDialog, QCheckBox, QDialogButtonBox
from scan import scan, inventory, key, formats


class Job(QThread):
    finishedWork = pyqtSignal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            result = self.fn()
        except Exception as e:
            result = e
        self.finishedWork.emit(result)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.paths = []
        self.scanned = []
        self.rows = {}
        self.issues = []
        self.busy = False
        self.cache = {}
        self.setWindowTitle("Find-a-Font Installer")
        self.resize(1000, 700)
        self.setMinimumSize(840, 610)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 26, 32, 22)
        layout.setSpacing(14)

        def bar():
            row = QHBoxLayout()
            layout.addLayout(row)
            return row

        def button(row, title, fn, primary=False):
            w = QPushButton(title)
            w.clicked.connect(fn)
            row.addWidget(w)
            if primary:
                w.setObjectName("primary")
            return w

        top = bar()
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(48, 48))
        logo.setObjectName("logo")
        top.addWidget(logo)
        title = QLabel(" Find-a-Font Installer")
        title.setObjectName("title")
        top.addWidget(title)
        top.addStretch()
        button(top, "History", self.history)
        self.export = button(top, "Export CSV", self.report)
        drop = QWidget()
        drop.setObjectName("drop")
        box = QHBoxLayout(drop)
        box.setContentsMargins(22, 24, 22, 24)
        box.addWidget(
            QLabel(
                '<b style="font-size:17px">Drop files or folders here</b><br>AI · PDF · SVG · PSD · Office · IDML · ZIP · Fonts'
            )
        )
        box.addStretch()
        button(box, "Open folder", self.folder)
        button(box, "Choose files", self.files, True)
        layout.addWidget(drop)
        self.file_strip = QWidget()
        strip = QHBoxLayout(self.file_strip)
        strip.setContentsMargins(0, 0, 0, 0)
        strip.addWidget(QLabel("Viewing"))
        self.file_label = QLabel()
        self.file_label.setTextFormat(Qt.PlainText)
        self.file_label.setStyleSheet("color:#a9f2ce;font-weight:bold")
        self.file_label.setMinimumWidth(0)
        strip.addWidget(self.file_label, 1)
        self.file_list = button(strip, "File list", self.show_inputs)
        self.clear_button = button(strip, "Clear", self.clear_results)
        layout.addWidget(self.file_strip)
        controls = bar()
        self.summary = QLabel("Ready to scan")
        controls.addWidget(self.summary)
        controls.addStretch()
        self.notes = button(
            controls,
            "Scan notes",
            lambda: self.message("Scan notes", "\n".join(self.issues)),
        )
        self.settings = QSettings("CRAN", "Find-a-Font")
        self.folder_path = self.settings.value("fontFolder", "")
        self.enabled = [src for src in sources.ALL if self.settings.value("use/" + src, True, type=bool)]
        button(controls, "Sources", self.configure)
        self.table = QTableWidget(0, 4)
        layout.addWidget(self.table, 1)
        self.table.setHorizontalHeaderLabels(
            ["  Typeface", "  On this PC", "  Source", "  Files"]
        )
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.horizontalHeader().setDefaultAlignment(
            Qt.AlignLeft | Qt.AlignVCenter
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for i, w in enumerate([155, 190, 80], 1):
            self.table.setColumnWidth(i, w)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.details)
        self.table.cellDoubleClicked.connect(self.choose_source)
        self.hint = QLabel("Select a row for details. Double-click to see every file.")
        self.hint.setTextFormat(Qt.PlainText)
        layout.addWidget(self.hint)
        actions = bar()
        button(actions, "Select available", self.select)
        button(actions, "Preview", self.preview)
        actions.addStretch()
        self.go = button(actions, "Install selected", self.install, True)
        footer = bar()
        self.credit = QLabel(
            'Built by <a href="https://cranstudies.com/" style="color:#a9f2ce"><b>CRAN</b></a>'
            ' for <a href="https://designasignpsl.com/" style="color:#a9f2ce"><b>Design-a-Sign Connection</b></a>'
        )
        self.credit.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.credit.setOpenExternalLinks(True)
        footer.addWidget(self.credit)
        footer.addStretch()
        footer.addWidget(QLabel("0.6   /   WINDOWS PREVIEW"))
        self.setStyleSheet("""
  QWidget {background:#12151c;color:#d8dce6;font:14px "Segoe UI","DejaVu Sans"}
  #title {font-size:25px;font-weight:bold;color:#fafaff}
  #drop {border:1px dashed #627a81;border-radius:12px;background:#19232a}
  #drop QLabel {background:transparent}
  QPushButton {background:#29313e;border:1px solid #394350;padding:10px 15px;border-radius:7px;font-weight:bold}
  QPushButton:hover {background:#384558}
  QPushButton#primary {background:#a9f2ce;color:#10261d;border:none}
  QPushButton#primary:hover {background:#c4ffe3}
  QPushButton:disabled,QPushButton#primary:disabled {background:#232832;color:#88909e}
  QTableWidget {background:#191e28;border:1px solid #303744;gridline-color:#2b333e;selection-background-color:#304254;selection-color:white}
  QTableWidget::item {padding:6px}
  QHeaderView::section {background:#242c39;color:#bdc9de;border:none;padding:10px;font-weight:bold}
  """)
        self.render()

    def message(self, title, body, ask=False):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.PlainText)
        box.setText(body[:4000])
        if ask:
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
        return box.exec_() == QMessageBox.Yes

    def work(self, msg, fn, done):
        if self.busy:
            return
        self.busy = True
        self.setEnabled(False)
        self.hint.setText(msg)
        self.job = Job(fn)
        self.job.finishedWork.connect(lambda value: self.finish(value, done))
        self.job.start()

    def finish(self, value, done):
        self.job.wait()
        self.busy = False
        self.setEnabled(True)
        self.hint.setText("Double-click a row for file details.")
        if isinstance(value, Exception):
            self.message("Could not complete", str(value))
        else:
            done(value)

    def closeEvent(self, e):
        if self.busy:
            e.ignore()
        else:
            e.accept()

    def dragEnterEvent(self, e):
        if not self.busy and e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.start([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def files(self):
        self.start(
            QFileDialog.getOpenFileNames(
                self,
                "Select documents",
                "",
                "Documents (" + " ".join("*" + f for f in formats) + ")",
            )[0]
        )

    def folder(self):
        p = QFileDialog.getExistingDirectory(self, "Select folder")
        if p:
            self.start([p])

    def configure(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Font sources")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Search order  ·  Google Fonts first"))
        checks = {}
        for src in sources.ALL:
            box = QCheckBox(src)
            box.setChecked(src in self.enabled)
            checks[src] = box
            layout.addWidget(box)
        path = QLabel(self.folder_path)
        path.setTextFormat(Qt.PlainText)
        path.setWordWrap(True)
        layout.addWidget(path)
        pick = QPushButton("Choose a trusted font folder…")
        def choose():
            folder = QFileDialog.getExistingDirectory(dialog, "Trusted fonts only")
            if folder:
                path.setText(folder)
                checks[sources.LOCAL].setChecked(True)
        pick.clicked.connect(choose)
        layout.addWidget(pick)
        clear = QPushButton("Forget folder")
        clear.clicked.connect(path.clear)
        layout.addWidget(clear)
        layout.addWidget(QLabel("Double-click a source in the results to change it."))
        actions = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        actions.accepted.connect(dialog.accept)
        actions.rejected.connect(dialog.reject)
        layout.addWidget(actions)
        if dialog.exec_():
            self.enabled = [src for src, box in checks.items() if box.isChecked()]
            self.folder_path = path.text()
            self.settings.setValue("fontFolder", self.folder_path)
            for src in sources.ALL:
                self.settings.setValue("use/" + src, src in self.enabled)
            self.start(self.paths)

    def choose_source(self, row, col):
        name = self.names[row]
        choices = self.cache.get(key(name), [])
        if col != 2 or not choices or key(name) in self.local:
            return self.showfiles(row)
        labels = [f"{i+1}. {v[0]}   {v[3]}" for i, v in enumerate(choices)]
        label, ok = QInputDialog.getItem(self, "Source", name, labels, 0, False)
        if ok:
            choices.insert(0, choices.pop(labels.index(label)))
            self.render()

    def start(self, paths):
        if not paths:
            return


        def run():
            scanned = []
            rows, issues, count = scan(paths, scanned)
            local = inventory()
            cat = sources.index(self.enabled, self.folder_path, {key(n) for n in rows}, issues)
            return rows, issues, count, local, cat, scanned

        def done(result):
            self.paths = paths
            self.rows, self.issues, self.count, self.local, self.cache, self.scanned = result
            self.render()
            if self.issues:
                self.hint.setText("Open Notes for scan and source details.")

        self.work("Scanning documents and font folders…", run, done)

    def show_inputs(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Current scan")
        dialog.resize(680, 420)
        layout = QVBoxLayout(dialog)
        from PyQt5.QtWidgets import QPlainTextEdit
        files = QPlainTextEdit()
        files.setReadOnly(True)
        files.setPlainText("Selected files and folders\n" + "\n".join(self.paths)
            + "\n\nFiles scanned\n" + "\n".join(self.scanned))
        layout.addWidget(files)
        dialog.exec_()

    def clear_results(self):
        self.table.clearSelection()
        self.paths = []
        self.scanned = []
        self.rows = {}
        self.local = set()
        self.cache = {}
        self.issues = []
        self.count = 0
        self.render()
        self.summary.setText("Ready to scan")
        self.hint.setText("Drop files or folders here to start another scan.")

    def render(self):
        self.names = sorted(self.rows, key=lambda n: (key(n) in self.local, n.lower()))
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.names))
        missing = available = 0
        for i, n in enumerate(self.names):
            present = key(n) in self.local
            found = not present and key(n) in self.cache
            missing += not present
            available += found
            for j, v in enumerate(
                [
                    n,
                    "Installed" if present else "Not installed",
                    (
                        "Windows"
                        if present
                        else (
                            self.cache[key(n)][0][0] if found else "Manual review"
                        )
                    ),
                    str(len({p for p, k in self.rows[n]})),
                ]
            ):
                item = QTableWidgetItem(v)
                if j == 0 and found:
                    item.setCheckState(Qt.Unchecked)
                if j == 1:
                    item.setForeground(QColor("#a9f2ce" if present else "#ffbf88"))
                self.table.setItem(i, j, item)
        if self.paths:
            self.summary.setText(
                f"{self.count} file{'s' if self.count != 1 else ''}    /    {len(self.names)} faces    /    {missing} not found"
            )
        self.file_strip.setVisible(bool(self.paths))
        titles = [os.path.basename(p) or p for p in self.paths]
        label = "   •   ".join(titles[:2])
        if len(titles) > 2:
            label += f"   +{len(titles)-2} more"
        self.file_label.setText(self.file_label.fontMetrics().elidedText(label, Qt.ElideMiddle, 475))
        self.file_label.setToolTip("\n".join(self.paths[:20]))
        self.clear_button.setEnabled(bool(self.paths))
        self.export.setEnabled(bool(self.names))
        self.notes.setVisible(bool(self.issues))
        self.notes.setText(f"Notes ({len(self.issues)})")
        self.go.setEnabled(bool(available) and os.name == "nt")

    def details(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.names):
            kinds = ", ".join(sorted({v for _, v in self.rows[self.names[r]]}))
            self.hint.setText(kinds + "   ·   Double-click Source to choose a provider")

    def showfiles(self, r):
        n = self.names[r]
        self.message(n, "\n".join(k + "   " + p for p, k in sorted(self.rows[n])))

    def select(self):
        for r in range(len(self.names)):
            item = self.table.item(r, 0)
            if item.data(Qt.CheckStateRole) != None:
                item.setCheckState(Qt.Checked)

    def preview(self):
        r = self.table.currentRow()
        if r < 0:
            return self.message("Preview", "Select an available match first.")
        n = self.names[r]
        if key(n) not in self.cache:
            return self.message("Preview", "Preview requires an available match.")

        def show(data):
            fid = QFontDatabase.addApplicationFontFromData(data[1])
            if fid < 0:
                return self.message("Preview", "Cannot display this face.")
            try:
                family, style = self.cache[key(n)][0][1:3]
                box = QMessageBox(self)
                box.setWindowTitle(n + " — family preview")
                box.setText("Design-a-Sign\nAa Bb Cc   0123456789")
                font = QFont(QFontDatabase.applicationFontFamilies(fid)[0], 26)
                font.setStyleName(style)
                box.findChild(QLabel, "qt_msgbox_label").setStyleSheet(
                    'font-size:32px;font-family:"' + font.family() + '"'
                )
                box.findChild(QLabel, "qt_msgbox_label").setFont(font)
                box.exec_()
            finally:
                QFontDatabase.removeApplicationFont(fid)

        self.work("Verifying font…", lambda: sources.acquire(n, self.cache[key(n)][0]), show)

    def install(self):
        names = [
            n
            for r, n in enumerate(self.names)
            if self.table.item(r, 0).checkState() == Qt.Checked
        ]
        if not names:
            return self.message("Install", "Check at least one font.")
        if len(names) > 30:
            return self.message("Install", "Select up to 30 fonts per batch.")
        if not self.message(
            "Approve installation",
            "Install the following fonts from the listed sources for your Windows account? Variable files can include additional weights.\n\n"
            + "\n".join(n + " — " + self.cache[key(n)][0][0] + (" · " + self.cache[key(n)][0][3] if self.cache[key(n)][0][0] == sources.LOCAL else "") for n in names),
            True,
        ):
            return

        def run():
            local = inventory()
            log = []
            for n in names:
                try:
                    data = sources.acquire(n, self.cache[key(n)][0])
                    provider.install(data, local)
                    log.append(n + " — installed")
                except Exception as e:
                    log.append(n + " — " + str(e))
            return log

        def done(log):
            self.message(
                "Installation results",
                "\n".join(log) + "\n\nRestart design apps to refresh their fonts.",
            )
            self.start(self.paths)

        self.work("Checking and installing approved fonts…", run, done)

    def history(self):
        try:
            items = list(provider.history())
            if not items:
                return self.message("History", "No active Find-a-Font installations.")
            label, ok = QInputDialog.getItem(
                self, "Installation history", "Select a font to remove", items, 0, False
            )
            if ok and self.message("Remove font", "Uninstall " + label + "?", True):
                provider.undo(label)
                self.start(self.paths)
        except Exception as e:
            self.message("History", str(e))

    def report(self):
        path = QFileDialog.getSaveFileName(
            self, "Save report", "Font report.csv", "CSV (*.csv)"
        )[0]
        if path:
            try:
                with open(path, "w", encoding="utf-8-sig", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["Font", "Status", "Source", "Reference", "File"])
                    for r, n in enumerate(self.names):
                        for p, k in sorted(self.rows[n]):
                            writer.writerow(
                                [
                                    (
                                        "'" + s
                                        if s.lstrip().startswith(("=", "+", "-", "@"))
                                        else s
                                    )
                                    for s in [
                                        n,
                                        self.table.item(r, 1).text(),
                                        self.table.item(r, 2).text(),
                                        k,
                                        p,
                                    ]
                                ]
                            )
            except OSError as e:
                self.message("Export", str(e))


if __name__ == "__main__":
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CRAN.FindAFont.Installer")
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.ico"))))
    app.setStyle("Fusion")
    window = Window()
    window.show()
    if "--smoke-test" in sys.argv:
        app.processEvents()
        if window.windowIcon().pixmap(32, 32).isNull():
            sys.exit(4)
        from scan import read
        import psd_tools
        result = list(read(".svg", b'<svg><text font-family="Lato"/></svg>'))
        window.paths = ["sample.pdf"]
        window.count = 1
        window.rows = {"Bungee-Regular": {("sample.pdf", "Embedded")}}
        window.local = set()
        window.cache = sources.index(sources.ALL, "", {"bungee"}, [])
        window.render()
        if not window.credit.openExternalLinks() or window.table.item(0, 2).text() != "Google Fonts":
            sys.exit(2)
        before = list(window.enabled)
        window.select()
        window.clear_button.click()
        if window.table.rowCount() or window.paths or window.enabled != before or window.go.isEnabled():
            sys.exit(3)
        sys.exit(0 if window.isVisible() and result == [("Lato", "Declaration")] else 1)
    sys.exit(app.exec_())
