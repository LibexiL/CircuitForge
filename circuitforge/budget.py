"""Power budget math for the calculator: will this base keep its lights on through the night?"""

from __future__ import annotations

from dataclasses import dataclass

from . import components as C

EFFICIENCY = 0.8  # batteries store at most 80% of what goes in


@dataclass
class BudgetInput:
    devices: dict[str, int]                  # part id -> how many
    generators: dict[str, tuple[int, int]]   # part id -> (how many, average output %)
    batteries: dict[str, int]                # part id -> how many
    day_min: float = 45.0
    night_min: float = 15.0


@dataclass
class Budget:
    draw: int
    gen_day: float
    gen_night: float
    storage: int
    battery_out: int
    charge_limit: int
    net_day: float
    net_night: float
    night_need: float          # rWm the batteries must cover over one night
    day_store: float           # rWm the batteries can take in over one day
    runtime_min: float | None  # batteries alone, full to empty
    full_charge_min: float | None
    verdict: str               # "sustainable", "survives", "short", "no-power", "idle"
    notes: list[str]


def compute(b: BudgetInput) -> Budget:
    draw = sum(C.get(pid).consumption * q for pid, q in b.devices.items() if q > 0)
    gen_day = gen_night = 0.0
    for pid, (q, pct) in b.generators.items():
        if q <= 0:
            continue
        part = C.get(pid)
        out = part.max_output * q * max(0, min(100, pct)) / 100
        gen_day += out
        if part.kind != "solar":
            gen_night += out
    storage = sum(C.get(pid).capacity * q for pid, q in b.batteries.items() if q > 0)
    battery_out = sum(C.get(pid).max_output * q for pid, q in b.batteries.items() if q > 0)
    charge_limit = sum(C.get(pid).max_charge * q for pid, q in b.batteries.items() if q > 0)

    net_day, net_night = gen_day - draw, gen_night - draw
    night_need = max(0.0, -net_night) * b.night_min
    day_in = min(max(0.0, net_day), charge_limit) if storage else 0.0
    day_store = min(storage, day_in * EFFICIENCY * b.day_min)
    runtime = storage / draw if draw and storage else None
    full = storage / (day_in * EFFICIENCY) if day_in > 0 and storage else None

    notes: list[str] = []
    if draw == 0:
        verdict = "idle"
    elif gen_day == 0 and storage == 0:
        verdict = "no-power"
    elif net_day < 0:
        verdict = "short"
        notes.append(f"Even in daytime your generators make {gen_day:.0f} rW for {draw} rW of devices.")
    elif net_night >= 0:
        verdict = "sustainable"
        notes.append("Your generators cover everything day and night.")
    elif storage == 0:
        verdict = "short"
        notes.append("Nothing runs at night without a battery.")
    elif night_need > storage:
        verdict = "short"
        notes.append(f"A night needs {night_need:,.0f} rWm but the batteries hold {storage:,} rWm.")
    elif day_store >= night_need:
        verdict = "sustainable"
        notes.append("Daytime surplus refills what the batteries use overnight.")
    else:
        verdict = "survives"
        notes.append(f"The batteries get through a night, but a day only puts back {day_store:,.0f} of the "
                     f"{night_need:,.0f} rWm used. They'll slowly run down.")

    if storage and draw > battery_out and gen_night < draw:
        notes.append(f"Your batteries can only put out {battery_out} rW together, less than the {draw} rW of devices. "
                     "Add batteries and combine them with a Root Combiner.")
    if storage and net_day > charge_limit:
        notes.append(f"The batteries can only take in {charge_limit} rW together, so {net_day - charge_limit:.0f} rW of daytime power goes unused.")
    if b.devices.get("sam_site") and not b.batteries.get("battery_large"):
        notes.append("A SAM Site needs 25 rW: plan at least one Large Battery for it.")
    return Budget(draw, gen_day, gen_night, storage, battery_out, charge_limit, net_day, net_night, night_need,
                  day_store, runtime, full, verdict, notes)


def from_circuit(circuit) -> BudgetInput:
    devices: dict[str, int] = {}
    gens: dict[str, tuple[int, int]] = {}
    bats: dict[str, int] = {}
    for n in circuit.nodes.values():
        d = n.defn
        if d.kind in C.GENERATOR_KINDS and d.kind != "testgen":
            q, pct = gens.get(d.id, (0, 0))
            p = {"solar": "sun", "wind": "wind", "waterwheel": "flow"}.get(d.kind)
            this = int(n.param(p)) if p else (100 if n.param("running") else 0)
            gens[d.id] = (q + 1, round((pct * q + this) / (q + 1)))
        elif d.kind == "battery":
            bats[d.id] = bats.get(d.id, 0) + 1
        elif d.consumption > 0 and d.calc:
            devices[d.id] = devices.get(d.id, 0) + 1
    return BudgetInput(devices, gens, bats)
