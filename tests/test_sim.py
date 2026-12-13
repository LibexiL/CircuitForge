"""The simulator follows Rust's electricity rules."""

import pytest

from circuitforge import components as C
from circuitforge.model import Circuit, CircuitError
from circuitforge.sim import Simulator, format_minutes


def source(c, amount):
    """A wire end that carries exactly `amount` rW: a Test Generator into a Branch."""
    gen = c.add("test_generator")
    br = c.add("branch", params={"amount": amount})
    c.connect(gen.id, 0, br.id, 0)
    return br


def chain(c, *nodes):
    for a, b in zip(nodes, nodes[1:]):
        c.connect(a.id, 0, b.id, 0)


def test_passthrough_devices_take_their_share():
    c = Circuit()
    bat, l1, l2 = c.add("battery_small"), c.add("ceiling_light"), c.add("ceiling_light")
    chain(c, bat, l1, l2)
    s = Simulator(c)
    assert s.states[l1.id].ins[0] == 15
    assert s.states[l2.id].ins[0] == 13
    assert s.states[l2.id].outs[0] == 11
    assert s.totals.load == 4


def test_underpowered_device_is_off_and_warned():
    c = Circuit()
    sol, tur = c.add("solar_panel", params={"sun": 40}), c.add("auto_turret")
    chain(c, sol, tur)
    s = Simulator(c)
    assert s.states[tur.id].status == "under"
    assert s.totals.load == 0
    assert any("needs 10" in m for _, m in s.warnings)


def test_solar_is_dark_at_night():
    c = Circuit()
    sol, light = c.add("solar_panel"), c.add("ceiling_light")
    chain(c, sol, light)
    s = Simulator(c)
    assert s.is_on(light.id)
    s.daytime = False
    s.tick(0)
    assert not s.is_on(light.id)


def test_splitter_shares_evenly_with_no_loss():
    c = Circuit()
    gen = source(c, 10)
    sp = c.add("splitter")
    a, b, d = c.add("simple_light"), c.add("simple_light"), c.add("simple_light")
    c.connect(gen.id, "Branch Out", sp.id, 0)
    for i, n in enumerate((a, b, d)):
        c.connect(sp.id, i, n.id, 0)
    s = Simulator(c)
    assert s.states[sp.id].outs == [4, 3, 3]


def test_splitter_only_counts_wired_outputs():
    c = Circuit()
    gen, sp, a = source(c, 12), c.add("splitter"), c.add("simple_light")
    c.connect(gen.id, "Branch Out", sp.id, 0)
    c.connect(sp.id, 2, a.id, 0)
    assert Simulator(c).states[sp.id].outs == [0, 0, 12]


def test_branch_sends_exact_amount_and_passes_rest():
    c = Circuit()
    bat, br, tur, light = c.add("battery_large"), c.add("branch", params={"amount": 10}), c.add("auto_turret"), c.add("ceiling_light")
    c.connect(bat.id, 0, br.id, 0)
    c.connect(br.id, "Branch Out", tur.id, 0)
    c.connect(br.id, "Power Out", light.id, 0)
    s = Simulator(c)
    assert s.states[br.id].outs == [90, 10]
    assert s.is_on(tur.id)


def test_logic_uses_no_power():
    for pid in ("switch", "smart_switch", "splitter", "branch", "root_combiner", "blocker", "timer",
                "memory_cell", "counter", "rand_switch", "and_switch", "or_switch", "xor_switch"):
        assert C.get(pid).consumption == 0, pid


def test_root_combiner_adds_sources_and_flags_non_roots():
    c = Circuit()
    s1, s2, rc = c.add("solar_panel"), c.add("solar_panel"), c.add("root_combiner")
    c.connect(s1.id, 0, rc.id, 0)
    c.connect(s2.id, 0, rc.id, 1)
    sim = Simulator(c)
    assert sim.states[rc.id].outs[0] == 40
    assert not sim.warnings

    c2 = Circuit()
    bat, sw, sol, rc2 = c2.add("battery_large"), c2.add("switch"), c2.add("solar_panel"), c2.add("root_combiner")
    c2.connect(bat.id, 0, sw.id, 0)
    c2.connect(sw.id, 0, rc2.id, 0)
    c2.connect(sol.id, 0, rc2.id, 1)
    assert any("isn't a root source" in m for _, m in Simulator(c2).warnings)


def test_logic_gates():
    def gate(pid, a, b):
        c = Circuit()
        g = c.add(pid)
        for i, v in enumerate((a, b)):
            if v:
                src = source(c, v)
                c.connect(src.id, "Branch Out", g.id, i)
        return Simulator(c).states[g.id].outs[0]

    assert gate("and_switch", 5, 0) == 0 and gate("and_switch", 5, 8) == 8
    assert gate("or_switch", 0, 7) == 7 and gate("or_switch", 0, 0) == 0
    assert gate("xor_switch", 6, 0) == 6 and gate("xor_switch", 6, 6) == 0


