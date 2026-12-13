"""The app starts, and the editor handles real mouse input."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CIRCUITFORGE_HOME", str(tmp_path))
    from circuitforge.ui.main_window import MainWindow
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    QApplication.processEvents()
    yield w
    w.editor.dirty = False
    w.close()


def _port_pos(editor, port):
    return editor.view.mapFromScene(port.scene_point())


def test_every_build_opens_in_the_editor(window):
    from circuitforge.builds import BUILDS
    for b in BUILDS:
        window.builds.select(next(e for e in window.builds.entries if e.key == b.id))
        assert window.editor.open_circuit(b.make())
        assert len(window.editor.scene.nodes) == len(b.circuit.nodes)
        assert len(window.editor.scene.wires) == len(b.circuit.wires)
        window.editor._tick()


def test_drop_a_part_and_drag_a_wire(window):
    ed = window.editor
    vp = ed.view.viewport()
    for pid, pos in (("battery_small", QPoint(200, 200)), ("ceiling_light", QPoint(600, 260))):
        mime = QMimeData()
        mime.setData("application/x-circuitforge-part", pid.encode())
        ev = QDropEvent(QPointF(pos), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        ed.view.dropEvent(ev)
    assert len(ed.circuit.nodes) == 2
    bat = next(n for n in ed.circuit.nodes.values() if n.part == "battery_small")
    light = next(n for n in ed.circuit.nodes.values() if n.part == "ceiling_light")
    out_port = ed.scene.nodes[bat.id].outputs[0]
    in_port = ed.scene.nodes[light.id].inputs[0]

    a, b = _port_pos(ed, out_port), _port_pos(ed, in_port)
    QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, a)
    QTest.mouseMove(vp, (a + b) / 2)
    QTest.mouseMove(vp, b)
    QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, b)
    assert len(ed.circuit.wires) == 1
    assert ed.sim.is_on(light.id)

    # undo removes the wire, redo puts it back
    ed.undo()
    assert len(ed.circuit.wires) == 0
    ed.redo()
    assert len(ed.circuit.wires) == 1

    # dragging the wire's end off the input unplugs it
    b = _port_pos(ed, ed.scene.nodes[light.id].inputs[0])
    QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, b)
    QTest.mouseMove(vp, b + QPoint(80, 120))
    QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, b + QPoint(80, 120))
    assert len(ed.circuit.wires) == 0


def test_double_click_flips_a_switch(window):
    from circuitforge.builds import BY_ID
    ed = window.editor
    ed.open_circuit(BY_ID["solar_starter"].make())
    QApplication.processEvents()
    sw = ed.circuit.find("Light Switch")
    light = ed.circuit.find("Ceiling Light 1")
    assert ed.sim.is_on(light.id)
    item = ed.scene.nodes[sw.id]
    ed.view.centerOn(item)
    pos = ed.view.mapFromScene(item.sceneBoundingRect().center())
    QTest.mouseDClick(ed.view.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    assert not ed.sim.is_on(light.id)


def test_save_and_reopen(window, tmp_path):
    from circuitforge.builds import BY_ID
    ed = window.editor
    ed.open_circuit(BY_ID["airlock"].make())
    path = tmp_path / "airlock.cfb"
    assert ed._write(path)
    assert not ed.dirty
    ed.new()
    assert not ed.circuit.nodes
    assert ed.open_path(path)
    assert len(ed.circuit.nodes) == len(BY_ID["airlock"].circuit.nodes)


def test_night_and_calculator(window):
    from circuitforge.builds import BY_ID
    ed = window.editor
    ed.open_circuit(BY_ID["solar_starter"].make())
    ed.day_btn.click()
    assert not ed.sim.daytime
    assert ed.sim.totals.generation == 0
    window.calculator.want_editor_build.emit()
    assert window.calculator.dev_spins["ceiling_light"].value() == 3
    assert window.calculator.bat_spins["battery_medium"].value() == 1


def test_reference_adds_to_editor(window):
    window.reference.show_part("sam_site")
    window.reference.add_requested.emit("sam_site")
    assert any(n.part == "sam_site" for n in window.editor.circuit.nodes.values())
    assert window.stack.currentIndex() == 0


def test_models_view_toggle_and_wiring(window):
    ed = window.editor
    ed.set_view_mode("models")
    assert window.builds.mode_btn.isChecked()
    vp = ed.view.viewport()
    bat = ed.circuit.nodes[ed.scene.add_part("battery_small", QPointF(0, 0))]
    light = ed.circuit.nodes[ed.scene.add_part("ceiling_light", QPointF(400, 0))]
    ed.view.fit()
    QApplication.processEvents()
    a = _port_pos(ed, ed.scene.nodes[bat.id].outputs[0])
    b = _port_pos(ed, ed.scene.nodes[light.id].inputs[0])
    QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, a)
    QTest.mouseMove(vp, b)
    QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, b)
    assert len(ed.circuit.wires) == 1 and ed.sim.is_on(light.id)
    # switching back keeps wires attached to the right slots
    ed.set_view_mode("panels")
    w = next(iter(ed.scene.wires.values()))
    assert w.path().pointAtPercent(0) == ed.scene.nodes[bat.id].outputs[0].scene_point()
    from circuitforge.config import Settings
    assert Settings().get("view_mode") == "panels"
