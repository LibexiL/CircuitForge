"""The circuit canvas: parts you can drag around and wires between their slots."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QAction, QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen,
                           QTransform)
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsObject, QGraphicsPathItem, QGraphicsScene, QGraphicsView,
                               QInputDialog, QMenu)

from .. import components as C
from .. import models as M
from ..model import Circuit, CircuitError
from ..sim import Simulator
from ..ui_metrics import (ART_SCALE, ART_X, ART_Y, FOOTER, HEADER, MODEL_H, MODEL_W, NODE_WIDTH, ROW, model_port_y,
                          node_height, port_y)
from . import theme
from .model_paint import paint_art

PART_MIME = "application/x-circuitforge-part"
PORT_R = 6.0
GRID = 20

STATUS_COLORS = {
    "on": theme.GOOD,
    "open": theme.GOOD,
    "charging": theme.ACCENT,
    "under": theme.WARN,
    "closed": theme.FAINT,
    "off": theme.FAINT,
    "idle": theme.FAINT,
}


def _font(size: float, bold: bool = False) -> QFont:
    f = QFont()
    f.setPointSizeF(size)
    f.setBold(bold)
    return f


class PortItem(QGraphicsItem):
    """A wiring slot. Inputs sit on the left edge, outputs on the right."""

    def __init__(self, node: "NodeItem", index: int, is_output: bool):
        super().__init__(node)
        self.node = node
        self.index = index
        self.is_output = is_output
        self.powered = False
        self.hover = False
        self.setAcceptHoverEvents(True)
        self.place()
        self.setZValue(2)
        names = node.defn.outputs if is_output else node.defn.inputs
        self.setToolTip(names[index])
        self.setCursor(Qt.CrossCursor)

    def place(self) -> None:
        defn = self.node.defn
        if self.node.cscene.view_mode == "models":
            n = len(defn.outputs if self.is_output else defn.inputs)
            self.setPos(MODEL_W if self.is_output else 0, model_port_y(self.index, n))
        else:
            self.setPos(NODE_WIDTH if self.is_output else 0, port_y(self.index))

    def boundingRect(self) -> QRectF:
        r = PORT_R + 4
        return QRectF(-r, -r, 2 * r, 2 * r)

    def shape(self) -> QPainterPath:
        p = QPainterPath()
        p.addEllipse(self.boundingRect())
        return p

    def paint(self, p: QPainter, option, widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        fill = QColor(theme.WIRE_ON) if self.powered else QColor("#2b2f37")
        ring = QColor(theme.ACCENT) if self.hover else QColor("#5a616d")
        p.setPen(QPen(ring, 1.6))
        p.setBrush(fill)
        r = PORT_R + (1.5 if self.hover else 0)
        p.drawEllipse(QPointF(0, 0), r, r)

    def hoverEnterEvent(self, e):
        self.hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self.hover = False
        self.update()

    def scene_point(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))


class NodeItem(QGraphicsObject):
    def __init__(self, scene: "CircuitScene", node_id: str):
        super().__init__()
        self.cscene = scene
        self.node_id = node_id
        n = scene.circuit.nodes[node_id]
        self.defn = n.defn
        self.art = M.model(self.defn.id)
        self.spins = M.has_spin(self.art)
        self.vals: dict = dict(n.params)
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges
                      | (QGraphicsItem.ItemIsMovable if not scene.read_only else QGraphicsItem.GraphicsItemFlag(0)))
        self.setAcceptHoverEvents(True)
        self.setPos(n.x, n.y)
        self.setZValue(1)
        self.inputs = [PortItem(self, i, False) for i in range(len(self.defn.inputs))]
        self.outputs = [PortItem(self, i, True) for i in range(len(self.defn.outputs))]
        self.status = "idle"
        self.text = ""
        self.tip = ""
        self.setToolTip(self.defn.description)

    @property
    def node(self):
        return self.cscene.circuit.nodes[self.node_id]

    @property
    def models(self) -> bool:
        return self.cscene.view_mode == "models"

    @property
    def w(self) -> float:
        return MODEL_W if self.models else NODE_WIDTH

    @property
    def h(self) -> float:
        return MODEL_H if self.models else node_height(self.defn)

    def relayout(self) -> None:
        self.prepareGeometryChange()
        for port in self.inputs + self.outputs:
            port.place()
        self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(-PORT_R - 6, -4, self.w + 2 * PORT_R + 12, self.h + 8)

    def paint(self, p: QPainter, option, widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        if self.models:
            self._paint_model(p)
            return
        body = QRectF(0, 0, NODE_WIDTH, self.h)
        cat = QColor(self.defn.color)
        status_col = QColor(STATUS_COLORS.get(self.status, theme.FAINT))

        # body
        path = QPainterPath()
        path.addRoundedRect(body, 10, 10)
        p.fillPath(path, QColor(theme.CARD))
        # header band
        head = QPainterPath()
        head.addRoundedRect(QRectF(0, 0, NODE_WIDTH, HEADER + 10), 10, 10)
        band = QColor(cat)
        band.setAlpha(46)
        p.save()
        p.setClipRect(QRectF(0, 0, NODE_WIDTH, HEADER))
        p.fillPath(head, band)
        p.restore()
        p.setPen(QPen(QColor(cat.red(), cat.green(), cat.blue(), 90), 1))
        p.drawLine(QPointF(0, HEADER), QPointF(NODE_WIDTH, HEADER))

        # status dot + title
        p.setPen(Qt.NoPen)
        p.setBrush(status_col)
        p.drawEllipse(QPointF(14, HEADER / 2), 4.5, 4.5)
        p.setPen(QColor(theme.TEXT))
        p.setFont(_font(9.5, True))
        fm = QFontMetricsF(p.font())
        title = fm.elidedText(self.node.title, Qt.ElideRight, NODE_WIDTH - 34)
        p.drawText(QRectF(26, 0, NODE_WIDTH - 32, HEADER), Qt.AlignVCenter | Qt.AlignLeft, title)

        # port labels
        p.setFont(_font(8.5))
        fm = QFontMetricsF(p.font())
        p.setPen(QColor(theme.MUTED))
        half = NODE_WIDTH / 2 - 8
        for i, name in enumerate(self.defn.inputs):
            y = HEADER + i * ROW
            p.drawText(QRectF(12, y, half, ROW), Qt.AlignVCenter | Qt.AlignLeft, fm.elidedText(name, Qt.ElideRight, half))
        for i, name in enumerate(self.defn.outputs):
            y = HEADER + i * ROW
            p.drawText(QRectF(NODE_WIDTH / 2 - 4, y, half, ROW), Qt.AlignVCenter | Qt.AlignRight,
                       fm.elidedText(name, Qt.ElideRight, half))
        if not self.defn.inputs and not self.defn.outputs:
            p.drawText(QRectF(12, HEADER, NODE_WIDTH - 24, ROW), Qt.AlignVCenter | Qt.AlignLeft, "No wires: wireless")

        # footer status
        fy = self.h - FOOTER
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(QPointF(8, fy), QPointF(NODE_WIDTH - 8, fy))
        p.setPen(status_col if self.status in ("on", "open", "under", "charging") else QColor(theme.MUTED))
        p.setFont(_font(8.5, self.status in ("under",)))
        p.drawText(QRectF(12, fy, NODE_WIDTH - 24, FOOTER), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText(self.text, Qt.ElideRight, NODE_WIDTH - 60))
        if self.defn.consumption:
            p.setPen(QColor(theme.FAINT))
            p.drawText(QRectF(12, fy, NODE_WIDTH - 24, FOOTER), Qt.AlignVCenter | Qt.AlignRight, f"{self.defn.consumption} rW")

        # border
        sel = self.isSelected()
        border = QColor(theme.ACCENT) if sel else (QColor(status_col) if self.status == "under" else QColor(theme.BORDER))
        p.setPen(QPen(border, 2 if sel else 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(body, 10, 10)

    def _paint_model(self, p: QPainter) -> None:
        status_col = QColor(STATUS_COLORS.get(self.status, theme.FAINT))
        sel = self.isSelected()
        if sel or self.status == "under":
            p.setPen(QPen(QColor(theme.ACCENT if sel else theme.WARN), 1.6, Qt.DashLine if not sel else Qt.SolidLine))
            p.setBrush(QColor(242, 193, 78, 18) if sel else Qt.NoBrush)
            p.drawRoundedRect(QRectF(2, 0, MODEL_W - 4, MODEL_H), 12, 12)

        # the picture, dimmed while it has no power
        p.save()
        p.translate(ART_X, ART_Y)
        p.scale(ART_SCALE, ART_SCALE)
        if self.status in ("off", "under"):
            p.setOpacity(0.55)
        paint_art(p, self.art, self.status, self.vals)
        p.restore()

        # slot labels where a side has more than one slot
        p.setFont(_font(7))
        p.setPen(QColor(theme.FAINT))
        for names, is_out in ((self.defn.inputs, False), (self.defn.outputs, True)):
            if len(names) < 2:
                continue
            for i, name in enumerate(names):
                y = model_port_y(i, len(names))
                short = M.SHORT_PORTS.get(name, name)
                if is_out:
                    p.drawText(QRectF(MODEL_W - 46, y - 7, 36, 14), Qt.AlignRight | Qt.AlignVCenter, short)
                else:
                    p.drawText(QRectF(10, y - 7, 36, 14), Qt.AlignLeft | Qt.AlignVCenter, short)

        # name and status under the picture
        p.setFont(_font(8.5, True))
        fm = QFontMetricsF(p.font())
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(4, MODEL_H - 34, MODEL_W - 8, 16), Qt.AlignCenter,
                   fm.elidedText(self.node.title, Qt.ElideRight, MODEL_W - 8))
        p.setFont(_font(7.5, self.status == "under"))
        fm = QFontMetricsF(p.font())
        p.setPen(status_col if self.status in ("on", "open", "under", "charging") else QColor(theme.MUTED))
        p.drawText(QRectF(4, MODEL_H - 19, MODEL_W - 8, 14), Qt.AlignCenter,
                   fm.elidedText(self.text, Qt.ElideRight, MODEL_W - 8))

    def set_state(self, status: str, text: str, ins: list[int], outs: list[int], vals: dict | None = None) -> None:
        changed = status != self.status or text != self.text
        if vals is not None and vals != self.vals:
            self.vals = vals
            changed = True
        if self.models and self.spins and status in M.ON_STATES:
            changed = True
        self.status, self.text = status, text
        for port, v in zip(self.inputs, ins):
            if port.powered != (v > 0):
                port.powered = v > 0
                port.update()
        for port, v in zip(self.outputs, outs):
            if port.powered != (v > 0):
                port.powered = v > 0
                port.update()
        if changed:
            self.update()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and not self.cscene.read_only:
            v: QPointF = value
            return QPointF(round(v.x() / GRID) * GRID, round(v.y() / GRID) * GRID)
        if change == QGraphicsItem.ItemPositionHasChanged:
            n = self.cscene.circuit.nodes.get(self.node_id)
            if n:
                n.x, n.y = self.pos().x(), self.pos().y()
            self.cscene.update_wires_for(self.node_id)
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.cscene.node_action.emit(self.node_id)
            e.accept()
            return
        super().mouseDoubleClickEvent(e)


class WireItem(QGraphicsPathItem):
    def __init__(self, scene: "CircuitScene", wire_id: str):
        super().__init__()
        self.cscene = scene
        self.wire_id = wire_id
        self.power = 0
        self.setZValue(0)
        self.setFlag(QGraphicsItem.ItemIsSelectable, not scene.read_only)
        self.setAcceptHoverEvents(True)
        self.hover = False
        self._mid = QPointF()
        self.update_path()
        self._apply_pen()

    def update_path(self) -> None:
        w = self.cscene.circuit.wires.get(self.wire_id)
        if not w:
            return
        a = self.cscene.nodes[w.src].outputs[w.src_port].scene_point()
        b = self.cscene.nodes[w.dst].inputs[w.dst_port].scene_point()
        self.prepareGeometryChange()
        self.setPath(bezier(a, b))
        self._mid = self.path().pointAtPercent(0.5)

    def _apply_pen(self) -> None:
        on = self.power > 0
        col = QColor(theme.WIRE_ON if on else theme.WIRE_OFF)
        if self.isSelected():
            col = QColor("#ffffff")
        width = 2.6 if on else 2.0
        if self.hover:
            width += 1
        self.setPen(QPen(col, width, Qt.SolidLine, Qt.RoundCap))

    def set_power(self, power: int) -> None:
        if power != self.power:
            self.power = power
            self._apply_pen()
            self.update()

    def shape(self) -> QPainterPath:
        from PySide6.QtGui import QPainterPathStroker
        s = QPainterPathStroker()
        s.setWidth(12)
        return s.createStroke(self.path())

    def boundingRect(self) -> QRectF:
        return super().boundingRect().united(QRectF(self._mid.x() - 24, self._mid.y() - 12, 48, 24))

    def paint(self, p: QPainter, option, widget=None) -> None:
        self._apply_pen()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(self.pen())
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.path())
        if self.power > 0 or self.isSelected() or self.hover:
            label = f"{self.power}"
            p.setFont(_font(8, True))
            fm = QFontMetricsF(p.font())
            w = fm.horizontalAdvance(label) + 12
            r = QRectF(self._mid.x() - w / 2, self._mid.y() - 9, w, 18)
            on = self.power > 0
            p.setPen(QPen(QColor(theme.WIRE_ON if on else theme.WIRE_OFF), 1))
            p.setBrush(QColor("#2d2716" if on else theme.CARD))
            p.drawRoundedRect(r, 9, 9)
            p.setPen(QColor(theme.WIRE_ON if on else theme.MUTED))
            p.drawText(r, Qt.AlignCenter, label)

    def hoverEnterEvent(self, e):
        self.hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self.hover = False
        self.update()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemSelectedHasChanged:
            self._apply_pen()
        return super().itemChange(change, value)


def bezier(a: QPointF, b: QPointF) -> QPainterPath:
    dx = max(40.0, abs(b.x() - a.x()) * 0.5)
    path = QPainterPath(a)
    path.cubicTo(QPointF(a.x() + dx, a.y()), QPointF(b.x() - dx, b.y()), b)
    return path


class CircuitScene(QGraphicsScene):
    edited = Signal(str)            # a change worth an undo step; the text describes it
    node_action = Signal(str)       # double-click on a part
    message = Signal(str)           # a short notice for the user (e.g. why a wire was refused)

    def __init__(self, read_only: bool = False, parent=None):
        super().__init__(parent)
        self.read_only = read_only
        self.circuit = Circuit()
        self.sim: Simulator | None = None
        self.nodes: dict[str, NodeItem] = {}
        self.wires: dict[str, WireItem] = {}
        self._drag_port: PortItem | None = None
        self._drag_path: QGraphicsPathItem | None = None
        self._press_positions: dict[str, QPointF] = {}
        self.view_mode = "panels"
        self.setBackgroundBrush(QColor(theme.CANVAS))
        self.setSceneRect(-20000, -20000, 40000, 40000)

    # ------------------------------------------------------------------ load / refresh
    def load(self, circuit: Circuit, sim: Simulator | None) -> None:
        self.circuit = circuit
        self.sim = sim
        self.rebuild()

    def rebuild(self) -> None:
        self.clearSelection()
        for item in list(self.nodes.values()) + list(self.wires.values()):
            self.removeItem(item)
        self.nodes, self.wires = {}, {}
        for nid in self.circuit.nodes:
            self._add_node_item(nid)
        for wid in self.circuit.wires:
            self._add_wire_item(wid)
        self.refresh()

    def _add_node_item(self, nid: str) -> NodeItem:
        item = NodeItem(self, nid)
        self.addItem(item)
        self.nodes[nid] = item
        return item

    def _add_wire_item(self, wid: str) -> WireItem:
        item = WireItem(self, wid)
        self.addItem(item)
        self.wires[wid] = item
        return item

    def refresh(self) -> None:
        """Copy the simulator's state onto the canvas."""
        if not self.sim:
            return
        for nid, item in self.nodes.items():
            st = self.sim.states.get(nid)
            if st:
                vals = M.live_values(item.node, st) if self.view_mode == "models" else None
                item.set_state(st.status, st.text, st.ins, st.outs, vals)
        for wid, item in self.wires.items():
            item.set_power(self.sim.wire_power.get(wid, 0))

    def set_view_mode(self, mode: str) -> None:
        if mode == self.view_mode:
            return
        self.view_mode = mode
        for item in self.nodes.values():
            item.relayout()
        for item in self.wires.values():
            item.update_path()
        self.refresh()

    def update_wires_for(self, nid: str) -> None:
        for w in self.circuit.wires.values():
            if nid in (w.src, w.dst) and w.id in self.wires:
                self.wires[w.id].update_path()

    def items_rect(self) -> QRectF:
        r = QRectF()
        for item in self.nodes.values():
            r = r.united(item.sceneBoundingRect())
        return r

    # ------------------------------------------------------------------ editing
    def add_part(self, part_id: str, pos: QPointF) -> str | None:
        if self.read_only:
            return None
        defn = C.get(part_id)
        w, h = (MODEL_W, MODEL_H) if self.view_mode == "models" else (NODE_WIDTH, node_height(defn))
        x = round((pos.x() - w / 2) / GRID) * GRID
        y = round((pos.y() - h / 2) / GRID) * GRID
        node = self.circuit.add(part_id, x, y, label=self.circuit.default_label(part_id))
        item = self._add_node_item(node.id)
        self.clearSelection()
        item.setSelected(True)
        if self.sim:
            self.sim.tick(0)
        self.refresh()
        self.edited.emit(f"Add {defn.name}")
        return node.id

    def duplicate(self, nid: str) -> None:
        n = self.circuit.nodes.get(nid)
        if not n or self.read_only:
            return
        node = self.circuit.add(n.part, n.x + 40, n.y + 40, label=self.circuit.default_label(n.part), params=dict(n.params))
        item = self._add_node_item(node.id)
        self.clearSelection()
        item.setSelected(True)
        if self.sim:
            self.sim.tick(0)
        self.refresh()
        self.edited.emit(f"Duplicate {n.defn.name}")

    def delete_selected(self) -> None:
        if self.read_only:
            return
        sel = self.selectedItems()
        if not sel:
            return
        for item in sel:
            if isinstance(item, WireItem) and item.wire_id in self.circuit.wires:
                self.circuit.disconnect(item.wire_id)
        for item in sel:
            if isinstance(item, NodeItem):
                self.circuit.remove(item.node_id)
        self.rebuild_after_edit()
        self.edited.emit("Delete")

    def rebuild_after_edit(self) -> None:
        if self.sim:
            self.sim.tick(0)
        self.rebuild()

    def rename(self, nid: str) -> None:
        n = self.circuit.nodes.get(nid)
        if not n or self.read_only:
            return
        views = self.views()
        text, ok = QInputDialog.getText(views[0] if views else None, "Rename part", "Name on the canvas:", text=n.title)
        if ok:
            n.label = "" if text.strip() in ("", n.defn.name) else text.strip()
            self.nodes[nid].update()
            self.edited.emit("Rename")

    def try_connect(self, a: PortItem, b: PortItem) -> None:
        if a.is_output == b.is_output:
            self.message.emit("Wire an output (right side) to an input (left side).")
            return
        out, inp = (a, b) if a.is_output else (b, a)
        try:
            w = self.circuit.connect(out.node.node_id, out.index, inp.node.node_id, inp.index)
        except CircuitError as exc:
            self.message.emit(str(exc))
            return
        self._add_wire_item(w.id)
        if self.sim:
            self.sim.tick(0)
        self.refresh()
        self.edited.emit("Wire")

    # ------------------------------------------------------------------ mouse
    def mousePressEvent(self, e):
        if not self.read_only and e.button() == Qt.LeftButton:
            port = self._port_at(e.scenePos())
            if port:
                # dragging from an input that already has a wire picks that wire up
                if not port.is_output:
                    existing = self.circuit.wire_into(port.node.node_id, port.index)
                    if existing:
                        src = self.nodes[existing.src].outputs[existing.src_port]
                        self.circuit.disconnect(existing.id)
                        self.removeItem(self.wires.pop(existing.id))
                        if self.sim:
                            self.sim.tick(0)
                        self.refresh()
                        self.edited.emit("Unwire")
                        port = src
                elif self.circuit.wire_from(port.node.node_id, port.index):
                    existing = self.circuit.wire_from(port.node.node_id, port.index)
                    dst = self.nodes[existing.dst].inputs[existing.dst_port]
                    self.circuit.disconnect(existing.id)
                    self.removeItem(self.wires.pop(existing.id))
                    if self.sim:
                        self.sim.tick(0)
                    self.refresh()
                    self.edited.emit("Unwire")
                    port = dst
                self._drag_port = port
                self._drag_path = QGraphicsPathItem()
                self._drag_path.setPen(QPen(QColor(theme.ACCENT), 2, Qt.DashLine, Qt.RoundCap))
                self._drag_path.setZValue(5)
                self.addItem(self._drag_path)
                self._update_drag(e.scenePos())
                e.accept()
                return
        self._press_positions = {nid: it.pos() for nid, it in self.nodes.items()}
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_port:
            self._update_drag(e.scenePos())
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_port:
            target = self._port_at(e.scenePos())
            start = self._drag_port
            self.removeItem(self._drag_path)
            self._drag_port, self._drag_path = None, None
            if target and target is not start:
                self.try_connect(start, target)
            e.accept()
            return
        super().mouseReleaseEvent(e)
        if self._press_positions and not self.read_only:
            moved = any(nid in self.nodes and self.nodes[nid].pos() != pos for nid, pos in self._press_positions.items())
            self._press_positions = {}
            if moved:
                self.edited.emit("Move")

    def _update_drag(self, pos: QPointF) -> None:
        a = self._drag_port.scene_point()
        if self._drag_port.is_output:
            self._drag_path.setPath(bezier(a, pos))
        else:
            self._drag_path.setPath(bezier(pos, a))

    def _port_at(self, pos: QPointF) -> PortItem | None:
        for item in self.items(QRectF(pos.x() - 8, pos.y() - 8, 16, 16)):
            if isinstance(item, PortItem):
                return item
        return None

    def contextMenuEvent(self, e):
        if self.read_only:
            return
        item = self.itemAt(e.scenePos(), QTransform())
        while item is not None and not isinstance(item, (NodeItem, WireItem)):
            item = item.parentItem()
        menu = QMenu()
        if isinstance(item, NodeItem):
            if not item.isSelected():
                self.clearSelection()
                item.setSelected(True)
            nid = item.node_id
            if item.defn.action:
                menu.addAction(item.defn.action, lambda: self.node_action.emit(nid))
                menu.addSeparator()
            menu.addAction("Rename…", lambda: self.rename(nid))
            menu.addAction("Duplicate", lambda: self.duplicate(nid))
            menu.addSeparator()
            menu.addAction("Delete", self.delete_selected)
        elif isinstance(item, WireItem):
            self.clearSelection()
            item.setSelected(True)
            menu.addAction("Delete wire", self.delete_selected)
        else:
            pos = e.scenePos()
            add = menu.addMenu("Add part")
            for cat, parts in C.by_category().items():
                sub = add.addMenu(cat)
                for part in parts:
                    sub.addAction(part.name, lambda pid=part.id: self.add_part(pid, pos))
        menu.exec(e.screenPos())

    # ------------------------------------------------------------------ background
    def drawBackground(self, p: QPainter, rect: QRectF) -> None:
        p.fillRect(rect, QColor(theme.CANVAS))
        left = int(rect.left()) - int(rect.left()) % GRID
        top = int(rect.top()) - int(rect.top()) % GRID
        p.setPen(QPen(QColor(theme.GRID), 1.6))
        step = GRID
        views = self.views()
        if views and views[0].transform().m11() < 0.6:
            step = GRID * 4
            left -= left % step
            top -= top % step
        x = left
        pts = []
        while x < rect.right():
            y = top
            while y < rect.bottom():
                pts.append(QPointF(x, y))
                y += step
            x += step
        p.drawPoints(pts)