def test_switch_remote_inputs():
    c = Circuit()
    bat, sw, light = c.add("battery_small"), c.add("switch", params={"on": False}), c.add("ceiling_light")
    chain(c, bat, sw, light)
    s = Simulator(c)
    assert not s.is_on(light.id)
    s.action(sw.id)
    assert s.is_on(light.id)


def test_blocker():
    c = Circuit()
    gen, bl, light = c.add("battery_small"), c.add("blocker"), c.add("simple_light")
    chain(c, gen, bl, light)
    s = Simulator(c)
    assert s.is_on(light.id)
    blk = c.add("battery_small")
    c.connect(blk.id, 0, bl.id, "Block Passthrough")
    s.tick(0)
    assert not s.is_on(light.id)


def test_timer_runs_for_its_duration():
    c = Circuit()
    gen, tm, light = c.add("battery_small"), c.add("timer", params={"duration": 10}), c.add("simple_light")
    chain(c, gen, tm, light)
    s = Simulator(c)
    assert not s.is_on(light.id)
    s.action(tm.id)
    assert s.is_on(light.id)
    s.tick(9)
    assert s.is_on(light.id)
    s.tick(2)
    assert not s.is_on(light.id)


def test_memory_cell_set_reset_toggle():
    c = Circuit()
    gen = c.add("battery_small")
    mem, a, b = c.add("memory_cell"), c.add("simple_light"), c.add("simple_light")
    c.connect(gen.id, 0, mem.id, "Power In")
    c.connect(mem.id, "Output", a.id, 0)
    c.connect(mem.id, "Inverted Output", b.id, 0)
    s = Simulator(c)
    assert not s.is_on(a.id) and s.is_on(b.id)
    s.action(mem.id)
    assert s.is_on(a.id) and not s.is_on(b.id)


def test_hbhf_needs_two_to_signal():
    c = Circuit()
    gen, hb, light = source(c, 2), c.add("hbhf_sensor", params={"people": 1}), c.add("simple_light")
    c.connect(gen.id, "Branch Out", hb.id, 0)
    c.connect(hb.id, 0, light.id, 0)
    s = Simulator(c)
    assert s.states[hb.id].outs[0] == 1
    c.nodes[gen.id].params["amount"] = 1
    s.tick(0)
    assert s.states[hb.id].outs[0] == 0


def test_rf_link():
    c = Circuit()
    gen, rx, door = c.add("battery_small"), c.add("rf_receiver", params={"frequency": 77}), c.add("door_controller")
    chain(c, gen, rx, door)
    tx = c.add("rf_transmitter", params={"frequency": 78})
    s = Simulator(c)
    s.action(tx.id)
    assert not s.is_on(door.id)  # wrong frequency
    c.nodes[tx.id].params["frequency"] = 77
    s.tick(0)
    assert s.is_on(door.id)


def test_turret_signal_outputs_need_eleven():
    c = Circuit()
    gen = source(c, 10)
    tur, alarm = c.add("auto_turret", params={"has_target": True}), c.add("smart_alarm")
    c.connect(gen.id, "Branch Out", tur.id, 0)
    c.connect(tur.id, "Has Target", alarm.id, 0)
    s = Simulator(c)
    assert s.is_on(tur.id) and not s.is_on(alarm.id)
    assert any("need 11" in m for _, m in s.warnings)
    c.nodes[gen.id].params["amount"] = 11
    s.tick(0)
    assert s.is_on(alarm.id)


def test_battery_drains_and_charges():
    c = Circuit()
    bat, tur = c.add("battery_medium"), c.add("auto_turret")
    chain(c, bat, tur)
    s = Simulator(c)
    s.tick(60 * 60)  # an hour at 10 rW
    assert s.states[bat.id].charge == pytest.approx(9000 - 600)
    assert s.totals.runtime_min == pytest.approx((9000 - 600) / 10)

    c2 = Circuit()
    sol, bat2 = c2.add("solar_panel"), c2.add("battery_small", params={"charge": 0})
    chain(c2, sol, bat2)
    s2 = Simulator(c2)
    s2.tick(60)  # a minute of 20 rW at 80%
    assert s2.states[bat2.id].charge == pytest.approx(16)


def test_full_battery_stops_taking_power():
    c = Circuit()
    sol, bat, light = c.add("solar_panel"), c.add("battery_large"), c.add("ceiling_light")
    chain(c, sol, bat, light)
    s = Simulator(c)
    for _ in range(3):
        s.tick(1)
    assert s.states[bat.id].charging == 3  # just covers the light's 2 rW at 80%


def test_empty_battery_gives_nothing():
    c = Circuit()
    bat, light = c.add("battery_small", params={"charge": 0}), c.add("ceiling_light")
    chain(c, bat, light)
    s = Simulator(c)
    assert not s.is_on(light.id)
    assert any("empty" in m for _, m in s.warnings)


