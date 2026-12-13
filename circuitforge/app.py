"""Entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from . import __version__
from .config import Settings
from .ui import theme
from .ui.main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LibexiL.CircuitForge")
        except Exception:
            pass

    app = QApplication([sys.argv[0]])
    app.setApplicationName("CircuitForge")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(theme.STYLESHEET)
    app.setWindowIcon(theme.app_icon())

    win = MainWindow(Settings())
    win.show()
    files = [Path(a) for a in args if not a.startswith("-") and Path(a).is_file()]
    if files:
        win.open_file(files[0])
    return app.exec()
