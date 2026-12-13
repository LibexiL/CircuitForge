"""Power budget calculator: count your devices, generators and batteries, and see if it holds up overnight."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from .. import components as C
from ..budget import Budget, BudgetInput, compute
from ..sim import format_minutes
from . import theme

GEN_DEFAULT_PCT = {"solar_panel": 60, "wind_turbine": 50, "small_generator": 100, "water_wheel": 100}
GEN_HELP = {
    "solar_panel": "Panels rarely face the sun all day. 50-70% is a fair daytime average.",
    "wind_turbine": "Wind changes all the time. Around 50% is typical for a turbine 3-4 floors up.",
    "small_generator": "100% while it has fuel and is switched on.",
    "water_wheel": "Depends on the river's flow.",
}
VERDICTS = {
    "sustainable": ("Runs forever", theme.GOOD, "Generation keeps up day and night."),
    "survives": ("Makes it through the night", theme.WARN, "But the batteries slowly drain over several days."),
    "short": ("Not enough power", theme.BAD, "Something will switch off."),
    "no-power": ("No power source", theme.BAD, "Add a generator or battery."),
    "idle": ("Add some devices", theme.MUTED, "Set how many of each device you plan to run."),
}


def _spin(maximum: int, value: int = 0, suffix: str = "") -> QSpinBox:
    s = QSpinBox()
    s.setRange(0, maximum)
    s.setValue(value)
    s.setSuffix(suffix)
    s.setFixedWidth(90)
    return s


def _table(cols: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.verticalHeader().hide()
    t.setSelectionMode(QAbstractItemView.NoSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setShowGrid(False)
    t.setFocusPolicy(Qt.NoFocus)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(cols)):
        t.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeToContents)
    t.verticalHeader().setDefaultSectionSize(36)
    return t


class CalculatorPage(QWidget):
    want_editor_build = Signal()

    def __init__(self):
        super().__init__()
        self.dev_spins: dict[str, QSpinBox] = {}
        self.dev_rows: dict[str, int] = {}
        self.gen_spins: dict[str, tuple[QSpinBox, QSpinBox]] = {}
        self.bat_spins: dict[str, QSpinBox] = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        left = QWidget()
        left.setObjectName("body")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(24, 18, 24, 18)
        ll.setSpacing(10)
        head = QHBoxLayout()
        t = QLabel("Power calculator")
        t.setObjectName("title")
        head.addWidget(t)
        head.addStretch(1)
        use = QPushButton("Use the build in the editor")
        use.clicked.connect(self.want_editor_build.emit)
        clear = QPushButton("Clear")
        clear.clicked.connect(self.clear)
        head.addWidget(use)
        head.addWidget(clear)
        ll.addLayout(head)
        sub = QLabel("Count what you plan to run, and see whether your power keeps up through a full day and night.")
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        ll.addWidget(sub)

        cols = QHBoxLayout()
        cols.setSpacing(16)

        # devices
        dev_col = QVBoxLayout()
        dev_col.addWidget(self._section("Devices"))
        f = QHBoxLayout()
        self.dev_search = QLineEdit()
        self.dev_search.setPlaceholderText("Search devices…")
        self.dev_search.setClearButtonEnabled(True)
        self.only_used = QCheckBox("Only ones in use")
        f.addWidget(self.dev_search, 1)
        f.addWidget(self.only_used)
        dev_col.addLayout(f)
        self.dev_table = _table(["Device", "Uses", "How many", "Total"])
        parts = sorted([p for p in C.PARTS if p.consumption > 0 and p.calc],
                       key=lambda p: (C.CATEGORIES.index(p.category), p.name))
        self.dev_table.setRowCount(len(parts))
        for r, p in enumerate(parts):
            name = QTableWidgetItem(p.name)
            name.setToolTip(p.description)
            self.dev_table.setItem(r, 0, name)
            use_it = QTableWidgetItem(f"{p.consumption} rW")
            use_it.setForeground(QColor(theme.MUTED))
            self.dev_table.setItem(r, 1, use_it)
            sp = _spin(99)
            sp.valueChanged.connect(self.recalc)
            self.dev_table.setCellWidget(r, 2, sp)
            self.dev_table.setItem(r, 3, QTableWidgetItem(""))
            self.dev_spins[p.id] = sp
            self.dev_rows[p.id] = r
        self.dev_search.textChanged.connect(self._filter)
        self.only_used.toggled.connect(self._filter)
        dev_col.addWidget(self.dev_table, 1)
        cols.addLayout(dev_col, 3)

        # sources
        src_col = QVBoxLayout()
        src_col.addWidget(self._section("Generators"))
        self.gen_table = _table(["Source", "How many", "Average output"])
        gens = [p for p in C.PARTS if p.kind in C.GENERATOR_KINDS and p.calc]
        self.gen_table.setRowCount(len(gens))
        for r, p in enumerate(gens):
            it = QTableWidgetItem(f"{p.name}  ({p.makes})")
            it.setToolTip(GEN_HELP.get(p.id, ""))
            self.gen_table.setItem(r, 0, it)
            q = _spin(99)
            pct = _spin(100, GEN_DEFAULT_PCT.get(p.id, 100), "%")
            pct.setToolTip(GEN_HELP.get(p.id, ""))
            q.valueChanged.connect(self.recalc)
            pct.valueChanged.connect(self.recalc)
            self.gen_table.setCellWidget(r, 1, q)
            self.gen_table.setCellWidget(r, 2, pct)
            self.gen_spins[p.id] = (q, pct)
        self.gen_table.setFixedHeight(40 + 36 * len(gens))
        src_col.addWidget(self.gen_table)

        src_col.addSpacing(6)
        src_col.addWidget(self._section("Batteries"))
        self.bat_table = _table(["Battery", "How many"])
        bats = [p for p in C.PARTS if p.kind == "battery"]
        self.bat_table.setRowCount(len(bats))
        for r, p in enumerate(bats):
            self.bat_table.setItem(r, 0, QTableWidgetItem(f"{p.name}  ({p.makes})"))
            q = _spin(20)
            q.valueChanged.connect(self.recalc)
            self.bat_table.setCellWidget(r, 1, q)
            self.bat_spins[p.id] = q
        self.bat_table.setFixedHeight(40 + 36 * len(bats))
        src_col.addWidget(self.bat_table)

        src_col.addSpacing(6)
        src_col.addWidget(self._section("Your server"))
        cyc = QHBoxLayout()
        self.day = _spin(600, 45, " min day")
        self.night = _spin(600, 15, " min night")
        self.day.setFixedWidth(130)
        self.night.setFixedWidth(130)
        self.day.valueChanged.connect(self.recalc)
        self.night.valueChanged.connect(self.recalc)
        cyc.addWidget(self.day)
        cyc.addWidget(self.night)
        cyc.addStretch(1)
        src_col.addLayout(cyc)
        hint = QLabel("Vanilla servers run about 45 minutes of day and 15 of night. Modded servers may differ.")
        hint.setObjectName("faint")
        hint.setWordWrap(True)
        src_col.addWidget(hint)
        src_col.addStretch(1)
        cols.addLayout(src_col, 2)
        ll.addLayout(cols, 1)
        root.addWidget(left, 1)

        # results
        right = QFrame()
        right.setObjectName("panelRight")
        right.setFixedWidth(360)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        rl.addWidget(scroll)
        host = QWidget()
        self.res = QVBoxLayout(host)
        self.res.setContentsMargins(20, 18, 20, 20)
        self.res.setSpacing(10)
        scroll.setWidget(host)

        self.verdict = QLabel()
        self.verdict.setObjectName("big")
        self.verdict.setWordWrap(True)
        self.verdict_sub = QLabel()
        self.verdict_sub.setObjectName("muted")
        self.verdict_sub.setWordWrap(True)
        self.res.addWidget(self.verdict)
        self.res.addWidget(self.verdict_sub)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.vals: dict[str, QLabel] = {}
        keys = [("draw", "Devices use"), ("gen_day", "Day generation"), ("gen_night", "Night generation"),
                ("storage", "Battery storage"), ("bat_out", "Battery output"), ("night_need", "One night needs"),
                ("day_store", "One day refills"), ("runtime", "Batteries alone last"), ("full", "Empty to full")]
        for i, (k, label) in enumerate(keys):
            box = QFrame()
            box.setObjectName("stat")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(10, 6, 10, 6)
            bl.setSpacing(0)
            t = QLabel(label.upper())
            t.setObjectName("section")
            v = QLabel("–")
            v.setStyleSheet("font-size: 14px; font-weight: 700;")
            bl.addWidget(t)
            bl.addWidget(v)
            self.vals[k] = v
            grid.addWidget(box, i // 2, i % 2)
        self.res.addLayout(grid)
        self.notes = QLabel()
        self.notes.setWordWrap(True)
        self.notes.setObjectName("muted")
        self.res.addWidget(self.notes)
        self.res.addStretch(1)
        root.addWidget(right)
        self.recalc()

    @staticmethod
    def _section(text: str) -> QLabel:
        lab = QLabel(text.upper())
        lab.setObjectName("section")
        return lab

    def _filter(self) -> None:
        q = self.dev_search.text().strip().lower()
        only = self.only_used.isChecked()
        for pid, r in self.dev_rows.items():
            p = C.get(pid)
            show = (not q or q in p.name.lower() or q in p.category.lower()) and (not only or self.dev_spins[pid].value())
            self.dev_table.setRowHidden(r, not show)

    def current_input(self) -> BudgetInput:
        return BudgetInput(
            {pid: s.value() for pid, s in self.dev_spins.items() if s.value()},
            {pid: (q.value(), pct.value()) for pid, (q, pct) in self.gen_spins.items() if q.value()},
            {pid: s.value() for pid, s in self.bat_spins.items() if s.value()},
            self.day.value(), self.night.value())

    def load_input(self, b: BudgetInput) -> None:
        widgets = [*self.dev_spins.values(), *self.bat_spins.values(), *[w for pair in self.gen_spins.values() for w in pair]]
        for w in widgets:
            w.blockSignals(True)
        for pid, s in self.dev_spins.items():
            s.setValue(b.devices.get(pid, 0))
        for pid, (q, pct) in self.gen_spins.items():
            if pid in b.generators:
                q.setValue(b.generators[pid][0])
                pct.setValue(b.generators[pid][1])
            else:
                q.setValue(0)
        for pid, s in self.bat_spins.items():
            s.setValue(b.batteries.get(pid, 0))
        for w in widgets:
            w.blockSignals(False)
        self.only_used.setChecked(bool(b.devices))
        self._filter()
        self.recalc()

    def clear(self) -> None:
        self.load_input(BudgetInput({}, {}, {}))
        self.only_used.setChecked(False)

    def recalc(self) -> None:
        b = compute(self.current_input())
        for pid, r in self.dev_rows.items():
            n = self.dev_spins[pid].value()
            item = self.dev_table.item(r, 3)
            item.setText(f"{n * C.get(pid).consumption} rW" if n else "")
        title, color, sub = VERDICTS[b.verdict]
        self.verdict.setText(title)
        self.verdict.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {color};")
        self.verdict_sub.setText(sub)
        v = self.vals
        v["draw"].setText(f"{b.draw} rW")
        v["gen_day"].setText(f"{b.gen_day:.0f} rW")
        v["gen_night"].setText(f"{b.gen_night:.0f} rW")
        v["storage"].setText(f"{b.storage:,} rWm" if b.storage else "–")
        v["bat_out"].setText(f"{b.battery_out} rW max" if b.storage else "–")
        v["night_need"].setText(f"{b.night_need:,.0f} rWm" if b.night_need else "Nothing")
        v["day_store"].setText(f"{b.day_store:,.0f} rWm" if b.storage else "–")
        v["runtime"].setText(format_minutes(b.runtime_min) if b.runtime_min is not None else "–")
        v["full"].setText(format_minutes(b.full_charge_min) if b.full_charge_min is not None else "–")
        self.notes.setText("\n\n".join(b.notes))