def test_one_wire_per_slot():
    c = Circuit()
    bat, a, b = c.add("battery_small"), c.add("simple_light"), c.add("simple_light")
    c.connect(bat.id, 0, a.id, 0)
    with pytest.raises(CircuitError):
        c.connect(bat.id, 0, b.id, 0)
    with pytest.raises(CircuitError):
        c.connect(a.id, 0, a.id, 0)


def test_feedback_loops_settle():
    c = Circuit()
    gen, orr, sp = c.add("battery_small"), c.add("or_switch"), c.add("splitter")
    light = c.add("simple_light")
    c.connect(gen.id, 0, orr.id, 0)
    c.connect(orr.id, 0, sp.id, 0)
    c.connect(sp.id, 0, orr.id, 1)  # loop back into the OR
    c.connect(sp.id, 1, light.id, 0)
    s = Simulator(c)
    s.tick(1)
    assert s.is_on(light.id)


def test_format_minutes():
    assert format_minutes(None) == "Not draining"
    assert format_minutes(45) == "45 min"
    assert format_minutes(125) == "2h 05m"
    assert format_minutes(60 * 30) == "1d 6h"


def test_test_generator_gives_100_on_each_output():
    c = Circuit()
    gen = c.add("test_generator")
    lights = [c.add("ceiling_light") for _ in range(3)]
    for i, l in enumerate(lights):
        c.connect(gen.id, i, l.id, 0)
    s = Simulator(c)
    assert s.states[gen.id].outs == [100, 100, 100]
    assert all(s.states[l.id].ins[0] == 100 for l in lights)
    assert s.totals.generation_max == 300


def test_small_generator_force_start_and_stop():
    c = Circuit()
    gen = c.add("small_generator", params={"running": False})
    light = c.add("ceiling_light")
    c.connect(gen.id, 0, light.id, 0)
    start = c.add("button", label="Start")
    stop = c.add("button", label="Stop")
    src = c.add("test_generator")
    c.connect(src.id, 0, start.id, 0)
    c.connect(src.id, 1, stop.id, 0)
    c.connect(start.id, 0, gen.id, "Force Start")
    c.connect(stop.id, 0, gen.id, "Force Stop")
    s = Simulator(c)
    assert not s.is_on(light.id)
    s.action(start.id)
    assert s.is_on(light.id)
    s.tick(5)
    s.action(stop.id)
    assert not s.is_on(light.id)


def test_battery_fully_charged_signal():
    c = Circuit()
    bat = c.add("battery_small")
    alarm = c.add("smart_alarm")
    c.connect(bat.id, "Fully Charged", alarm.id, 0)
    s = Simulator(c)
    assert s.states[bat.id].outs[1] == 1 and s.is_on(alarm.id)
    c.nodes[bat.id].params["charge"] = 50
    s.reset()
    assert s.states[bat.id].outs[1] == 0


def test_turret_signals_send_one_rw_each():
    c = Circuit()
    gen = c.add("test_generator")
    tur = c.add("auto_turret", params={"has_target": True, "low_ammo": True, "no_ammo": True})
    c.connect(gen.id, 0, tur.id, 0)
    for i in range(3):
        c.connect(tur.id, i, c.add("smart_alarm").id, 0)
    s = Simulator(c)
    assert s.states[tur.id].outs == [1, 1, 1]
    c.nodes[gen.id].params.clear()
    c2 = Circuit()
    g2 = c2.add("battery_small")  # 15 rW: 10 for the turret leaves 5, still only 1 per signal
    t2 = c2.add("auto_turret", params={"has_target": True})
    c2.connect(g2.id, 0, t2.id, 0)
    assert Simulator(c2).states[t2.id].outs[0] == 1


def test_storage_monitor_passthrough_and_pulse():
    c = Circuit()
    bat, mon, a, b = c.add("battery_small"), c.add("storage_monitor"), c.add("simple_light"), c.add("smart_alarm")
    c.connect(bat.id, 0, mon.id, 0)
    c.connect(mon.id, "Passthrough", a.id, 0)
    c.connect(mon.id, "Power Out", b.id, 0)
    s = Simulator(c)
    assert s.is_on(a.id) and not s.is_on(b.id)
    s.action(mon.id)
    assert s.is_on(b.id)
    s.tick(2)
    assert not s.is_on(b.id)


def test_conveyor_turn_on_off():
    c = Circuit()
    bat, conv, light = c.add("battery_small"), c.add("industrial_conveyor"), c.add("simple_light")
    c.connect(bat.id, 0, conv.id, 0)
    c.connect(conv.id, "Passthrough", light.id, 0)
    s = Simulator(c)
    assert s.is_on(conv.id) and s.states[light.id].ins[0] == 14
    s.action(conv.id)
    assert not s.is_on(conv.id) and s.states[conv.id].draw == 0


def test_audio_alarm_has_no_output():
    assert C.get("audio_alarm").outputs == ()
