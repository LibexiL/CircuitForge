"""Every premade build works and every save file round-trips."""

import pytest

from circuitforge import components as C
from circuitforge.budget import BudgetInput, compute, from_circuit
from circuitforge.builds import BUILDS, LIBRARY_CATEGORIES, run_checks
from circuitforge.model import Circuit, CircuitError


@pytest.mark.parametrize("build", BUILDS, ids=[b.id for b in BUILDS])
def test_build_works(build):
    assert build.checks, "every build needs a check script"
    assert run_checks(build) == []


@pytest.mark.parametrize("build", BUILDS, ids=[b.id for b in BUILDS])
def test_build_round_trips_through_a_file(build, tmp_path):
    path = tmp_path / "b.cfb"
    build.make().save(path)
    loaded = Circuit.load(path)
    assert loaded.to_dict() == build.make().to_dict()


def test_every_library_category_has_builds():
    for cat in LIBRARY_CATEGORIES:
        assert sum(b.category == cat for b in BUILDS) >= 3, cat
    assert len({b.id for b in BUILDS}) == len(BUILDS)


def test_builds_dont_overlap_on_the_canvas():
    from circuitforge.ui_metrics import NODE_WIDTH, node_height
    for b in BUILDS:
        boxes = [(n.x, n.y, n.x + NODE_WIDTH, n.y + node_height(n.defn)) for n in b.circuit.nodes.values()]
        for i, a in enumerate(boxes):
            for o in boxes[i + 1:]:
                assert not (a[0] < o[2] and o[0] < a[2] and a[1] < o[3] and o[1] < a[3]), b.id


def test_bad_files_are_refused(tmp_path):
    p = tmp_path / "x.cfb"
    p.write_text("{not json")
    with pytest.raises(CircuitError):
        Circuit.load(p)
    p.write_text('{"format": "something else"}')
    with pytest.raises(CircuitError):
        Circuit.load(p)
    p.write_text('{"format": "circuitforge", "version": 1, "nodes": [{"id": "a", "part": "flux_capacitor"}], "wires": []}')
    with pytest.raises(CircuitError):
        Circuit.load(p)


def test_part_data_is_consistent():
    for p in C.PARTS:
        assert p.category in C.CATEGORIES
        if p.passthrough:
            assert p.outputs[-1] == "Passthrough"
        if p.kind == "battery":
            assert p.capacity and p.max_output
    assert C.get("battery_large").capacity == 24000 and C.get("battery_large").max_output == 100
    assert C.get("battery_medium").capacity == 9000 and C.get("battery_medium").max_output == 50
    assert C.get("battery_small").capacity == 400 and C.get("battery_small").max_output == 15
    assert C.get("auto_turret").consumption == 10 and C.get("sam_site").consumption == 25


def test_budget_verdicts():
    # 2 turrets on a wind turbine: covered day and night
    b = compute(BudgetInput({"auto_turret": 2}, {"wind_turbine": (1, 50)}, {"battery_large": 1}))
    assert b.verdict == "sustainable"
    # solar only with a battery: survives the night, and the day refills it
    b = compute(BudgetInput({"auto_turret": 1}, {"solar_panel": (2, 100)}, {"battery_medium": 1}))
    assert b.night_need == 10 * 15
    assert b.verdict == "sustainable"
    # solar, no battery: dark at night
    b = compute(BudgetInput({"ceiling_light": 2}, {"solar_panel": (1, 100)}, {}))
    assert b.verdict == "short"
    # not enough even by day
    b = compute(BudgetInput({"sam_site": 1}, {"solar_panel": (1, 100)}, {"battery_large": 1}))
    assert b.verdict == "short"
    # battery output cap
    b = compute(BudgetInput({"auto_turret": 6}, {"solar_panel": (4, 100)}, {"battery_medium": 1}))
    assert any("only put out 50" in n for n in b.notes)


def test_budget_from_circuit():
    bi = from_circuit(next(b for b in BUILDS if b.id == "battery_bank").make())
    assert bi.devices["auto_turret"] == 2
    assert bi.batteries["battery_large"] == 2
    assert bi.generators["wind_turbine"][0] == 1


def test_every_part_has_a_model_drawing():
    from circuitforge import models as M
    for p in C.PARTS:
        assert p.id in M.MODELS, p.id
    assert M.check("on", "open", {}) and not M.check("on", "off", {})
    assert M.check(["p:on", "!p:x"], "idle", {"on": True})
    assert M.check("has:people", "on", {"people": 2}) and not M.check("has:people", "on", {"people": 0})
    assert M.fill_text("{charge}%", {"charge": 40}) == "40%"
