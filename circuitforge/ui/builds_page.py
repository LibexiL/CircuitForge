"""Premade builds library, plus the user's own saved builds."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import components as C
from ..builds import BUILDS, LIBRARY_CATEGORIES, Build
from ..config import builds_dir
from ..model import FILE_SUFFIX, Circuit, CircuitError
from ..sim import Simulator
from . import theme
from .canvas import CircuitScene, CircuitView

MY_BUILDS = "My builds"
CAT_COLORS = {
    "Base power": "#f2c14e",
    "Defense": "#ff6b6b",
    "Doors & access": "#c8a15a",
    "Lights & automation": "#ffe28a",
    MY_BUILDS: "#4aa8ff",
}


@dataclass
class Entry:
    key: str
    name: str
    category: str
    summary: str
    circuit: Circuit
    build: Build | None = None
    path: Path | None = None
    draw: int = 0
    gen: int = 0
    storage: int = 0

    @classmethod
    def from_build(cls, b: Build) -> "Entry":
        e = cls(b.id, b.name, b.category, b.summary, b.make(), build=b)
        e._stats()
        return e

    @classmethod
    def from_file(cls, path: Path) -> "Entry | None":
        try:
            c = Circuit.load(path)
        except (OSError, CircuitError, KeyError, TypeError, ValueError):
            return None
        e = cls("file:" + str(path), c.name or path.stem, MY_BUILDS, c.description or path.name, c, path=path)
        e._stats()
        return e

    def _stats(self) -> None:
        # Peak draw: every device running. Makes: generators at full output.
        self.draw = sum(n.defn.consumption for n in self.circuit.nodes.values())
        sim = Simulator(self.circuit.copy())
        self.gen = sim.totals.generation_max
        self.storage = sim.totals.capacity


class Card(QFrame):
    clicked = Signal(object)

    def __init__(self, entry: Entry):
        super().__init__()
        self.entry = entry
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        chip = QLabel(entry.category)
        chip.setObjectName("chip")
        chip.setStyleSheet(theme.chip_style(CAT_COLORS.get(entry.category, theme.MUTED)))
        top = QHBoxLayout()
        top.addWidget(chip)
        top.addStretch(1)
        lay.addLayout(top)
        name = QLabel(entry.name)
        name.setStyleSheet("font-size: 14px; font-weight: 700;")
        name.setWordWrap(True)
        lay.addWidget(name)
        summary = QLabel(entry.summary)
        summary.setObjectName("muted")
        summary.setWordWrap(True)
        lay.addWidget(summary, 1)
        bits = [f"{len(entry.circuit.nodes)} parts", f"up to {entry.draw} rW draw"]
        if entry.gen:
            bits.append(f"makes up to {entry.gen} rW")
        foot = QLabel("  ·  ".join(bits))
        foot.setObjectName("faint")
        lay.addWidget(foot)

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.entry)
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.clicked.emit(self.entry)


class BuildsPage(QWidget):
    open_requested = Signal(object, object)  # Circuit, Path | None
    view_mode_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.entries = [Entry.from_build(b) for b in BUILDS]
        self.mine: list[Entry] = []
        self.category = "All"
        self.current: Entry | None = None
        self.cards: list[Card] = []
        self.preview_sim: Simulator | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- left: filters + grid
        main = QWidget()
        main.setObjectName("body")
        ml = QVBoxLayout(main)
        ml.setContentsMargins(24, 18, 24, 0)
        ml.setSpacing(12)
        head = QHBoxLayout()
        t = QLabel("Premade builds")
        t.setObjectName("title")
        head.addWidget(t)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search builds…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self.refresh)
        head.addWidget(self.search)
        ml.addLayout(head)
        sub = QLabel("Working circuits you can open, test and change. Every one is checked against the simulator's Rust rules.")
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        ml.addWidget(sub)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.chip_buttons: dict[str, QPushButton] = {}
        for cat in ["All", *LIBRARY_CATEGORIES, MY_BUILDS]:
            b = QPushButton(cat.replace("&", "&&"))
            b.setObjectName("chipButton")
            b.setCheckable(True)
            b.setChecked(cat == "All")
            b.clicked.connect(lambda _=False, c=cat: self.set_category(c))
            chips.addWidget(b)
            self.chip_buttons[cat] = b
        chips.addStretch(1)
        self.folder_btn = QPushButton("Open builds folder")
        self.folder_btn.setObjectName("link")
        self.folder_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(builds_dir()))))
        chips.addWidget(self.folder_btn)
        ml.addLayout(chips)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid_host.setObjectName("body")
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 4, 0, 24)
        self.grid.setSpacing(12)
        self.scroll.setWidget(self.grid_host)
        ml.addWidget(self.scroll, 1)
        root.addWidget(main, 1)

        # ---- right: details
        self.details = QFrame()
        self.details.setObjectName("panelRight")
        self.details.setFixedWidth(480)
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(0)
        self.preview_scene = CircuitScene(read_only=True)
        self.preview_scene.node_action.connect(self._preview_action)
        self.preview_view = CircuitView(self.preview_scene)
        self.preview_view.setFixedHeight(320)
        dl.addWidget(self.preview_view)
        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(16, 6, 12, 0)
        hint = QLabel("Live preview: double-click parts to try them.")
        hint.setObjectName("faint")
        hint_row.addWidget(hint, 1)
        self.mode_btn = QPushButton("Models")
        self.mode_btn.setCheckable(True)
        self.mode_btn.setToolTip("Show the parts as pictures of the real thing")
        self.mode_btn.clicked.connect(lambda on: self.set_view_mode("models" if on else "panels", emit=True))
        hint_row.addWidget(self.mode_btn)
        dl.addLayout(hint_row)
        self.info_scroll = QScrollArea()
        self.info_scroll.setWidgetResizable(True)
        dl.addWidget(self.info_scroll, 1)
        root.addWidget(self.details)

        self.preview_timer = QTimer(self, interval=100, timeout=self._preview_tick)
        self.preview_timer.start()
        self.reload_mine()
        self.refresh()
        if self.entries:
            self.select(self.entries[0])

    # ------------------------------------------------------------------ data
    def reload_mine(self) -> None:
        folder = builds_dir()
        files = sorted(folder.glob(f"*{FILE_SUFFIX}"), key=lambda p: p.stat().st_mtime, reverse=True)
        self.mine = [e for e in (Entry.from_file(p) for p in files) if e]
        self.chip_buttons[MY_BUILDS].setText(f"{MY_BUILDS} ({len(self.mine)})" if self.mine else MY_BUILDS)

    def set_category(self, cat: str) -> None:
        self.category = cat
        for c, b in self.chip_buttons.items():
            b.setChecked(c == cat)
        if cat == MY_BUILDS:
            self.reload_mine()
        self.refresh()

    def visible_entries(self) -> list[Entry]:
        pool = self.mine if self.category == MY_BUILDS else [
            e for e in self.entries if self.category == "All" or e.category == self.category]
        q = self.search.text().strip().lower()
        if q:
            pool = [e for e in pool if q in e.name.lower() or q in e.summary.lower()
                    or any(q in C.get(p).name.lower() for p in e.circuit.part_counts())]
        return pool

    # ------------------------------------------------------------------ grid
    def refresh(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.cards = []
        entries = self.visible_entries()
        cols = self._columns()
        self._cols = cols
        for i, e in enumerate(entries):
            card = Card(e)
            card.clicked.connect(self.select)
            card.set_selected(self.current is not None and e.key == self.current.key)
            self.grid.addWidget(card, i // cols, i % cols)
            self.cards.append(card)
        if not entries:
            msg = (f"No saved builds yet. Builds you save from the editor land in {builds_dir()}."
                   if self.category == MY_BUILDS else "No builds match.")
            lab = QLabel(msg)
            lab.setObjectName("muted")
            lab.setWordWrap(True)
            self.grid.addWidget(lab, 0, 0)
        for c in range(3):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
        self.grid.setRowStretch(len(entries) // cols + 1, 1)

    def _columns(self) -> int:
        avail = self.width() - self.details.width() - 60
        return max(1, min(3, avail // 320))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._columns() != getattr(self, "_cols", None):
            self.refresh()

    # ------------------------------------------------------------------ details
    def select(self, entry: Entry) -> None:
        self.current = entry
        for c in self.cards:
            c.set_selected(c.entry.key == entry.key)
        circuit = entry.circuit.copy()
        self.preview_sim = Simulator(circuit, seed=1)
        self.preview_scene.load(circuit, self.preview_sim)
        QTimer.singleShot(0, self.preview_view.fit)
        self._fill_info(entry)

    def _fill_info(self, e: Entry) -> None:
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(20, 14, 20, 20)
        lay.setSpacing(8)
        chip = QLabel(e.category)
        chip.setObjectName("chip")
        chip.setStyleSheet(theme.chip_style(CAT_COLORS.get(e.category, theme.MUTED)))
        row = QHBoxLayout()
        row.addWidget(chip)
        row.addStretch(1)
        lay.addLayout(row)
        name = QLabel(e.name)
        name.setObjectName("h2")
        name.setWordWrap(True)
        lay.addWidget(name)
        s = QLabel(e.summary)
        s.setObjectName("muted")
        s.setWordWrap(True)
        lay.addWidget(s)
        btn = QPushButton("Open in editor")
        btn.setObjectName("primary")
        btn.clicked.connect(lambda: self.open_requested.emit(e.circuit.copy(), e.path))
        lay.addWidget(btn)

        stats = QHBoxLayout()
        for label, value in (("Parts", str(len(e.circuit.nodes))), ("Peak draw", f"{e.draw} rW"),
                             ("Generation", f"{e.gen} rW" if e.gen else "–"),
                             ("Storage", f"{e.storage:,} rWm" if e.storage else "–")):
            box = QFrame()
            box.setObjectName("stat")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(10, 6, 10, 6)
            bl.setSpacing(0)
            t = QLabel(label.upper())
            t.setObjectName("section")
            v = QLabel(value)
            v.setStyleSheet("font-weight: 700;")
            bl.addWidget(t)
            bl.addWidget(v)
            stats.addWidget(box)
        lay.addLayout(stats)

        if e.build:
            lay.addSpacing(6)
            lay.addWidget(self._section("How it works"))
            for i, step in enumerate(e.build.steps, 1):
                lab = QLabel(f"<b style='color:{theme.ACCENT}'>{i}.</b>&nbsp; {step}")
                lab.setWordWrap(True)
                lay.addWidget(lab)
            if e.build.notes:
                lay.addSpacing(6)
                lay.addWidget(self._section("Good to know"))
                for note in e.build.notes:
                    lab = QLabel("• " + note)
                    lab.setObjectName("muted")
                    lab.setWordWrap(True)
                    lay.addWidget(lab)
        elif e.path:
            lab = QLabel(str(e.path))
            lab.setObjectName("faint")
            lab.setWordWrap(True)
            lay.addWidget(lab)

        lay.addSpacing(6)
        lay.addWidget(self._section("Parts to craft"))
        for pid, n in sorted(e.circuit.part_counts().items(), key=lambda kv: (C.CATEGORIES.index(C.get(kv[0]).category), C.get(kv[0]).name)):
            if not C.get(pid).calc and C.get(pid).kind == "rf_transmitter":
                name = C.get(pid).name + " (carried)"
            else:
                name = C.get(pid).name
            r = QHBoxLayout()
            r.addWidget(QLabel(name), 1)
            cnt = QLabel(f"×{n}")
            cnt.setObjectName("muted")
            r.addWidget(cnt)
            lay.addLayout(r)
        lay.addStretch(1)
        self.info_scroll.setWidget(host)

    @staticmethod
    def _section(text: str) -> QLabel:
        lab = QLabel(text.upper())
        lab.setObjectName("section")
        return lab

    def set_view_mode(self, mode: str, emit: bool = False) -> None:
        self.mode_btn.setChecked(mode == "models")
        self.preview_scene.set_view_mode(mode)
        QTimer.singleShot(0, self.preview_view.fit)
        if emit:
            self.view_mode_changed.emit(mode)

    def _preview_action(self, nid: str) -> None:
        if self.preview_sim and self.preview_sim.action(nid):
            self.preview_scene.refresh()

    def _preview_tick(self) -> None:
        if self.preview_sim and self.isVisible():
            self.preview_sim.tick(0.1)
            self.preview_scene.refresh()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.preview_view.fit)
        if self.category == MY_BUILDS:
            self.reload_mine()
            self.refresh()
        else:
            old = len(self.mine)
            self.reload_mine()
            if len(self.mine) != old:
                self.refresh()