class CircuitView(QGraphicsView):
    def __init__(self, scene: CircuitScene, parent=None):
        super().__init__(scene, parent)
        self.cscene = scene
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.RubberBandDrag if not scene.read_only else QGraphicsView.ScrollHandDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAcceptDrops(not scene.read_only)
        self.setFrameShape(QGraphicsView.NoFrame)
        self._pan_from = None

    def wheelEvent(self, e):
        factor = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        scale = self.transform().m11() * factor
        if 0.2 <= scale <= 2.5:
            self.scale(factor, factor)

    def zoom_by(self, factor: float) -> None:
        scale = self.transform().m11() * factor
        if 0.2 <= scale <= 2.5:
            self.scale(factor, factor)

    def fit(self) -> None:
        r = self.cscene.items_rect()
        if r.isNull():
            self.resetTransform()
            self.centerOn(0, 0)
            return
        self.fitInView(r.adjusted(-60, -60, 60, 60), Qt.KeepAspectRatio)
        if self.transform().m11() > 1.1:
            self.resetTransform()
            self.scale(1.1, 1.1)
            self.centerOn(r.center())

    def mousePressEvent(self, e):
        if e.button() in (Qt.MiddleButton, Qt.RightButton) and (e.button() == Qt.MiddleButton or self.cscene.read_only):
            self._pan_from = e.position()
            self.setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._pan_from is not None:
            d = e.position() - self._pan_from
            self._pan_from = e.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(d.y()))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._pan_from is not None:
            self._pan_from = None
            self.unsetCursor()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and not self.cscene.read_only:
            self.cscene.delete_selected()
            e.accept()
            return
        super().keyPressEvent(e)

    # drag and drop from the parts list
    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(PART_MIME):
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasFormat(PART_MIME):
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasFormat(PART_MIME):
            part = bytes(e.mimeData().data(PART_MIME)).decode()
            self.cscene.add_part(part, self.mapToScene(e.position().toPoint()))
            e.acceptProposedAction()
        else:
            super().dropEvent(e)
