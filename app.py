import sys, os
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
import provider, sources, fontsearch, fontzip
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QListWidget, QListWidgetItem, QPlainTextEdit
from PyQt5.QtCore import QTimer, QStringListModel
from PyQt5.QtWidgets import QCompleter, QLineEdit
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
        button(top, "Installed fonts", self.history)
        button(top, "Font source settings", self.configure)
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
        self.directory = None
        self.lookup_job = None
        self.generation = 0
        self.manual = []
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search fonts by name…")
        self.search.setAccessibleName("Search fonts by name")
        self.search.setMaxLength(120)
        self.search.setClearButtonEnabled(True)
        self.matches = QStringListModel(self)
        self.complete = QCompleter(self.matches, self)
        self.complete.setWidget(self.search)
        self.complete.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        self.complete.setMaxVisibleItems(8)
        self.complete.popup().setStyleSheet("QListView {background:#202938;color:#edf4ff;border:1px solid #567481;font-size:15px} QListView::item {padding:7px} QListView::item:selected {background:#a9f2ce;color:#11231d}")
        self.complete.activated[str].connect(self.add_font)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.suggest)
        self.search.textChanged.connect(self.typing)
        search_row = bar()
        search_row.addWidget(self.search, 1)
        self.dafont = button(search_row, "Search DaFont", self.search_dafont)
        self.dafont.setToolTip("Search DaFont in your browser using the typed name or selected row")
        button(search_row, "Import font ZIP", self.import_zip)
        self.file_strip = QWidget()
        strip = QHBoxLayout(self.file_strip)
        strip.setContentsMargins(0, 0, 0, 0)
        self.viewing = QLabel("Viewing")
        strip.addWidget(self.viewing)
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
        self.dafont.setVisible(self.settings.value("dafont", True, type=bool))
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
        for i, w in enumerate([172, 190, 80], 1):
            self.table.setColumnWidth(i, w)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.details)
        self.table.cellDoubleClicked.connect(self.choose_source)
        self.hint = QLabel("Select a row for details. Double-click to see every file.")
        self.hint.setTextFormat(Qt.PlainText)
        layout.addWidget(self.hint)
        actions = bar()
        self.select_all = button(actions, "Select all available", self.select)
        self.table.itemChanged.connect(self.update_checks)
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
        footer.addWidget(QLabel("v0.10  ·  merry-christmas-mom!"))
        self.setStyleSheet("""
  QWidget {background:#12151c;color:#d8dce6;font:14px "Segoe UI","DejaVu Sans"}
  QLineEdit {padding:10px 14px;border:1px solid #536274;border-radius:7px;background:#191e28;color:#fafaff;font-size:15px}
  QLineEdit:focus {border-color:#a9f2ce}
  #title {font-size:25px;font-weight:bold;color:#fafaff}
  #drop {border:1px dashed #627a81;border-radius:12px;background:#19232a}
  #drop QLabel {background:transparent}
  QPushButton {background:#29313e;border:1px solid #394350;padding:10px 15px;border-radius:7px;font-weight:bold}
  QPushButton:hover {background:#384558}
  QPushButton#primary {background:#a9f2ce;color:#10261d;border:none}
  QPushButton#primary:hover {background:#c4ffe3}
  QPushButton:disabled,QPushButton#primary:disabled {background:#232832;color:#88909e}
  QTableWidget {background:#191e28;border:1px solid #303744;gridline-color:#2b333e;selection-background-color:#304254;selection-color:white}
  QTableWidget::indicator, QCheckBox::indicator {width:17px;height:17px}
  QTableWidget::indicator:unchecked, QCheckBox::indicator:unchecked {background:#283546;border:2px solid #c0d4ea;border-radius:4px}
  QTableWidget::indicator:unchecked:hover, QCheckBox::indicator:unchecked:hover {background:#385455;border:2px solid #a9f2ce}
  QTableWidget::item {padding:6px}
  QHeaderView::section {background:#242c39;color:#bdc9de;border:none;padding:10px;font-weight:bold}
  """)
        self.render()

    def typing(self, text):
        self.complete.popup().hide()
        self.delay.stop()
        if text.strip():
            self.delay.start(100)
        else:
            self.hint.setText("Select a row for details. Double-click a source to change it.")

    def suggest(self):
        if self.busy or not self.search.text().strip() or not self.search.hasFocus():
            return
        if self.directory is None:
            self.hint.setText("Reading installed fonts and available sources…")
            if self.lookup_job:
                return
            enabled, folder = list(self.enabled), self.folder_path
            self.lookup_generation = self.generation
            self.lookup_job = Job(lambda: fontsearch.build(enabled, folder))
            self.lookup_job.finishedWork.connect(self.index_ready)
            self.lookup_job.start()
            return
        labels, _, _, notes = self.directory
        choices = fontsearch.suggest(self.search.text(), labels)
        self.matches.setStringList([labels[a][1] for a in choices])
        if choices:
            self.hint.setText("Choose a font with the arrow keys and Enter, or click a suggestion.")
            self.complete.complete()
            self.complete.popup().setCurrentIndex(self.complete.completionModel().index(0, 0))
        else:
            self.hint.setText(notes[0] if notes else "No close matches. Try a shorter name or check Font source settings.")

    def index_ready(self, result):
        self.lookup_job.wait()
        self.lookup_job = None
        if self.lookup_generation == self.generation:
            if isinstance(result, Exception):
                self.hint.setText("Font search unavailable — " + str(result))
                return
            self.directory = result
        self.suggest()

    def add_font(self, name):
        if self.directory is None or not name:
            return
        labels, local, options, notes = self.directory
        alias = key(name)
        if alias not in labels or labels[alias][1] != name:
            return
        checked = {item.text() for item in self.selectable() if item.checkState() == Qt.Checked}
        self.search.clear()
        self.local = local
        self.issues.extend(n for n in notes if n not in self.issues)
        existing = next((n for n in self.names if key(n) == alias), None)
        if existing is None:
            self.manual.append(name)
            self.rows[name] = set()
            if alias in options:
                self.cache[alias] = list(options[alias])
            self.render()
            for item in self.selectable():
                if item.text() in checked:
                    item.setCheckState(Qt.Checked)
        self.table.selectRow(self.names.index(existing or name))

    def refresh_results(self):
        self.directory = None
        self.generation += 1
        self.start(self.paths, list(self.manual))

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
        if self.busy or self.lookup_job:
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

    def search_dafont(self):
        term = self.search.text().strip()
        row = self.table.currentRow()
        if not term and 0 <= row < len(self.names):
            term = fontzip.family_name(self.names[row])
        query, ok = QInputDialog.getText(
            self, "Search DaFont", "Font name to send to DaFont in your browser:", text=term
        )
        if not ok or not query.strip():
            return
        try:
            url = fontzip.search_url(query)
        except ValueError as exc:
            return self.message("Search DaFont", str(exc))
        if not QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii"))):
            return self.message("Search DaFont", "Could not open the browser.")
        self.hint.setText("Check the author’s terms, then use Import font ZIP to open your download.")

    def import_zip(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a trusted font download", str(Path.home() / "Downloads"), "Font ZIP (*.zip)"
        )
        if path:
            self.work("Reading font files and license notes…",
                      lambda: (*fontzip.read_archive(path), inventory()), self.review_zip)

    def review_zip(self, result):
        fonts, notes, installed = result
        dialog = QDialog(self)
        dialog.setWindowTitle("Review downloaded fonts")
        dialog.resize(700, 540)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Choose fonts to install from this ZIP"))
        choices = QListWidget()
        choices.setStyleSheet("QListWidget::item {padding:7px} QListWidget::indicator:unchecked {background:#283546;border:2px solid #c0d4ea;width:16px;height:16px}")
        for filename, (ps, _, aliases) in fonts:
            exists = bool(aliases & installed)
            item = QListWidgetItem(ps + "    ·    " + filename + ("    ·    Already installed" if exists else ""))
            if exists:
                item.setFlags(Qt.NoItemFlags)
            else:
                item.setCheckState(Qt.Unchecked)
            choices.addItem(item)
        layout.addWidget(choices)
        notice = QLabel("Read the author’s terms. Personal-use-only fonts require separate permission for commercial signs.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(notes)
        layout.addWidget(text)
        allowed = QCheckBox("I trust this download and have permission for my intended use.")
        layout.addWidget(allowed)
        actions = QDialogButtonBox(QDialogButtonBox.Cancel)
        install = actions.addButton("Install selected", QDialogButtonBox.AcceptRole)
        install.setEnabled(False)
        def selected():
            return [data for i, (_, data) in enumerate(fonts)
                    if choices.item(i).checkState() == Qt.Checked]
        def update():
            install.setEnabled(allowed.isChecked() and bool(selected()))
        choices.itemChanged.connect(update)
        allowed.toggled.connect(update)
        actions.accepted.connect(dialog.accept)
        actions.rejected.connect(dialog.reject)
        layout.addWidget(actions)
        approved = selected() if dialog.exec_() else []
        dialog.deleteLater()
        if not approved:
            return
        if len(approved) > 30:
            return self.message("Install", "Choose up to 30 fonts at a time.")
        if not self.message("Approve installation", "Install for your Windows account?\n\n" +
                            "\n".join(data[0] for data in approved), True):
            return
        def run():
            local = inventory()
            log = []
            for data in approved:
                try:
                    provider.install(data, local)
                    log.append(data[0] + " — installed")
                except Exception as exc:
                    log.append(data[0] + " — " + str(exc))
            return log
        def done(log):
            self.message("Installation results", "\n".join(log) + "\n\nReopen design apps to refresh fonts.")
            self.refresh_results()
        self.work("Installing approved fonts…", run, done)

    def configure(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Font source settings")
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
        web = QCheckBox("Show DaFont browser search (manual download)")
        web.setChecked(not self.dafont.isHidden())
        layout.addWidget(web)
        actions = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        actions.accepted.connect(dialog.accept)
        actions.rejected.connect(dialog.reject)
        layout.addWidget(actions)
        if dialog.exec_():
            self.settings.setValue("dafont", web.isChecked())
            self.dafont.setVisible(web.isChecked())
            self.enabled = [src for src, box in checks.items() if box.isChecked()]
            self.folder_path = path.text()
            self.settings.setValue("fontFolder", self.folder_path)
            for src in sources.ALL:
                self.settings.setValue("use/" + src, src in self.enabled)
            self.refresh_results()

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

    def start(self, paths, manual=None):
        manual = manual or []
        self.search.clear()
        if not paths and not manual:
            return


        def run():
            scanned = []
            rows, issues, count = scan(paths, scanned)
            for name in manual:
                rows.setdefault(name, set())
            local = inventory()
            cat = sources.index(self.enabled, self.folder_path, {key(n) for n in rows}, issues)
            return rows, issues, count, local, cat, scanned

        def done(result):
            self.manual = manual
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
        self.search.clear()
        self.manual = []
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
        self.table.blockSignals(True)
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
                    "✓  Installed" if present else "○  Not installed",
                    (
                        "Windows"
                        if present
                        else (
                            self.cache[key(n)][0][0] if found else "Manual review"
                        )
                    ),
                    str(len({p for p, k in self.rows[n]})) if self.rows[n] else "—",
                ]
            ):
                item = QTableWidgetItem(v)
                if j == 0 and found:
                    item.setCheckState(Qt.Unchecked)
                item.setBackground(QColor("#172925" if present else "#2a2323"))
                if j == 1:
                    item.setForeground(QColor("#a9f2ce" if present else "#ffbf88"))
                    status_font = item.font()
                    status_font.setBold(True)
                    item.setFont(status_font)
                self.table.setItem(i, j, item)
        if self.paths:
            self.summary.setText(
                f"{self.count} file{'s' if self.count != 1 else ''}    /    {len(self.names)} faces    /    {missing} not found"
            )
        elif self.manual:
            self.summary.setText(f"{len(self.names)} selected by name    /    {missing} not installed")
        self.file_strip.setVisible(bool(self.paths or self.manual))
        self.file_list.setVisible(bool(self.paths))
        self.viewing.setText("Viewing" if self.paths else "Search")
        titles = [os.path.basename(p) or p for p in self.paths] or self.manual
        label = "   •   ".join(titles[:2])
        if len(titles) > 2:
            label += f"   +{len(titles)-2} more"
        self.file_label.setText(self.file_label.fontMetrics().elidedText(label, Qt.ElideMiddle, 475))
        self.file_label.setToolTip("\n".join(self.paths[:20]))
        self.clear_button.setEnabled(bool(self.paths or self.manual))
        self.notes.setVisible(bool(self.issues))
        self.notes.setText(f"Notes ({len(self.issues)})")
        self.table.blockSignals(False)
        self.update_checks()

    def details(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.names):
            kinds = ", ".join(sorted({v for _, v in self.rows[self.names[r]]})) or "Added by name"
            self.hint.setText(kinds + "   ·   Double-click Source to choose a provider")

    def showfiles(self, r):
        n = self.names[r]
        self.message(n, "\n".join(k + "   " + p for p, k in sorted(self.rows[n])) or "Added by name.")

    def selectable(self):
        items = [self.table.item(i, 0) for i in range(self.table.rowCount())]
        return [item for item in items if item and item.data(Qt.CheckStateRole) is not None]

    def update_checks(self):
        items = self.selectable()
        count = sum(item.checkState() == Qt.Checked for item in items)
        self.select_all.setEnabled(bool(items))
        self.select_all.setText("Deselect all" if items and count == len(items) else "Select all available")
        self.go.setText(f"Install selected ({count})" if count else "Install selected")
        self.go.setEnabled(bool(count) and os.name == "nt")

    def select(self):
        items = self.selectable()
        target = Qt.Unchecked if all(i.checkState() == Qt.Checked for i in items) else Qt.Checked
        self.table.blockSignals(True)
        for item in items:
            item.setCheckState(target)
        self.table.blockSignals(False)
        self.update_checks()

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
            self.refresh_results()

        self.work("Checking and installing approved fonts…", run, done)

    def history(self):
        try:
            items = provider.history()
        except Exception as exc:
            return self.message("Installed fonts", str(exc))
        dialog = QDialog(self)
        dialog.setWindowTitle("Installed fonts")
        dialog.resize(750, 410)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Fonts currently installed by Find-a-Font for this Windows account"))
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["Typeface", "Format", "Installed", "Action"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.setColumnWidth(1, 90)
        table.setColumnWidth(2, 130)
        table.setColumnWidth(3, 110)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(50)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(table)
        status = QLabel()
        layout.addWidget(status)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        changed = False

        def remove(label, action):
            nonlocal changed
            name = label.rsplit(" (", 1)[0]
            if not self.message("Remove font", f"Remove {name} from your Windows account? Documents that use this font may look different.", True):
                return
            try:
                provider.undo(label)
            except Exception as exc:
                return self.message("Removal failed", str(exc))
            changed = True
            for row in range(table.rowCount()):
                if table.cellWidget(row, 3) is action:
                    table.removeRow(row)
                    break
            status.setText("Removed. Reopen design apps to refresh their fonts.")

        from datetime import datetime
        for label, path in sorted(items.items(), key=lambda item: item[0].casefold()):
            row = table.rowCount()
            table.insertRow(row)
            try:
                date = datetime.fromtimestamp(path.stat().st_ctime).strftime("%Y-%m-%d")
            except OSError:
                date = "Unknown"
            for col, value in enumerate([label.rsplit(" (", 1)[0], path.suffix[1:].upper(), date]):
                item = QTableWidgetItem(value)
                item.setToolTip(str(path))
                table.setItem(row, col, item)
            action = QPushButton("Remove")
            action.setAutoDefault(False)
            action.clicked.connect(lambda checked=False, name=label, btn=action: remove(name, btn))
            table.setCellWidget(row, 3, action)
        if not items:
            status.setText("No fonts installed through Find-a-Font yet.")
        dialog.exec_()
        dialog.deleteLater()
        if changed:
            self.refresh_results()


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
        window.directory = fontsearch.build([sources.GOOGLE], "")
        labels = window.directory[0]
        if "bungee" not in fontsearch.suggest("BunGee", labels) or "montserrat" not in fontsearch.suggest("Monsterrat", labels):
            sys.exit(7)
        window.add_font(labels["bungee"][1])
        if len(window.names) != 1 or window.paths:
            sys.exit(8)
        window.clear_results()
        window.paths = ["sample.pdf"]
        window.count = 1
        window.rows = {"Bungee-Regular": {("sample.pdf", "Embedded")}}
        window.local = set()
        window.cache = sources.index(sources.ALL, "", {"bungee"}, [])
        window.render()
        if not window.credit.openExternalLinks() or window.table.item(0, 2).text() != "Google Fonts":
            sys.exit(2)
        before = list(window.enabled)
        window.select_all.click()
        if window.select_all.text() != "Deselect all" or not window.go.text().endswith("(1)"):
            sys.exit(5)
        window.select_all.click()
        if window.selectable()[0].checkState() != Qt.Unchecked:
            sys.exit(6)
        window.clear_button.click()
        if window.table.rowCount() or window.paths or window.enabled != before or window.go.isEnabled():
            sys.exit(3)
        sys.exit(0 if window.isVisible() and result == [("Lato", "Declaration")] else 1)
    sys.exit(app.exec_())
