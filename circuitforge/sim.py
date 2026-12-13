"""Simulates power flowing through a circuit, the way Rust does it.

Each tick, every part reads the power on its input wires and decides what to put on its
outputs. Ticks repeat until nothing changes, so loops and feedback settle the same way they
do in game. Time-based parts (timers, buttons, clock alarms, batteries) advance by the tick's
duration.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import components as C
from .model import Circuit, Node

MAX_SETTLE = 64


@dataclass
class NodeState:
    ins: list[int] = field(default_factory=list)
    outs: list[int] = field(default_factory=list)
    prev: list[int] = field(default_factory=list)
    status: str = "off"       # on, off, under, idle, open, closed, charging
    text: str = ""
    draw: int = 0             # rW this part uses itself
    charge: float = 0.0       # batteries, rWm
    charging: int = 0         # batteries, rW accepted on Power In
    remaining: float = 0.0    # timers, buttons, clock alarms (seconds)
    load: float = 0.0         # sources: rW drawn from this source
    mix: dict = field(default_factory=dict)  # sources feeding each output, by share


@dataclass
class Totals:
    generation: int = 0       # rW being produced by generators right now
    generation_max: int = 0   # rW generators could make at full sun/wind
    load: int = 0             # rW used by devices
    charging: int = 0         # rW going into batteries
    stored: float = 0.0       # rWm in batteries
    capacity: int = 0         # rWm
    battery_out: float = 0.0  # rW batteries are supplying
    battery_max_out: int = 0
    runtime_min: float | None = None  # minutes until batteries are empty at this rate (None = not draining)
    devices_on: int = 0
    devices: int = 0


class Simulator:
    def __init__(self, circuit: Circuit, daytime: bool = True, seed: int | None = None):
        self.circuit = circuit
        self.daytime = daytime
        self.rng = random.Random(seed)
        self.wire_power: dict[str, int] = {}
        self.states: dict[str, NodeState] = {}
        self.totals = Totals()
        self.warnings: list[tuple[str, str]] = []  # (node id or "", message)
        self.rf_active: set[int] = set()
        self.clock = 0.0
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self) -> None:
        """Back to the starting state: batteries at their starting charge, timers stopped."""
        self.states = {}
        self.wire_power = {wid: 0 for wid in self.circuit.wires}
        self.rf_active = set()
        self.clock = 0.0
        for n in self.circuit.nodes.values():
            self.states[n.id] = self._fresh(n)
        self.tick(0.0)

    def _fresh(self, n: Node) -> NodeState:
        d = n.defn
        st = NodeState(ins=[0] * len(d.inputs), outs=[0] * len(d.outputs), prev=[0] * len(d.inputs))
        if d.kind == "battery":
            st.charge = d.capacity * max(0, min(100, int(n.param("charge")))) / 100
        return st

    def sync(self) -> None:
        """Pick up parts and wires added or removed since the last tick, keeping running state."""
        for nid in list(self.states):
            if nid not in self.circuit.nodes:
                del self.states[nid]
        for n in self.circuit.nodes.values():
            st = self.states.get(n.id)
            d = n.defn
            if st is None or len(st.ins) != len(d.inputs) or len(st.outs) != len(d.outputs):
                self.states[n.id] = self._fresh(n)
        self.wire_power = {wid: self.wire_power.get(wid, 0) for wid in self.circuit.wires}

    # ------------------------------------------------------------------ interaction
    def action(self, node_id: str) -> str:
        """What double-clicking a part does in game (flip a switch, press a button...).

        Returns a short description of what happened, or "" if the part has no action."""
        n = self.circuit.nodes.get(node_id)
        if not n:
            return ""
        st, d, p = self.states[node_id], n.defn, n.params
        k = d.kind
        msg = ""
        if k == "switch":
            p["on"] = not bool(n.param("on")); msg = "on" if p["on"] else "off"
        elif k == "generator":
            p["running"] = not bool(n.param("running")); msg = "running" if p["running"] else "stopped"
        elif k == "button":
            st.remaining = float(n.param("press_time")); msg = "pressed"
        elif k == "pad":
            p["pressed"] = not bool(n.param("pressed")); msg = "stepped on" if p["pressed"] else "released"
        elif k == "hbhf":
            p["people"] = 0 if int(n.param("people")) else 1; msg = f"{p['people']} people"
        elif k == "sensor":
            p["tripped"] = not bool(n.param("tripped")); msg = "triggered" if p["tripped"] else "clear"
        elif k == "monitor":
            st.remaining = float(n.param("pulse_time")); msg = "contents changed"
        elif k == "target":
            p["down"] = not bool(n.param("down")); msg = "knocked down" if p["down"] else "standing"
        elif k == "machine":
            p["on"] = not bool(n.param("on")); msg = "on" if p["on"] else "off"
        elif k == "fluidswitch":
            p["open"] = not bool(n.param("open")); msg = "open" if p["open"] else "closed"
        elif k == "seismic":
            p["level"] = 0 if int(n.param("level")) else 2; msg = "explosion" if p["level"] else "quiet"
        elif k == "clock":
            st.remaining = float(n.param("ring_time")); msg = "ringing"
        elif k == "rf_transmitter":
            p["sending"] = not bool(n.param("sending")); msg = "sending" if p["sending"] else "released"
        elif k in ("turret", "sam"):
            p["has_target"] = not bool(n.param("has_target")); msg = "target spotted" if p["has_target"] else "no target"
        elif k == "timer":
            st.remaining = float(n.param("duration")); msg = "started"
        elif k == "memory":
            p["stored"] = not bool(n.param("stored")); msg = "set" if p["stored"] else "reset"
        elif k == "rand":
            p["on"] = self.rng.random() < 0.5; msg = "passing" if p["on"] else "blocked"
        elif k == "counter":
            p["count"] = min(999, int(n.param("count")) + 1); msg = f"count {p['count']}"
        else:
            return ""
        self.tick(0.0)
        return msg

    # ------------------------------------------------------------------ ticking
    def tick(self, dt: float) -> None:
        """Advance the simulation by dt seconds and settle every wire."""
        self.sync()
        self.clock += dt
        if dt > 0:
            for n in self.circuit.nodes.values():
                st = self.states[n.id]
                if st.remaining > 0:
                    st.remaining = max(0.0, st.remaining - dt)

        nodes = list(self.circuit.nodes.values())
        into = {}  # (node, port) -> wire id
        for w in self.circuit.wires.values():
            into[(w.dst, w.dst_port)] = w.id
        out_wired = {(w.src, w.src_port) for w in self.circuit.wires.values()}

        for _ in range(MAX_SETTLE):
            for n in nodes:
                st = self.states[n.id]
                st.ins = [self.wire_power.get(into.get((n.id, i), ""), 0) for i in range(len(n.defn.inputs))]
            rf = set()
            for n in nodes:
                st = self.states[n.id]
                connected_in = {i for i in range(len(n.defn.inputs)) if (n.id, i) in into}
                connected_out = [i for i in range(len(n.defn.outputs)) if (n.id, i) in out_wired]
                st.outs = self._evaluate(n, st, connected_in, connected_out, rf)
                st.prev = list(st.ins)
            new = {}
            for w in self.circuit.wires.values():
                outs = self.states[w.src].outs
                new[w.id] = outs[w.src_port] if w.src_port < len(outs) else 0
            stable = new == self.wire_power and rf == self.rf_active
            self.wire_power = new
            self.rf_active = rf
            if stable:
                break

        self._account(dt, into)

    # ------------------------------------------------------------------ parts
    def _evaluate(self, n: Node, st: NodeState, cin: set[int], cout: list[int], rf: set[int]) -> list[int]:
        d, k = n.defn, n.defn.kind
        ins = st.ins
        i0 = ins[0] if ins else 0
        nout = len(d.outputs)
        outs = [0] * nout
        st.draw = 0

        def rising(i: int) -> bool:
            return ins[i] > 0 and (st.prev[i] if i < len(st.prev) else 0) <= 0

        def use(c: int) -> bool:
            """A part that uses c rW: on if it gets enough."""
            if i0 >= c and i0 > 0:
                st.draw = c
                return True
            st.status = "under" if i0 > 0 else "off"
            return False

        st.text = ""
        st.status = "idle"

        if k in C.GENERATOR_KINDS:
            if k == "solar":
                v = d.max_output * int(n.param("sun")) // 100 if self.daytime else 0
            elif k == "wind":
                v = d.max_output * int(n.param("wind")) // 100
            elif k == "generator":
                if rising(0):
                    n.params["running"] = True
                if rising(1):
                    n.params["running"] = False
                v = d.max_output if n.param("running") else 0
            elif k == "waterwheel":
                v = d.max_output * int(n.param("flow")) // 100
            else:
                v = d.max_output
            for j in range(nout):  # the Test Generator gives full power on each of its outputs
                outs[j] = max(0, v)
            st.status = "on" if v > 0 else "off"
            st.text = f"Makes {v} rW" if v > 0 else ("Night: no sun" if k == "solar" and not self.daytime else "Making nothing")

        elif k == "battery":
            st.charging = min(i0, d.max_charge)
            if st.charge >= d.capacity - 0.01:
                # A full battery only takes in enough to cover what it is giving out.
                st.charging = min(st.charging, int(-(-st.load // 0.8)))
            usable = st.charge >= 0.5
            outs[0] = d.max_output if usable else 0
            if nout > 1:
                outs[1] = 1 if st.charge >= d.capacity - 0.5 else 0  # Fully Charged signal
            pct = 100 * st.charge / d.capacity if d.capacity else 0
            st.status = "charging" if st.charging > 0 else ("on" if usable else "off")
            st.text = f"{pct:.0f}% · {st.charge:,.0f} rWm" if usable else "Empty"

        elif k == "combiner":
            outs[0] = ins[0] + ins[1]
            st.status = "on" if outs[0] else "idle"

        elif k == "splitter":
            if cout:
                share, extra = divmod(i0, len(cout))
                for j, port in enumerate(cout):
                    outs[port] = share + (1 if j < extra else 0)
            st.status = "on" if i0 else "idle"

        elif k == "branch":
            amount = max(1, int(n.param("amount")))
            b = min(amount, i0) if 1 in cout else 0
            outs[1], outs[0] = b, i0 - b
            st.status = "on" if i0 else "idle"
            st.text = f"Branch {amount} rW"

        elif k == "switch":
            if ins[1] > 0:
                n.params["on"] = True
            if ins[2] > 0:
                n.params["on"] = False
            on = bool(n.param("on"))
            outs[0] = i0 if on else 0
            st.status = "on" if on and i0 else ("idle" if on else "off")
            st.text = "Switched on" if on else "Switched off"

        elif k == "blocker":
            blocked = ins[1] > 0
            outs[0] = 0 if blocked else i0
            st.status = "off" if blocked else ("on" if i0 else "idle")
            st.text = "Blocking" if blocked else "Passing"

        elif k in ("and", "or", "xor"):
            a, b = ins[0], ins[1]
            if k == "and":
                outs[0] = max(a, b) if a > 0 and b > 0 else 0
            elif k == "or":
                outs[0] = max(a, b)
            else:
                outs[0] = (a or b) if (a > 0) != (b > 0) else 0
            st.status = "on" if outs[0] else "idle"

        elif k == "timer":
            if rising(1):
                st.remaining = float(n.param("duration"))
            running = st.remaining > 0
            outs[0] = i0 if running else 0
            st.status = "on" if running and i0 else "idle"
            st.text = f"{st.remaining:.0f} s left" if running else f"Stopped ({n.param('duration')} s)"

        elif k == "memory":
            if ins[1] > 0:
                n.params["stored"] = True
            if ins[2] > 0:
                n.params["stored"] = False
            if rising(3):
                n.params["stored"] = not bool(n.param("stored"))
            bit = bool(n.param("stored"))
            outs[0] = i0 if bit else 0
            outs[1] = 0 if bit else i0
            st.status = "on" if bit else "idle"
            st.text = "Stored: ON" if bit else "Stored: OFF"

        elif k == "rand":
            if rising(1):
                n.params["on"] = self.rng.random() < 0.5
            if ins[2] > 0:
                n.params["on"] = False
            on = bool(n.param("on"))
            outs[0] = i0 if on else 0
            st.status = "on" if on and i0 else "idle"
            st.text = "Passing" if on else "Blocked"

        elif k == "counter":
            count = int(n.param("count"))
            if rising(1):
                count = min(999, count + 1)
            if rising(2):
                count = max(0, count - 1)
            if ins[3] > 0:
                count = 0
            n.params["count"] = count
            target = int(n.param("target"))
            show = n.param("mode") == "Show power"
            passing = show or count >= target
            outs[0] = i0 if passing else 0
            st.status = "on" if passing and i0 else "idle"
            st.text = f"Shows {i0}" if show else f"Count {count} / {target}"

        elif k == "button":
            pressed = st.remaining > 0
            outs[0] = i0 if pressed else 0
            st.status = "on" if pressed and i0 else "idle"
            st.text = "Pressed" if pressed else "Not pressed"

        elif k == "pad":
            pressed = bool(n.param("pressed"))
            outs[0] = i0 if pressed else 0
            st.status = "on" if pressed and i0 else "idle"
            st.text = "Stepped on" if pressed else "Nobody on it"

        elif k == "hbhf":
            people = int(n.param("people"))
            if use(d.consumption):
                outs[0] = min(i0 - d.consumption, people) if people > 0 else 0
                st.status = "on"
                st.text = f"Sees {people}" if people else "Watching"

        elif k == "sensor":
            if use(d.consumption):
                hit = bool(n.param("tripped"))
                outs[0] = i0 - d.consumption if hit else 0
                st.status = "on"
                st.text = ("Has items" if d.id == "storage_monitor" else "Beam broken") if hit else (
                    "Empty" if d.id == "storage_monitor" else "Beam clear")

        elif k == "monitor":
            if use(d.consumption):
                outs[0] = i0 - d.consumption
                pulsing = st.remaining > 0
                outs[1] = i0 - d.consumption if pulsing else 0
                st.status = "on"
                st.text = "Contents changed" if pulsing else "Watching"

        elif k == "target":
            if rising(2):
                n.params["down"] = True
            if rising(1):
                n.params["down"] = False
            if use(d.consumption):
                down = bool(n.param("down"))
                outs[0] = i0 - d.consumption if down else 0
                st.status = "on"
                st.text = "Knocked down" if down else "Standing"

        elif k == "machine":
            names = d.inputs
            if "Turn On" in names and rising(names.index("Turn On")):
                n.params["on"] = True
            if "Turn Off" in names and rising(names.index("Turn Off")):
                n.params["on"] = False
            if "Toggle" in names and rising(names.index("Toggle")):
                n.params["on"] = not bool(n.param("on"))
            running = bool(n.param("on"))
            if running and use(d.consumption):
                st.status = "on"
                st.text = "Running"
                if d.pass_out >= 0:
                    outs[d.pass_out] = i0 - d.consumption
                flt = n.param("filter") if "filter" in n.params else "None"
                if "Filter Pass" in d.outputs and flt == "Matches filter":
                    outs[d.outputs.index("Filter Pass")] = 1
                if "Filter Fail" in d.outputs and flt == "Doesn't match":
                    outs[d.outputs.index("Filter Fail")] = 1
            elif not running:
                st.status = "idle"
                st.text = "Turned off"
                if d.pass_out >= 0:
                    outs[d.pass_out] = i0

        elif k == "fluidswitch":
            if rising(1):
                n.params["open"] = not bool(n.param("open"))
            is_open = bool(n.param("open"))
            st.status = "on" if is_open else "idle"
            st.text = ("Open" if is_open else "Closed") + (" · pumping" if i0 > 0 else "")

        elif k == "seismic":
            if use(d.consumption):
                level = int(n.param("level"))
                outs[0] = min(i0 - d.consumption, level) if level > 0 else 0
                st.status = "on"
                st.text = "Explosion!" if level else "Listening"

        elif k == "clock":
            if use(d.consumption):
                ringing = st.remaining > 0
                outs[0] = i0 - d.consumption if ringing else 0
                st.status = "on"
                st.text = "Ringing" if ringing else f"Alarm {n.param('alarm')}"

        elif k == "rf_broadcaster":
            if use(d.consumption):
                rf.add(int(n.param("frequency")))
                st.status = "on"
                st.text = f"Broadcasting {n.param('frequency')}"

        elif k == "rf_transmitter":
            sending = bool(n.param("sending"))
            if sending:
                rf.add(int(n.param("frequency")))
            st.status = "on" if sending else "idle"
            st.text = f"Sending {n.param('frequency')}" if sending else f"Freq {n.param('frequency')}"

        elif k == "rf_receiver":
            if use(d.consumption):
                hearing = int(n.param("frequency")) in self.rf_active
                outs[0] = i0 - d.consumption if hearing else 0
                st.status = "on"
                st.text = f"Hearing {n.param('frequency')}" if hearing else f"Listening {n.param('frequency')}"

        elif k in ("turret", "sam"):
            if use(d.consumption):
                spare = i0 - d.consumption
                flags = [bool(n.param("has_target")), bool(n.param("low_ammo")), bool(n.param("no_ammo"))]
                for j, f in enumerate(flags):  # each signal that fires sends 1 rW
                    if f and spare >= 1:
                        outs[j] = 1
                        spare -= 1
                if k == "sam":
                    outs[3] = spare
                st.status = "on"
                st.text = "Target!" if flags[0] else "Armed"
                if k == "sam" and ins[1] > 0:
                    st.text += " · inverted"

        elif k == "door":
            if use(d.consumption):
                outs[0] = i0 - d.consumption
                if 1 in cin or 2 in cin:
                    if rising(1):
                        n.params["open"] = True
                    if rising(2):
                        n.params["open"] = False
                    is_open = bool(n.param("open"))
                else:
                    is_open = True
                st.status = "open" if is_open else "closed"
                st.text = "Door open" if is_open else "Door closed"
            else:
                st.text = "Door closed"

        elif k == "device":
            if use(d.consumption):
                st.status = "on"
                if d.pass_out >= 0:
                    outs[d.pass_out] = i0 - d.consumption

        if st.status == "under":
            st.text = f"Needs {d.consumption}, gets {i0}"
        elif st.status == "off" and not st.text:
            st.text = "No power"
        elif st.status == "on" and not st.text and st.draw:
            st.text = f"Uses {st.draw} rW"
        return outs

    # ------------------------------------------------------------------ accounting
    def _account(self, dt: float, into: dict) -> None:
        nodes = self.circuit.nodes
        wires = self.circuit.wires

        # Which sources feed each output, by share. Settle the same way as power.
        for n in nodes.values():
            self.states[n.id].mix = {}
        for _ in range(MAX_SETTLE):
            changed = False
            for n in nodes.values():
                st, k = self.states[n.id], n.defn.kind
                if k in C.GENERATOR_KINDS or k == "battery":
                    mix = {n.id: 1.0}
                else:
                    def in_mix(i: int) -> dict:
                        wid = into.get((n.id, i))
                        if not wid:
                            return {}
                        return self.states[wires[wid].src].mix
                    if k == "combiner":
                        mix = _blend([(in_mix(0), st.ins[0]), (in_mix(1), st.ins[1])])
                    elif k in ("and", "or", "xor"):
                        a, b = st.ins[0], st.ins[1]
                        mix = in_mix(0) if a >= b and a > 0 else in_mix(1)
                    elif n.defn.inputs:
                        mix = in_mix(0)
                    else:
                        mix = {}
                if mix != st.mix:
                    st.mix = mix
                    changed = True
            if not changed:
                break

        # Charge every user of power to the sources feeding it.
        load: dict[str, float] = {}

        def charge_to(node_id: str, amount: float) -> None:
            wid = into.get((node_id, 0))
            if not wid or amount <= 0:
                return
            for src, share in self.states[wires[wid].src].mix.items():
                load[src] = load.get(src, 0.0) + amount * share

        t = Totals()
        for n in nodes.values():
            st, d = self.states[n.id], n.defn
            if st.draw:
                charge_to(n.id, st.draw)
                t.load += st.draw
            if d.kind == "battery" and st.charging:
                charge_to(n.id, st.charging)
            if d.consumption > 0:
                t.devices += 1
                if st.draw:
                    t.devices_on += 1

        minutes = dt / 60.0
        battery_charge_in = 0.0
        for n in nodes.values():
            st, d = self.states[n.id], n.defn
            st.load = load.get(n.id, 0.0)
            if d.kind in C.GENERATOR_KINDS:
                t.generation += st.outs[0] * (len(st.outs) if d.kind == "testgen" else 1) if st.outs else 0
                t.generation_max += d.max_output * (len(d.outputs) if d.kind == "testgen" else 1)
                if st.status == "on":
                    made = st.outs[0] * (len(st.outs) if d.kind == "testgen" else 1)
                    st.text = f"Makes {made} rW · {min(st.load, made):.0f} used"
            elif d.kind == "battery":
                t.charging += st.charging
                t.battery_out += st.load
                t.battery_max_out += d.max_output
                battery_charge_in += st.charging * 0.8
                if minutes > 0:
                    st.charge += (st.charging * 0.8 - st.load) * minutes
                    st.charge = max(0.0, min(float(d.capacity), st.charge))
                t.stored += st.charge
                t.capacity += d.capacity
                if st.charge >= 0.5:
                    pct = 100 * st.charge / d.capacity
                    parts = [f"{pct:.0f}%"]
                    if st.load:
                        parts.append(f"out {st.load:.0f}")
                    if st.charging:
                        parts.append(f"in {st.charging}")
                    st.text = " · ".join(parts)
        drain = t.battery_out - battery_charge_in
        t.runtime_min = t.stored / drain if drain > 0.01 else None
        self.totals = t
        self._warn(into)

    def _warn(self, into: dict) -> None:
        out: list[tuple[str, str]] = []
        nodes, wires = self.circuit.nodes, self.circuit.wires
        for n in nodes.values():
            st, d = self.states[n.id], n.defn
            if st.status == "under":
                out.append((n.id, f"{n.title} gets {st.ins[0]} rW but needs {d.consumption} rW."))
            if d.kind == "combiner":
                for i in (0, 1):
                    wid = into.get((n.id, i))
                    if wid and nodes[wires[wid].src].defn.kind not in C.ROOT_KINDS:
                        src = nodes[wires[wid].src]
                        out.append((n.id, f"{n.title}: {src.title} isn't a root source, so it won't combine in game. "
                                          "Wire generators, batteries or other Root Combiners straight in."))
            if d.kind in ("turret", "sam") and st.draw:
                aux_wired = any(w.src == n.id and w.src_port < 3 for w in wires.values())  # signal outputs
                if aux_wired and st.ins[0] <= d.consumption:
                    out.append((n.id, f"{n.title}'s signal outputs need {d.consumption + 1} rW; it only gets {st.ins[0]}."))
            if d.kind == "battery" and st.charge < 0.5:
                out.append((n.id, f"{n.title} is empty."))
            if d.kind == "branch" and st.ins and st.ins[0] and 1 in [w.src_port for w in wires.values() if w.src == n.id]:
                amount = int(n.param("amount"))
                if st.ins[0] < amount:
                    out.append((n.id, f"{n.title} is set to {amount} rW but only gets {st.ins[0]}."))
            if d.kind == "rf_receiver" and st.draw:
                freq = int(n.param("frequency"))
                senders = [m for m in nodes.values() if m.defn.kind in ("rf_broadcaster", "rf_transmitter")
                           and int(m.param("frequency")) == freq]
                if not senders:
                    out.append((n.id, f"{n.title}: nothing broadcasts on frequency {freq}."))
        self.warnings = out

    # ------------------------------------------------------------------ helpers
    def power_in(self, node_id: str, port: int = 0) -> int:
        st = self.states.get(node_id)
        return st.ins[port] if st and port < len(st.ins) else 0

    def is_on(self, node_id: str) -> bool:
        return self.states[node_id].status in ("on", "open", "charging")


def _blend(parts: list[tuple[dict, float]]) -> dict:
    total = sum(w for _, w in parts if w > 0)
    if total <= 0:
        return {}
    out: dict = {}
    for mix, w in parts:
        if w <= 0:
            continue
        for k, v in mix.items():
            out[k] = out.get(k, 0.0) + v * w / total
    return out


def format_minutes(minutes: float | None) -> str:
    if minutes is None:
        return "Not draining"
    if minutes >= 60 * 24 * 30:
        return "Over a month"
    m = int(round(minutes))
    d, rem = divmod(m, 60 * 24)
    h, mm = divmod(rem, 60)
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {mm:02d}m"
    return f"{mm} min"
