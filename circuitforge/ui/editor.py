"""The editor page: parts list, canvas, inspector and live power readout."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QMimeData, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QDrag, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QSizePolicy, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import components as C
from ..config import Settings, builds_dir
from ..model import FILE_SUFFIX, Circuit, CircuitError
from ..sim import Simulator, format_minutes
from . import theme
from .canvas import PART_MIME, CircuitScene, CircuitView, NodeItem, WireItem

SPEEDS = [("Paused", 0), ("1×", 1), ("10×", 10), ("60×", 60), ("600×", 600)]
TICK_MS = 100


def _section(text: str) -> QLabel:
    lab = QLabel(text.upper())
    lab.setObjectName("section")
    return lab


def _muted(text: str, wrap: bool = True) -> QLabel:
    lab = QLabel(text)
    lab.setObjectName("muted")
    lab.setWordWrap(wrap)
    return lab


# ====================================================================== parts list
class PartsTree(QTreeWidget):
    add_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setHeaderHidden(True)
        self.setIndentation(12)
        self.setDragEnabled(True)
        self.setDragDropMode(QTreeWidget.DragOnly)
        self.setRootIsDecorated(False)
        self.itemDoubleClicked.connect(self._double)
        self.populate("")

    def populate(self, query: str) -> None:
        self.clear()
        q = query.strip().lower()
        for cat, parts in C.by_category().items():
            matches = [p for p in parts if not q or q in p.name.lower() or q in p.category.lower()]
            if not matches:
                continue
            head = QTreeWidgetItem([cat])
            head.setFlags(Qt.ItemIsEnabled)
            f = head.font(0)
            f.setBold(True)
            head.setFont(0, f)
            head.setForeground(0, Qt.GlobalColor.gray)
            self.addTopLevelItem(head)
            for p in matches:
                it = QTreeWidgetItem([p.name])
                it.setData(0, Qt.UserRole, p.id)
                use = f"uses {p.consumption} rW" if p.consumption else (p.makes or "uses no power")
                it.setToolTip(0, f"{p.name} · {use}\n{p.description}")
                head.addChild(it)
            head.setExpanded(True)

    def _double(self, item, _col):
        pid = item.data(0, Qt.UserRole)
        if pid:
            self.add_requested.emit(pid)

    def startDrag(self, actions):
        item = self.currentItem()
        pid = item.data(0, Qt.UserRole) if item else None
        if not pid:
            return
        mime = QMimeData()
        mime.setData(PART_MIME, QByteArray(pid.encode()))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


# ====================================================================== inspector
class Inspector(QFrame):
    action_requested = Signal(str)
    param_changed = Signal(str, str)   # node id, param key
    label_changed = Signal(str)
    info_changed = Signal()
    delete_requested = Signal()

    def __init__(self, editor: "EditorPage"):
        super().__init__()
        self.editor = editor
        self.setObjectName("panelRight")
        self.setFixedWidth(300)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        outer.addWidget(self.scroll)
        self.kind = None
        self.target = None
        self.live: dict[str, QLabel] = {}
        self.charge_bar: QProgressBar | None = None
        self.show_none()

    def _fresh(self) -> QVBoxLayout:
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(8)
        self.scroll.setWidget(host)
        self.live = {}
        self.charge_bar = None
        return lay

    # ---------------- nothing selected: the build itself
    def show_none(self) -> None:
        self.kind, self.target = None, None
        lay = self._fresh()
        lay.addWidget(_section("Build"))
        name = QLineEdit(self.editor.circuit.name)
        name.setPlaceholderText("Build name")
        name.textEdited.connect(self._name_edited)
        lay.addWidget(name)
        desc = QPlainTextEdit(self.editor.circuit.description)
        desc.setPlaceholderText("Notes about this build")
        desc.setFixedHeight(90)
        desc.textChanged.connect(lambda: self._desc_edited(desc.toPlainText()))
        lay.addWidget(desc)
        lay.addSpacing(6)
        lay.addWidget(_section("Parts"))
        counts = self.editor.circuit.part_counts()
        if counts:
            for pid, n in sorted(counts.items(), key=lambda kv: C.get(kv[0]).name):
                row = QHBoxLayout()
                row.addWidget(QLabel(C.get(pid).name), 1)
                row.addWidget(QLabel(f"×{n}"))
                lay.addLayout(row)
        else:
            lay.addWidget(_muted("No parts yet."))
        lay.addSpacing(6)
        lay.addWidget(_section("How to use"))
        for line in ("Drag parts in from the list on the left.",
                     "Drag from an output dot (right side) to an input dot (left side) to wire them.",
                     "Drag a wire's end away to unplug it. Each slot takes one wire, just like in game.",
                     "Double-click a part to use it: flip a switch, press a button, trigger a sensor.",
                     "Right-click for more. Delete removes the selection. Middle-drag pans, the wheel zooms."):
            lay.addWidget(_muted("• " + line))
        lay.addStretch(1)

    def _name_edited(self, text: str) -> None:
        self.editor.circuit.name = text.strip() or "Untitled build"
        self.info_changed.emit()

    def _desc_edited(self, text: str) -> None:
        if text != self.editor.circuit.description:
            self.editor.circuit.description = text
            self.info_changed.emit()

    # ---------------- a part
    def show_node(self, nid: str) -> None:
        circuit = self.editor.circuit
        n = circuit.nodes.get(nid)
        if not n:
            self.show_none()
            return
        self.kind, self.target = "node", nid
        d = n.defn
        lay = self._fresh()

        top = QHBoxLayout()
        chip = QLabel(d.category)
        chip.setObjectName("chip")
        chip.setStyleSheet(theme.chip_style(d.color))
        top.addWidget(chip)
        top.addStretch(1)
        lay.addLayout(top)
        head = QLabel(d.name)
        head.setObjectName("h2")
        head.setWordWrap(True)
        lay.addWidget(head)

        label = QLineEdit(n.label)
        label.setPlaceholderText(f"Name on canvas (default: {d.name})")
        label.editingFinished.connect(lambda: self._label_done(nid, label.text()))
        lay.addWidget(label)

        if d.action:
            btn = QPushButton(d.action)
            btn.setObjectName("primary")
            btn.clicked.connect(lambda: self.action_requested.emit(nid))
            lay.addWidget(btn)

        # live readout
        lay.addSpacing(4)
        lay.addWidget(_section("Live"))
        live = QFormLayout()
        live.setContentsMargins(0, 0, 0, 0)
        live.setHorizontalSpacing(12)
        live.setVerticalSpacing(4)
        live.setLabelAlignment(Qt.AlignLeft)
        status = QLabel()
        status.setWordWrap(True)
        self.live["status"] = status
        live.addRow(_muted("Status", False), status)
        for i, name in enumerate(d.inputs):
            lab = QLabel()
            self.live[f"in{i}"] = lab
            live.addRow(_muted(name, False), lab)
        for i, name in enumerate(d.outputs):
            lab = QLabel()
            self.live[f"out{i}"] = lab
            live.addRow(_muted(name, False), lab)
        if d.consumption:
            live.addRow(_muted("Power use", False), QLabel(f"{d.consumption} rW"))
        if d.kind == "battery":
            self.charge_bar = QProgressBar()
            self.charge_bar.setRange(0, 1000)
            self.charge_bar.setTextVisible(False)
            live.addRow(_muted("Charge", False), self.charge_bar)
            for key in ("stored", "drain", "lasts"):
                lab = QLabel()
                self.live[key] = lab
                live.addRow(_muted({"stored": "Stored", "drain": "In / out", "lasts": "Lasts"}[key], False), lab)
        if d.kind in C.GENERATOR_KINDS:
            lab = QLabel()
            self.live["used"] = lab
            live.addRow(_muted("Being used", False), lab)
        lay.addLayout(live)

        # settings
        if d.params:
            lay.addSpacing(4)
            lay.addWidget(_section("Settings"))
            form = QFormLayout()
            form.setContentsMargins(0, 0, 0, 0)
            form.setVerticalSpacing(6)
            for p in d.params:
                w = self._param_widget(nid, p, n.param(p.key))
                if p.help:
                    w.setToolTip(p.help)
                form.addRow(_muted(p.label, False), w)
            lay.addLayout(form)

        lay.addSpacing(4)
        lay.addWidget(_section("About"))
        lay.addWidget(_muted(d.description))
        if d.other_slots:
            lay.addWidget(_muted("Also has: " + ", ".join(d.other_slots) + ". These aren't power wires, so CircuitForge doesn't wire them."))
        for tip in d.tips:
            lay.addWidget(_muted("Tip: " + tip))
        lay.addStretch(1)
        rm = QPushButton("Delete part")
        rm.setObjectName("danger")
        rm.clicked.connect(self.delete_requested.emit)
        lay.addWidget(rm)
        self.update_live()

    def _param_widget(self, nid: str, p: C.Param, value) -> QWidget:
        if p.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(value))
            w.toggled.connect(lambda v: self._set(nid, p.key, bool(v)))
            self.live[f"param:{p.key}"] = w  # keep checkboxes in step with the simulation
        elif p.kind == "choice":
            w = QComboBox()
            w.addItems(list(p.choices))
            w.setCurrentText(str(value))
            w.currentTextChanged.connect(lambda v: self._set(nid, p.key, v))
        elif p.kind == "text":
            w = QLineEdit(str(value))
            w.editingFinished.connect(lambda: self._set(nid, p.key, w.text()))
        else:
            w = QSpinBox()
            w.setRange(p.minimum, p.maximum)
            w.setSuffix(p.suffix)
            w.setValue(int(value))
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v: self._set(nid, p.key, int(v)))
            if p.key in ("count", "people", "level"):
                self.live[f"param:{p.key}"] = w
        return w

    def _set(self, nid: str, key: str, value) -> None:
        n = self.editor.circuit.nodes.get(nid)
        if not n or n.params.get(key) == value:
            return
        n.params[key] = value
        self.param_changed.emit(nid, key)

    def _label_done(self, nid: str, text: str) -> None:
        n = self.editor.circuit.nodes.get(nid)
        if n and text.strip() != n.label:
            n.label = "" if text.strip() == n.defn.name else text.strip()
            self.label_changed.emit(nid)

    # ---------------- a wire
    def show_wire(self, wid: str) -> None:
        c = self.editor.circuit
        w = c.wires.get(wid)
        if not w:
            self.show_none()
            return
        self.kind, self.target = "wire", wid
        lay = self._fresh()
        lay.addWidget(_section("Wire"))
        a, b = c.nodes[w.src], c.nodes[w.dst]
        lay.addWidget(QLabel(f"<b>{a.title}</b><br><span style='color:{theme.MUTED}'>{a.defn.outputs[w.src_port]}</span>"))
        lay.addWidget(_muted("to"))
        lay.addWidget(QLabel(f"<b>{b.title}</b><br><span style='color:{theme.MUTED}'>{b.defn.inputs[w.dst_port]}</span>"))
        lay.addSpacing(6)
        p = QLabel()
        p.setObjectName("big")
        self.live["power"] = p
        lay.addWidget(p)
        lay.addStretch(1)
        rm = QPushButton("Delete wire")
        rm.setObjectName("danger")
        rm.clicked.connect(self.delete_requested.emit)
        lay.addWidget(rm)
        self.update_live()

    # ---------------- live values
    def update_live(self) -> None:
        sim = self.editor.sim
        if self.kind == "wire":
            lab = self.live.get("power")
            if lab:
                lab.setText(f"{sim.wire_power.get(self.target, 0)} rW")
            return
        if self.kind != "node" or self.target not in sim.states:
            return
        n = self.editor.circuit.nodes.get(self.target)
        st = sim.states[self.target]
        color = {"on": theme.GOOD, "open": theme.GOOD, "under": theme.WARN, "charging": theme.ACCENT}.get(st.status, theme.MUTED)
        word = {"on": "On", "open": "Open", "closed": "Closed", "under": "Underpowered", "charging": "Charging",
                "off": "Off", "idle": "Idle"}.get(st.status, st.status)
        self._set_text("status", f"<span style='color:{color}; font-weight:600'>{word}</span>"
                                 + (f" <span style='color:{theme.MUTED}'>· {st.text}</span>" if st.text else ""))
        for i, v in enumerate(st.ins):
            self._set_text(f"in{i}", f"{v} rW")
        for i, v in enumerate(st.outs):
            self._set_text(f"out{i}", f"{v} rW")
        d = n.defn
        if d.kind == "battery" and self.charge_bar:
            self.charge_bar.setValue(int(1000 * st.charge / d.capacity))
            self._set_text("stored", f"{st.charge:,.0f} / {d.capacity:,} rWm")
            self._set_text("drain", f"{st.charging} rW in · {st.load:.0f} rW out")
            net = st.load - st.charging * 0.8
            self._set_text("lasts", format_minutes(st.charge / net) if net > 0.01 else
                           ("Charging" if st.charging else "Not in use"))
        if d.kind in C.GENERATOR_KINDS:
            self._set_text("used", f"{min(st.load, st.outs[0] if st.outs else 0):.0f} of {st.outs[0] if st.outs else 0} rW")
        for key, w in self.live.items():
            if key.startswith("param:"):
                pkey = key[6:]
                val = n.param(pkey)
                w.blockSignals(True)
                if isinstance(w, QCheckBox):
                    w.setChecked(bool(val))
                elif isinstance(w, QSpinBox) and not w.hasFocus():
                    w.setValue(int(val))
                w.blockSignals(False)

    def _set_text(self, key: str, text: str) -> None:
        lab = self.live.get(key)
        if lab is not None and lab.text() != text:
            lab.setText(text)


# ====================================================================== stats strip
class Stat(QFrame):
    def __init__(self, title: str):
        super().__init__()
        self.setObjectName("stat")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(0)
        t = QLabel(title.upper())
        t.setObjectName("section")
        self.value = QLabel("–")
        self.value.setStyleSheet("font-size: 14px; font-weight: 700;")
        lay.addWidget(t)
        lay.addWidget(self.value)

    def set(self, text: str, color: str | None = None) -> None:
        self.value.setText(text)
        self.value.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {color or theme.TEXT};")


# ====================================================================== the page
class EditorPage(QWidget):
    title_changed = Signal()
    browse_builds = Signal()
    saved = Signal()
    view_mode_changed = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.circuit = Circuit()
        self.sim = Simulator(self.circuit)
        self.path: Path | None = None
        self.dirty = False
        self.undo_stack: list[dict] = []
        self.undo_index = -1
        self.speed = 1

        self.scene = CircuitScene()
        self.scene.load(self.circuit, self.sim)
        self.view = CircuitView(self.scene)
        self.scene.edited.connect(self._edited)
        self.scene.node_action.connect(self.do_action)
        self.scene.message.connect(self.toast)
        self.scene.selectionChanged.connect(self._selection)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # left: parts
        left = QFrame()
        left.setObjectName("panelLeft")
        left.setFixedWidth(240)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.setSpacing(8)
        ll.addWidget(_section("Parts"))
        search = QLineEdit()
        search.setPlaceholderText("Search parts…")
        search.setClearButtonEnabled(True)
        self.tree = PartsTree()
        search.textChanged.connect(self.tree.populate)
        self.tree.add_requested.connect(self.add_at_center)
        ll.addWidget(search)
        ll.addWidget(self.tree, 1)
        ll.addWidget(_muted("Drag a part onto the canvas, or double-click it."))
        root.addWidget(left)

        # center
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(self._toolbar())

        canvas_host = QWidget()
        ch = QVBoxLayout(canvas_host)
        ch.setContentsMargins(0, 0, 0, 0)
        ch.addWidget(self.view)
        cl.addWidget(canvas_host, 1)

        # overlay: toast + empty-state
        self.toast_label = QLabel(self.view)
        self.toast_label.setStyleSheet(f"background: {theme.CARD}; border: 1px solid {theme.ACCENT}; border-radius: 8px;"
                                       f" padding: 8px 12px; color: {theme.TEXT};")
        self.toast_label.setWordWrap(True)
        self.toast_label.hide()
        self._toast_timer = QTimer(self, singleShot=True, timeout=self.toast_label.hide)

        self.empty = QFrame(self.view.viewport())
        el = QVBoxLayout(self.empty)
        el.setAlignment(Qt.AlignCenter)
        logo = QLabel()
        logo.setPixmap(theme.logo_pixmap(64))
        logo.setAlignment(Qt.AlignCenter)
        t1 = QLabel("Start a circuit")
        t1.setObjectName("h2")
        t1.setAlignment(Qt.AlignCenter)
        t2 = _muted("Drag parts in from the left, or start from a premade build.")
        t2.setAlignment(Qt.AlignCenter)
        b = QPushButton("Browse premade builds")
        b.setObjectName("primary")
        b.clicked.connect(self.browse_builds.emit)
        for w in (logo, t1, t2):
            el.addWidget(w)
        el.addSpacing(6)
        el.addWidget(b, 0, Qt.AlignCenter)
        self.view.viewport().installEventFilter(self)

        # warnings + stats
        self.warn_box = QFrame()
        self.warn_box.setObjectName("warnBox")
        wl = QVBoxLayout(self.warn_box)
        wl.setContentsMargins(12, 8, 12, 8)
        wl.setSpacing(2)
        self.warn_text = QLabel()
        self.warn_text.setWordWrap(True)
        self.warn_text.setStyleSheet(f"color: {theme.WARN};")
        wl.addWidget(self.warn_text)
        wrap = QWidget()
        wwl = QVBoxLayout(wrap)
        wwl.setContentsMargins(10, 0, 10, 6)
        wwl.addWidget(self.warn_box)
        self.warn_box.hide()
        cl.addWidget(wrap)

        bar = QFrame()
        bar.setObjectName("statusbar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 8, 10, 8)
        bl.setSpacing(8)
        self.st_gen = Stat("Generating")
        self.st_load = Stat("Devices use")
        self.st_charge = Stat("Charging")
        self.st_store = Stat("Batteries")
        self.st_run = Stat("Battery lasts")
        self.st_dev = Stat("Devices on")
        for s in (self.st_gen, self.st_load, self.st_charge, self.st_store, self.st_run, self.st_dev):
            bl.addWidget(s)
        bl.addStretch(1)
        cl.addWidget(bar)
        root.addWidget(center, 1)

        # right: inspector
        self.inspector = Inspector(self)
        self.inspector.action_requested.connect(self.do_action)
        self.inspector.param_changed.connect(self._param_changed)
        self.inspector.label_changed.connect(self._label_changed)
        self.inspector.info_changed.connect(self._info_changed)
        self.inspector.delete_requested.connect(self.scene.delete_selected)
        root.addWidget(self.inspector)

        for seq, fn in ((QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo), (QKeySequence.Save, self.save),
                        (QKeySequence.Open, self.open_dialog), (QKeySequence.New, self.new),
                        (QKeySequence("Ctrl+Shift+S"), self.save_as), (QKeySequence("Ctrl+D"), self._dup_selected),
                        (QKeySequence("F"), self.view.fit)):
            sc = QShortcut(seq, self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

        sc = QShortcut(QKeySequence("M"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(lambda: self.set_view_mode("panels" if self.scene.view_mode == "models" else "models"))
        self.set_view_mode(self.settings.get("view_mode", "panels"), save=False)

        self._reset_undo()
        self.timer = QTimer(self, interval=TICK_MS, timeout=self._tick)
        self.timer.start()
        self._update_stats()
        self._update_empty()

    # ------------------------------------------------------------------ toolbar
    def _toolbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("toolbar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        def btn(text, fn, tip=""):
            b = QPushButton(text)
            b.clicked.connect(fn)
            if tip:
                b.setToolTip(tip)
            lay.addWidget(b)
            return b

        def sep():
            s = QFrame()
            s.setObjectName("sep")
            s.setFixedHeight(22)
            lay.addWidget(s)

        btn("New", self.new, "New build (Ctrl+N)")
        btn("Open", self.open_dialog, "Open a build file (Ctrl+O)")
        btn("Save", self.save, "Save (Ctrl+S)")
        btn("Save as", self.save_as, "Save a copy (Ctrl+Shift+S)")
        sep()
        self.undo_btn = btn("Undo", self.undo, "Undo (Ctrl+Z)")
        self.redo_btn = btn("Redo", self.redo, "Redo (Ctrl+Y)")
        sep()
        btn("Tidy up", self.arrange, "Arrange parts left to right by power flow")
        btn("Fit", self.view.fit, "Fit the circuit in view (F)")
        sep()
        self.mode_buttons = {}
        for mode, label, tip in (("panels", "Panels", "Show parts as labeled panels with every slot named"),
                                 ("models", "Models", "Show parts as pictures of the real thing")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setToolTip(tip + " (M toggles)")
            b.clicked.connect(lambda _=False, m=mode: self.set_view_mode(m))
            lay.addWidget(b)
            self.mode_buttons[mode] = b
        lay.addStretch(1)

        lay.addWidget(_muted("Simulation", False))
        self.day_btn = QPushButton("☀  Day")
        self.day_btn.setCheckable(True)
        self.day_btn.setToolTip("Solar panels make nothing at night")
        self.day_btn.clicked.connect(self._toggle_day)
        lay.addWidget(self.day_btn)
        self.speed_box = QComboBox()
        for label, _ in SPEEDS:
            self.speed_box.addItem(label)
        self.speed_box.setCurrentIndex(1)
        self.speed_box.setToolTip("How fast time passes. Batteries drain and timers count at this speed.")
        self.speed_box.currentIndexChanged.connect(lambda i: setattr(self, "speed", SPEEDS[i][1]))
        lay.addWidget(self.speed_box)
        btn("Reset", self.reset_sim, "Refill batteries to their starting charge and stop timers")
        return bar

    # ------------------------------------------------------------------ circuit lifecycle
    def set_circuit(self, circuit: Circuit, path: Path | None = None) -> None:
        self.circuit = circuit
        self.path = path
        self.sim = Simulator(circuit, daytime=not self.day_btn.isChecked())
        self.scene.load(circuit, self.sim)
        self.scene.refresh()
        self.dirty = False
        self._reset_undo()
        self.inspector.show_none()
        self._update_stats()
        self._update_empty()
        QTimer.singleShot(0, self.view.fit)
        self.title_changed.emit()

    def confirm_discard(self) -> bool:
        if not self.dirty or not self.circuit.nodes:
            return True
        r = QMessageBox.question(self, "Unsaved changes", f"Save changes to “{self.circuit.name}” first?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Save:
            return self.save()
        return r == QMessageBox.Discard

    def new(self) -> None:
        if self.confirm_discard():
            self.set_circuit(Circuit())

    def open_circuit(self, circuit: Circuit, path: Path | None = None) -> bool:
        if not self.confirm_discard():
            return False
        self.set_circuit(circuit, path)
        return True

    def open_dialog(self) -> None:
        start = self.settings.get("last_dir") or str(builds_dir())
        fn, _ = QFileDialog.getOpenFileName(self, "Open build", start, f"CircuitForge builds (*{FILE_SUFFIX} *.json)")
        if fn:
            self.open_path(Path(fn))

    def open_path(self, path: Path) -> bool:
        try:
            c = Circuit.load(path)
        except (OSError, CircuitError, KeyError, TypeError, ValueError) as exc:
            QMessageBox.warning(self, "Can't open build", f"{path.name} couldn't be opened.\n\n{exc}")
            return False
        self.settings.set("last_dir", str(path.parent))
        return self.open_circuit(c, path)

    def save(self) -> bool:
        if not self.path:
            return self.save_as()
        return self._write(self.path)

    def save_as(self) -> bool:
        start = Path(self.settings.get("last_dir") or builds_dir()) / (_safe_name(self.circuit.name) + FILE_SUFFIX)
        fn, _ = QFileDialog.getSaveFileName(self, "Save build", str(start), f"CircuitForge builds (*{FILE_SUFFIX})")
        if not fn:
            return False
        path = Path(fn)
        if path.suffix.lower() != FILE_SUFFIX:
            path = path.with_suffix(FILE_SUFFIX)
        self.settings.set("last_dir", str(path.parent))
        return self._write(path)

    def _write(self, path: Path) -> bool:
        try:
            self.circuit.save(path)
        except OSError as exc:
            QMessageBox.warning(self, "Can't save", f"Couldn't save to {path}.\n\n{exc}")
            return False
        self.path = path
        self.dirty = False
        self.title_changed.emit()
        self.saved.emit()
        self.toast(f"Saved {path.name}")
        return True

    # ------------------------------------------------------------------ edits & undo
    def _reset_undo(self) -> None:
        self.undo_stack = [self.circuit.to_dict()]
        self.undo_index = 0
        self._undo_buttons()

    def _push_undo(self) -> None:
        snap = self.circuit.to_dict()
        if snap == self.undo_stack[self.undo_index]:
            return
        del self.undo_stack[self.undo_index + 1:]
        self.undo_stack.append(snap)
        if len(self.undo_stack) > 200:
            self.undo_stack.pop(0)
        self.undo_index = len(self.undo_stack) - 1
        self._undo_buttons()

    def _undo_buttons(self) -> None:
        self.undo_btn.setEnabled(self.undo_index > 0)
        self.redo_btn.setEnabled(self.undo_index < len(self.undo_stack) - 1)

    def _restore(self, snap: dict) -> None:
        c = Circuit.from_dict(snap)
        c._next = max(self.circuit._next, c._next)
        self.circuit = c
        self.sim.circuit = c
        self.sim.tick(0)
        self.scene.load(c, self.sim)
        self.inspector.show_none()
        self._mark_dirty()
        self._update_empty()

    def undo(self) -> None:
        if self.undo_index > 0:
            self.undo_index -= 1
            self._restore(self.undo_stack[self.undo_index])
            self._undo_buttons()

    def redo(self) -> None:
        if self.undo_index < len(self.undo_stack) - 1:
            self.undo_index += 1
            self._restore(self.undo_stack[self.undo_index])
            self._undo_buttons()

    def _mark_dirty(self) -> None:
        if not self.dirty:
            self.dirty = True
            self.title_changed.emit()

    def _edited(self, _what: str = "") -> None:
        self._push_undo()
        self._mark_dirty()
        self._update_stats()
        self._update_empty()
        if self.inspector.kind is None:
            self.inspector.show_none()

    def _param_changed(self, nid: str, key: str) -> None:
        n = self.circuit.nodes.get(nid)
        if n and n.defn.kind == "battery" and key == "charge":
            self.sim.states[nid].charge = n.defn.capacity * int(n.param("charge")) / 100
        self.sim.tick(0)
        self.scene.refresh()
        self._edited()

    def _label_changed(self, nid: str) -> None:
        if nid in self.scene.nodes:
            self.scene.nodes[nid].update()
        self._edited()

    def _info_changed(self) -> None:
        self._push_undo()
        self._mark_dirty()

    def do_action(self, nid: str) -> None:
        msg = self.sim.action(nid)
        if msg:
            self.scene.refresh()
            self.inspector.update_live()
            self._update_stats()

    def add_at_center(self, part_id: str) -> None:
        center = self.view.mapToScene(self.view.viewport().rect().center())
        offset = (len(self.circuit.nodes) % 6) * 20
        self.scene.add_part(part_id, QPointF(center.x() + offset, center.y() + offset))

    def _dup_selected(self) -> None:
        for item in self.scene.selectedItems():
            if isinstance(item, NodeItem):
                self.scene.duplicate(item.node_id)
                return

    def arrange(self) -> None:
        if not self.circuit.nodes:
            return
        self.circuit.auto_layout()
        self.scene.rebuild()
        self.view.fit()
        self._edited()

    def _selection(self) -> None:
        try:
            sel = self.scene.selectedItems()
        except RuntimeError:
            return
        nodes = [i for i in sel if isinstance(i, NodeItem)]
        wires = [i for i in sel if isinstance(i, WireItem)]
        if len(nodes) == 1 and not wires:
            if not (self.inspector.kind == "node" and self.inspector.target == nodes[0].node_id):
                self.inspector.show_node(nodes[0].node_id)
        elif len(wires) == 1 and not nodes:
            self.inspector.show_wire(wires[0].wire_id)
        elif self.inspector.kind is not None:
            self.inspector.show_none()

    def set_view_mode(self, mode: str, save: bool = True) -> None:
        if mode not in ("panels", "models"):
            mode = "panels"
        for m, b in self.mode_buttons.items():
            b.setChecked(m == mode)
        if mode != self.scene.view_mode:
            self.scene.set_view_mode(mode)
        if save:
            self.settings.set("view_mode", mode)
            self.view_mode_changed.emit(mode)

    # ------------------------------------------------------------------ simulation
    def _toggle_day(self) -> None:
        night = self.day_btn.isChecked()
        self.day_btn.setText("☾  Night" if night else "☀  Day")
        self.sim.daytime = not night
        self.sim.tick(0)
        self.scene.refresh()
        self._update_stats()

    def reset_sim(self) -> None:
        self.sim.reset()
        self.scene.refresh()
        self.inspector.update_live()
        self._update_stats()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        if self.empty.isVisible():
            self._center_empty()
        self.sim.tick(TICK_MS / 1000 * self.speed)
        self.scene.refresh()
        self.inspector.update_live()
        self._update_stats()

    def _update_stats(self) -> None:
        t = self.sim.totals
        self.st_gen.set(f"{t.generation} / {t.generation_max} rW" if t.generation_max else "–",
                        theme.ACCENT if t.generation else None)
        self.st_load.set(f"{t.load} rW")
        self.st_charge.set(f"{t.charging} rW" if t.capacity else "–", theme.ACCENT if t.charging else None)
        if t.capacity:
            pct = 100 * t.stored / t.capacity
            self.st_store.set(f"{pct:.0f}% · {t.stored:,.0f} rWm", theme.BAD if pct < 10 else None)
        else:
            self.st_store.set("–")
        self.st_run.set(format_minutes(t.runtime_min) if t.capacity else "–",
                        theme.WARN if t.runtime_min is not None and t.runtime_min < 60 else None)
        self.st_dev.set(f"{t.devices_on} / {t.devices}" if t.devices else "–")
        warns = self.sim.warnings
        if warns:
            shown = [m for _, m in warns[:4]]
            more = len(warns) - len(shown)
            self.warn_text.setText("⚠  " + "\n⚠  ".join(shown) + (f"\n…and {more} more" if more > 0 else ""))
        self.warn_box.setVisible(bool(warns))

    # ------------------------------------------------------------------ overlays
    def toast(self, text: str) -> None:
        self.toast_label.setText(text)
        self.toast_label.setMaximumWidth(max(260, self.view.width() - 40))
        self.toast_label.adjustSize()
        self.toast_label.move((self.view.width() - self.toast_label.width()) // 2, 14)
        self.toast_label.show()
        self.toast_label.raise_()
        self._toast_timer.start(3500)

    def _update_empty(self) -> None:
        show = not self.circuit.nodes
        self.empty.setVisible(show)
        if show:
            self._center_empty()
            self.empty.raise_()

    def _center_empty(self) -> None:
        self.empty.adjustSize()
        vp = self.view.viewport()
        self.empty.move((vp.width() - self.empty.width()) // 2, (vp.height() - self.empty.height()) // 2)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.view.viewport() and e.type() == QEvent.Resize:
            self._center_empty()
        return super().eventFilter(obj, e)

    def window_title(self) -> str:
        name = self.path.stem if self.path else self.circuit.name
        return f"{'• ' if self.dirty else ''}{name}"


def _safe_name(name: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in " -_." else " " for ch in name).strip()
    return " ".join(keep.split()) or "build"
