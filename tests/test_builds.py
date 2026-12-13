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
            assert 0 <= p.pass_out < len(p.outputs)
        if p.kind == "battery":
            assert p.capacity and p.max_output
    assert C.get("battery_large").capacity == 24000 and C.get("battery_large").max_output == 100
    assert C.get("battery_medium").capacity == 9000 and C.get("battery_medium").max_output == 50
    assert C.get("battery_small").capacity == 400 and C.get("battery_small").max_output == 15
    assert C.get("auto_turret").consumption == 10 and C.get("sam_site").consumption == 25
    assert C.get("tesla_coil").consumption == 35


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


# Slots checked against the official Rust Wiki and wiki.rustclash.com (December 2026).
VERIFIED_SLOTS = {
    "solar_panel": ((), ("Electric Output",)),
    "wind_turbine": ((), ("Power Out",)),
    "small_generator": (("Force Start", "Force Stop"), ("Power Out",)),
    "water_wheel": ((), ("Power Out",)),
    "test_generator": ((), ("Power Output 1", "Power Output 2", "Power Output 3")),
    "battery_small": (("Power In",), ("Power Output", "Fully Charged")),
    "battery_medium": (("Power In",), ("Power Output", "Fully Charged")),
    "battery_large": (("Power In",), ("Power Output", "Fully Charged")),
    "root_combiner": (("Root Power 1", "Root Power 2"), ("Combined Power Out",)),
    "splitter": (("Power In",), ("Power Out 1", "Power Out 2", "Power Out 3")),
    "branch": (("Power In",), ("Power Out", "Branch Out")),
    "switch": (("Power In", "Switch On", "Switch Off"), ("Power Out",)),
    "smart_switch": (("Power In", "Switch On", "Switch Off"), ("Power Out",)),
    "blocker": (("Power In", "Block Passthrough"), ("Power Out",)),
    "and_switch": (("Input A", "Input B"), ("Power Out",)),
    "or_switch": (("Input A", "Input B"), ("Power Out",)),
    "xor_switch": (("Input A", "Input B"), ("Power Out",)),
    "timer": (("Power In", "Toggle On"), ("Power Out",)),
    "memory_cell": (("Power In", "Set", "Reset", "Toggle"), ("Output", "Inverted Output")),
    "rand_switch": (("Power In", "Set", "Reset"), ("Power Out",)),
    "counter": (("Power In", "Increment Counter", "Decrement Counter", "Reset Counter"), ("Passthrough",)),
    "button": (("Power In",), ("Power Out",)),
    "pressure_pad": (("Power In",), ("Power Out",)),
    "hbhf_sensor": (("Power In",), ("Power Out",)),
    "laser_detector": (("Power In",), ("Power Out",)),
    "seismic_sensor": (("Power In",), ("Power Out",)),
    "storage_monitor": (("Power In",), ("Passthrough", "Power Out")),
    "digital_clock": (("Power In",), ("Power Out",)),
    "rf_broadcaster": (("Power In",), ()),
    "rf_receiver": (("Power In",), ("Power Out",)),
    "auto_turret": (("Power In",), ("Has Target", "Low Ammo", "No Ammo")),
    "sam_site": (("Power In", "Invert Mode"), ("Has Target", "Low Ammo", "No Ammo", "Passthrough")),
    "search_light": (("Power In",), ("Passthrough",)),
    "tesla_coil": (("Power In",), ()),
    "smart_alarm": (("Power In",), ("Power Out",)),
    "audio_alarm": (("Power In",), ()),
    "reactive_target": (("Power In", "Reset", "Lower"), ("Power Out",)),
    "door_controller": (("Power In", "Open", "Close"), ("Passthrough",)),
    "igniter": (("Power In",), ()),
    "electric_furnace": (("Power In",), ()),
    "elevator": (("Power In", "Call Elevator"), ("Power Out",)),
    "boom_box": (("Power In", "Toggle Play"), ()),
    "industrial_conveyor": (("Power In", "Turn On", "Turn Off"), ("Passthrough", "Filter Fail", "Filter Pass")),
    "industrial_crafter": (("Power In", "Toggle", "Turn On", "Turn Off"), ()),
    "telephone": (("Power In",), ("Call Passthrough",)),
    "neon_large_animated": (("Power In", "Frame 1", "Frame 2", "Frame 3", "Frame 4", "Frame 5"), ("Passthrough",)),
}
VERIFIED_USE = {"hbhf_sensor": 1, "laser_detector": 1, "seismic_sensor": 1, "storage_monitor": 1, "digital_clock": 1,
                "rf_broadcaster": 1, "rf_receiver": 1, "auto_turret": 10, "sam_site": 25, "search_light": 10,
                "tesla_coil": 35, "cctv_camera": 3, "ptz_camera": 3, "smart_alarm": 1, "audio_alarm": 1, "reactive_target": 1,
                "door_controller": 1, "ceiling_light": 2, "spot_light": 5, "tripod_spot_light": 5, "chandelier": 4,
                "neon_small": 2, "neon_medium": 4, "neon_large": 6, "neon_medium_animated": 5, "neon_large_animated": 7,
                "electric_heater": 3, "electric_furnace": 3, "igniter": 2, "water_pump": 5, "water_purifier": 5, "fridge": 5,
                "mini_fridge": 2, "hopper": 8, "elevator": 5, "car_lift": 5, "vending_machine": 5, "computer_station": 5,
                "boom_box": 10, "industrial_conveyor": 1, "industrial_crafter": 1, "storage_adaptor": 1, "telephone": 1}


@pytest.mark.parametrize("pid", sorted(VERIFIED_SLOTS))
def test_slots_match_the_game(pid):
    ins, outs = VERIFIED_SLOTS[pid]
    p = C.get(pid)
    assert (p.inputs, p.outputs) == (ins, outs)


def test_power_use_matches_the_game():
    for pid, use in VERIFIED_USE.items():
        assert C.get(pid).consumption == use, pid
    for pid in ("switch", "splitter", "branch", "root_combiner", "timer", "memory_cell", "counter", "blocker", "pressure_pad"):
        assert C.get(pid).consumption == 0, pid


def test_old_files_with_old_slot_names_still_open(tmp_path):
    import json
    old = {"format": "circuitforge", "version": 1, "name": "old", "nodes": [
        {"id": "a", "part": "solar_panel"}, {"id": "b", "part": "solar_panel"}, {"id": "c", "part": "root_combiner"},
        {"id": "d", "part": "battery_large"}, {"id": "e", "part": "counter"}, {"id": "f", "part": "button"}],
        "wires": [{"from": ["a", "Power Out"], "to": ["c", "Power In A"]}, {"from": ["b", "Power Out"], "to": ["c", "Power In B"]},
                  {"from": ["c", "Power Out"], "to": ["d", "Power In"]}, {"from": ["f", "Power Out"], "to": ["e", "Increment"]}]}
    p = tmp_path / "old.cfb"
    p.write_text(json.dumps(old))
    c = Circuit.load(p)
    assert len(c.wires) == 4
