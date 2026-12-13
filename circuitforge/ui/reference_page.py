"""Reference: every part's numbers, plus how Rust power works."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import components as C
from . import theme

COLUMNS = ["Part", "Category", "Uses", "Makes / stores", "Inputs", "Outputs"]


class ReferencePage(QWidget):
    add_requested = Signal(str)

    def __init__(self):
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        main = QWidget()
        main.setObjectName("body")
        ml = QVBoxLayout(main)
        ml.setContentsMargins(24, 18, 24, 18)
        ml.setSpacing(12)
        head = QHBoxLayout()
        t = QLabel("Part reference")
        t.setObjectName("title")
        head.addWidget(t)
        head.addStretch(1)
        basics = QPushButton("How Rust power works")
        basics.clicked.connect(self.show_basics)
        head.addWidget(basics)
        ml.addLayout(head)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search parts…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.cat = QComboBox()
        self.cat.addItems(["All categories", *C.CATEGORIES])
        self.cat.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.cat)
        ml.addLayout(filters)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.Stretch)
        hh.setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._selected)
        ml.addWidget(self.table, 1)
        src = QLabel("Numbers from the official Rust Wiki, wiki.rustclash.com and the Rustrician wiki, for the game as of late 2026. "
                     "Logic parts use no power since the March 2024 update.")
        src.setObjectName("faint")
        src.setWordWrap(True)
        ml.addWidget(src)
        root.addWidget(main, 1)

        self.details = QFrame()
        self.details.setObjectName("panelRight")
        self.details.setFixedWidth(380)
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        dl.addWidget(self.scroll)
        root.addWidget(self.details)

        self.refresh()
        self.show_basics()

    def refresh(self) -> None:
        q = self.search.text().strip().lower()
        cat = self.cat.currentText()
        parts = [p for p in C.PARTS
                 if (cat == "All categories" or p.category == cat)
                 and (not q or q in p.name.lower() or q in p.description.lower())]
        self.table.setRowCount(len(parts))
        for r, p in enumerate(parts):
            vals = [p.name, p.category, f"{p.consumption} rW" if p.consumption else "–", p.makes or "–",
                    ", ".join(p.inputs) or "–", ", ".join(p.outputs) or "–"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, p.id)
                if c == 1:
                    it.setForeground(Qt.GlobalColor.white)
                    from PySide6.QtGui import QColor
                    it.setForeground(QColor(p.color))
                if c in (2, 3) and v == "–":
                    from PySide6.QtGui import QColor
                    it.setForeground(QColor(theme.FAINT))
                self.table.setItem(r, c, it)
        self.table.resizeRowsToContents()

    def _selected(self) -> None:
        items = self.table.selectedItems()
        if items:
            self.show_part(items[0].data(Qt.UserRole))

    def _host(self) -> QVBoxLayout:
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(20, 18, 20, 20)
        lay.setSpacing(8)
        self.scroll.setWidget(host)
        return lay

    def show_part(self, pid: str) -> None:
        p = C.get(pid)
        lay = self._host()
        chip = QLabel(p.category)
        chip.setObjectName("chip")
        chip.setStyleSheet(theme.chip_style(p.color))
        row = QHBoxLayout()
        row.addWidget(chip)
        row.addStretch(1)
        lay.addLayout(row)
        name = QLabel(p.name)
        name.setObjectName("h2")
        name.setWordWrap(True)
        lay.addWidget(name)
        d = QLabel(p.description)
        d.setWordWrap(True)
        d.setObjectName("muted")
        lay.addWidget(d)

        facts = [("Power use", f"{p.consumption} rW" if p.consumption else "None")]
        if p.max_output:
            facts.append(("Max output", f"{p.max_output} rW"))
        if p.capacity:
            facts.append(("Capacity", f"{p.capacity:,} rWm"))
            facts.append(("Runs 10 rW for", _dur(p.capacity / 10)))
        if p.max_charge:
            facts.append(("Charge input", f"up to about {p.max_charge} rW"))
        facts.append(("Inputs", ", ".join(p.inputs) or "None"))
        facts.append(("Outputs", ", ".join(p.outputs) or "None"))
        if p.passthrough:
            facts.append(("Leftover power", f"{p.outputs[p.pass_out]} passes on what's left after its {p.consumption} rW"))
        if p.other_slots:
            facts.append(("Also has", ", ".join(p.other_slots) + " (not power wires)"))
        lay.addSpacing(4)
        for k, v in facts:
            r = QHBoxLayout()
            kl = QLabel(k)
            kl.setObjectName("muted")
            kl.setFixedWidth(110)
            vl = QLabel(v)
            vl.setWordWrap(True)
            r.addWidget(kl)
            r.addWidget(vl, 1)
            lay.addLayout(r)
        if p.tips:
            lay.addSpacing(6)
            sec = QLabel("TIPS")
            sec.setObjectName("section")
            lay.addWidget(sec)
            for tip in p.tips:
                t = QLabel("• " + tip)
                t.setWordWrap(True)
                lay.addWidget(t)
        lay.addSpacing(8)
        add = QPushButton("Add to editor")
        add.setObjectName("primary")
        add.clicked.connect(lambda: self.add_requested.emit(pid))
        lay.addWidget(add)
        lay.addStretch(1)

    def show_basics(self) -> None:
        self.table.clearSelection()
        lay = self._host()
        t = QLabel("How Rust power works")
        t.setObjectName("h2")
        lay.addWidget(t)
        for title, body in C.BASICS:
            h = QLabel(title)
            h.setStyleSheet(f"font-weight: 700; color: {theme.ACCENT}; margin-top: 6px;")
            lay.addWidget(h)
            b = QLabel(body)
            b.setWordWrap(True)
            b.setObjectName("muted")
            lay.addWidget(b)
        lay.addStretch(1)


def _dur(minutes: float) -> str:
    h = minutes / 60
    if h >= 24:
        return f"{h / 24:.1f} days"
    if h >= 1:
        return f"{h:.1f} hours"
    return f"{minutes:.0f} minutes"
