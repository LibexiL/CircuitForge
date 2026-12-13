"""The main window: header tabs over the four pages."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import __version__
from ..budget import from_circuit
from ..config import Settings
from . import theme
from .builds_page import BuildsPage
from .calculator_page import CalculatorPage
from .editor import EditorPage
from .reference_page import ReferencePage

PAGES = ["Editor", "Builds", "Reference", "Calculator"]


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings()
        self.setWindowIcon(theme.app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1100, 680)

        body = QWidget()
        body.setObjectName("body")
        root = QVBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(18, 8, 18, 0)
        hl.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(30))
        hl.addWidget(logo)
        title = QLabel("CircuitForge")
        title.setObjectName("title")
        hl.addWidget(title)
        hl.addSpacing(24)
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        for i, name in enumerate(PAGES):
            b = QPushButton(name)
            b.setObjectName("tab")
            b.setCheckable(True)
            self.tabs.addButton(b, i)
            hl.addWidget(b, 0, Qt.AlignBottom)
        self.tabs.idClicked.connect(self.show_page)
        hl.addStretch(1)
        self.file_label = QLabel()
        self.file_label.setObjectName("muted")
        hl.addWidget(self.file_label)
        ver = QLabel(f"v{__version__}")
        ver.setObjectName("faint")
        hl.addWidget(ver)
        header.setFixedHeight(52)
        root.addWidget(header)

        self.stack = QStackedWidget()
        self.editor = EditorPage(self.settings)
        self.builds = BuildsPage()
        self.reference = ReferencePage()
        self.calculator = CalculatorPage()
        for page in (self.editor, self.builds, self.reference, self.calculator):
            self.stack.addWidget(page)
        root.addWidget(self.stack, 1)
        self.setCentralWidget(body)

        self.editor.title_changed.connect(self._update_title)
        self.editor.browse_builds.connect(lambda: self.show_page(1))
        self.editor.saved.connect(self._saved)
        self.editor.view_mode_changed.connect(self.builds.set_view_mode)
        self.builds.view_mode_changed.connect(self.editor.set_view_mode)
        self.builds.set_view_mode(self.editor.scene.view_mode)
        self.builds.open_requested.connect(self._open_from_library)
        self.reference.add_requested.connect(self._add_from_reference)
        self.calculator.want_editor_build.connect(
            lambda: self.calculator.load_input(from_circuit(self.editor.circuit)))

        geo = self.settings.get("geometry")
        if geo:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
            except Exception:
                pass
        self.show_page(0)
        self._update_title()

    def show_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.tabs.button(index).setChecked(True)

    def open_file(self, path: Path) -> None:
        if self.editor.open_path(path):
            self.show_page(0)

    def _open_from_library(self, circuit, path) -> None:
        if self.editor.open_circuit(circuit, path):
            self.show_page(0)

    def _add_from_reference(self, pid: str) -> None:
        self.show_page(0)
        self.editor.add_at_center(pid)

    def _saved(self) -> None:
        self.builds.reload_mine()
        self.builds.refresh()

    def _update_title(self) -> None:
        name = self.editor.window_title()
        self.setWindowTitle(f"{name} — CircuitForge")
        self.file_label.setText(name)

    def closeEvent(self, e):
        if not self.editor.confirm_discard():
            e.ignore()
            return
        self.settings.set("geometry", bytes(self.saveGeometry().toBase64()).decode())
        super().closeEvent(e)
