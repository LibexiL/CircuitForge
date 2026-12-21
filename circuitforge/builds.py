"""The premade builds library.

Each build is a working circuit plus a short write-up. Every build also carries a script of
checks (press this, wait that long, these parts should be on), which the tests run, so a build
in the library is known to work under the simulator's Rust rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import Circuit, Node

LIBRARY_CATEGORIES = ["Base power", "Defense", "Doors & access", "Lights & automation"]


@dataclass
class Build:
    id: str
    name: str
    category: str
    summary: str
    steps: list[str]
    notes: list[str] = field(default_factory=list)
    checks: list[tuple] = field(default_factory=list)
    circuit: Circuit = field(default_factory=Circuit)
    feedback: set = field(default_factory=set)   # wires that loop back, left out of the layout
    positions: dict = field(default_factory=dict)  # hand placement on the desktop: title -> (column, y)

    # ---- building helpers ----
    def add(self, part: str, label: str = "", **params) -> Node:
        return self.circuit.add(part, label=label, params=params)

    def wire(self, a: Node, a_port, b: Node, b_port=0, feedback: bool = False) -> None:
        w = self.circuit.connect(a.id, a_port, b.id, b_port)
        if feedback:
            self.feedback.add(w.id)

    def chain(self, *nodes: Node) -> None:
        """Wire each part's first output to the next part's Power In."""
        for a, b in zip(nodes, nodes[1:]):
            self.wire(a, 0, b, 0)

    def make(self) -> Circuit:
        """A fresh, editable copy of the circuit."""
        c = self.circuit.copy()
        c.name = self.name
        return c


def _finish(b: Build) -> Build:
    b.circuit.name = b.name
    b.circuit.description = b.summary
    b.circuit.auto_layout(skip=b.feedback)
    for title, (col, y) in b.positions.items():
        n = b.circuit.find(title)
        n.x, n.y = col * 250.0, float(y)
    return b


def _builds() -> list[Build]:
    out: list[Build] = []

    # ================================================================ BASE POWER
    b = Build("solar_starter", "Solar Starter", "Base power",
              "Two solar panels charge a Medium Battery that runs your lights through one switch.",
              ["Both Large Solar Panels feed a Root Combiner, which adds them up to 40 rW in full sun.",
               "The combined power charges a Medium Battery (9,000 rWm).",
               "The battery runs a chain of Ceiling Lights through one Switch. Each light takes 2 rW and passes the rest on."],
              ["At night the panels stop, and the battery keeps the lights on.",
               "Try the Night toggle in the editor and watch the battery take over."])
    s1, s2 = b.add("solar_panel", "Solar Panel 1"), b.add("solar_panel", "Solar Panel 2")
    rc = b.add("root_combiner")
    bat = b.add("battery_medium")
    sw = b.add("switch", "Light Switch")
    l1, l2, l3 = (b.add("ceiling_light", f"Ceiling Light {i}") for i in (1, 2, 3))
    b.wire(s1, 0, rc, 0); b.wire(s2, 0, rc, 1)
    b.chain(rc, bat, sw, l1, l2, l3)
    b.checks = [("on", ["Ceiling Light 1", "Ceiling Light 3"]), ("act", "Light Switch"), ("off", ["Ceiling Light 1"])]
    out.append(_finish(b))

    b = Build("hybrid_grid", "Wind + Solar Grid", "Base power",
              "A wind turbine and two solar panels charge a Large Battery for a turret, a furnace and lights.",
              ["Two solar panels go into one Root Combiner, and that combiner plus the Wind Turbine go into a second one. Combiners can feed combiners.",
               "Everything charges a Large Battery (24,000 rWm, 100 rW out).",
               "A Branch sends exactly 10 rW to the Auto Turret and passes the rest on.",
               "A Splitter shares what's left between an Electric Furnace, an Electric Heater and a Ceiling Light."],
              ["Put the turbine 3-4 floors up for better wind.",
               "Wind works at night, so the battery rarely runs dry."])
    s1, s2 = b.add("solar_panel", "Solar Panel 1"), b.add("solar_panel", "Solar Panel 2")
    wind = b.add("wind_turbine")
    rc1, rc2 = b.add("root_combiner", "Solar Combiner"), b.add("root_combiner", "Main Combiner")
    bat = b.add("battery_large")
    br = b.add("branch", "Turret Branch", amount=10)
    tur = b.add("auto_turret")
    sp = b.add("splitter")
    fur, heat, light = b.add("electric_furnace"), b.add("electric_heater"), b.add("ceiling_light")
    b.wire(s1, 0, rc1, 0); b.wire(s2, 0, rc1, 1)
    b.wire(rc1, 0, rc2, 0); b.wire(wind, 0, rc2, 1)
    b.chain(rc2, bat, br)
    b.wire(br, "Branch Out", tur); b.wire(br, "Power Out", sp)
    b.wire(sp, 0, fur); b.wire(sp, 1, heat); b.wire(sp, 2, light)
    b.checks = [("on", ["Auto Turret", "Electric Furnace", "Electric Heater", "Ceiling Light"])]
    out.append(_finish(b))

    b = Build("battery_bank", "200 rW Battery Bank", "Base power",
              "Two Large Batteries combined for 200 rW out: enough for a SAM Site, two turrets and lights.",
              ["The Wind Turbine's power is split to charge both Large Batteries.",
               "The two batteries go into a Root Combiner. Batteries count as root sources, so their outputs add up to 200 rW.",
               "Branches peel off 27 rW for the SAM Site and 10 rW for each Auto Turret.",
               "The SAM uses 25 of its 27 and passes 2 on to a Ceiling Light. Whatever is left at the end runs the Search Light."],
              ["Each battery only puts out 100 rW on its own. Combining is how you get past that cap.",
               "Splitters and Branches are fine for charging, but don't put one between a battery and a Root Combiner."])
    wind = b.add("wind_turbine")
    sp = b.add("splitter", "Charging Splitter")
    b1, b2 = b.add("battery_large", "Large Battery A"), b.add("battery_large", "Large Battery B")
    rc = b.add("root_combiner")
    br1 = b.add("branch", "SAM Branch", amount=27)
    sam = b.add("sam_site")
    br2 = b.add("branch", "Turret Branch 1", amount=10)
    t1 = b.add("auto_turret", "Auto Turret 1")
    br3 = b.add("branch", "Turret Branch 2", amount=10)
    t2 = b.add("auto_turret", "Auto Turret 2")
    search = b.add("search_light")
    light = b.add("ceiling_light")
    b.wire(wind, 0, sp); b.wire(sp, 0, b1); b.wire(sp, 1, b2)
    b.wire(b1, 0, rc, 0); b.wire(b2, 0, rc, 1)
    b.wire(rc, 0, br1)
    b.wire(br1, "Branch Out", sam); b.wire(br1, "Power Out", br2)
    b.wire(br2, "Branch Out", t1); b.wire(br2, "Power Out", br3)
    b.wire(br3, "Branch Out", t2); b.wire(br3, "Power Out", search)
    b.wire(sam, "Passthrough", light)
    b.checks = [("on", ["SAM Site", "Auto Turret 1", "Auto Turret 2", "Search Light", "Ceiling Light"])]
    out.append(_finish(b))

    b = Build("generator_backup", "Generator Backup", "Base power",
              "Solar during the day, plus a Small Generator you switch on for nights or raids.",
              ["Two solar panels feed a Root Combiner.",
               "That combiner and the Small Generator feed a second Root Combiner, which charges a Large Battery.",
               "The battery runs the base: an Auto Turret on a 10 rW Branch, then a Splitter for a Water Pump, a Fridge and a Ceiling Light."],
              ["Double-click the generator to start or stop it. It gives a steady 40 rW while it has Low Grade Fuel.",
               "Wire the generator into the battery, not straight into devices, so no fuel is wasted."])
    s1, s2 = b.add("solar_panel", "Solar Panel 1"), b.add("solar_panel", "Solar Panel 2")
    gen = b.add("small_generator", running=False)
    rc1, rc2 = b.add("root_combiner", "Solar Combiner"), b.add("root_combiner", "Main Combiner")
    bat = b.add("battery_large")
    br = b.add("branch", "Turret Branch", amount=10)
    tur = b.add("auto_turret")
    sp = b.add("splitter")
    pump, fridge, light = b.add("water_pump"), b.add("fridge"), b.add("ceiling_light")
    b.wire(s1, 0, rc1, 0); b.wire(s2, 0, rc1, 1)
    b.wire(rc1, 0, rc2, 0); b.wire(gen, 0, rc2, 1)
    b.chain(rc2, bat, br)
    b.wire(br, "Branch Out", tur); b.wire(br, "Power Out", sp)
    b.wire(sp, 0, pump); b.wire(sp, 1, fridge); b.wire(sp, 2, light)
    b.checks = [("on", ["Auto Turret", "Water Pump", "Fridge", "Ceiling Light"]),
                ("off", ["Small Generator"]), ("act", "Small Generator"), ("on", ["Small Generator"])]
    out.append(_finish(b))

    # ================================================================ DEFENSE
    b = Build("turret_line", "Turret Line", "Defense",
              "Three Auto Turrets fed from one Large Battery with Branches, the standard way to run turrets.",
              ["A Wind Turbine charges the Large Battery.",
               "Each Branch is set to 10 rW. Its Branch Out feeds one turret and its Power Out carries the rest to the next Branch.",
               "The battery's 100 rW covers all three turrets (30 rW) with plenty to spare for more."],
              ["Add a fourth turret by adding another Branch to the end of the chain.",
               "Using a Splitter for turrets wastes power: Branches give each turret exactly what it needs."])
    wind = b.add("wind_turbine")
    bat = b.add("battery_large")
    b.chain(wind, bat)
    prev = bat
    for i in (1, 2, 3):
        br = b.add("branch", f"Branch {i}", amount=10)
        t = b.add("auto_turret", f"Auto Turret {i}")
        b.wire(prev, 0 if prev is bat else "Power Out", br)
        b.wire(br, "Branch Out", t)
        prev = br
    b.checks = [("on", ["Auto Turret 1", "Auto Turret 2", "Auto Turret 3"])]
    out.append(_finish(b))

    b = Build("sleeping_turrets", "Sleeping Turrets (HBHF wake-up)", "Defense",
              "Turrets stay off and use no power until an HBHF Sensor sees someone, then run for 60 seconds.",
              ["A 2 rW Branch powers the HBHF Sensor: it uses 1 rW and needs the other to signal.",
               "When the sensor sees a player, its signal starts the Timer.",
               "The Timer passes the battery's power to the turrets for 60 seconds, then cuts it again.",
               "A Branch splits that power between the two Auto Turrets."],
              ["The battery lasts far longer because the turrets only draw power when someone is around.",
               "Double-click the HBHF Sensor to fake a player walking by."])
    bat = b.add("battery_large")
    br = b.add("branch", "Sensor Branch", amount=2)
    hb = b.add("hbhf_sensor")
    tm = b.add("timer", "Wake Timer", duration=60)
    br2 = b.add("branch", "Turret Branch", amount=10)
    t1, t2 = b.add("auto_turret", "Auto Turret 1"), b.add("auto_turret", "Auto Turret 2")
    b.wire(bat, 0, br)
    b.wire(br, "Branch Out", hb); b.wire(hb, 0, tm, "Toggle On")
    b.wire(br, "Power Out", tm, "Power In")
    b.wire(tm, 0, br2)
    b.wire(br2, "Branch Out", t1); b.wire(br2, "Power Out", t2)
    b.checks = [("off", ["Auto Turret 1", "Auto Turret 2"]),
                ("act", "HBHF Sensor"), ("on", ["Auto Turret 1", "Auto Turret 2"]),
                ("act", "HBHF Sensor"), ("tick", 61), ("off", ["Auto Turret 1"])]
    out.append(_finish(b))

    b = Build("turret_phone_alert", "Turret Alert to Phone", "Defense",
              "An Auto Turret that sounds an alarm and pings your phone for 20 seconds when it gets a target.",
              ["The Turret Branch gives the turret 11 rW: 10 to run, and 1 for its Has Target signal.",
               "When the turret locks on, Has Target sends a 1 rW signal to the Alarm Timer's Toggle On.",
               "A second Branch powers the Alarm Timer, which runs the Smart Alarm and Audio Alarm for 20 seconds.",
               "The Smart Alarm (1 rW) passes the rest on to the Audio Alarm (1 rW). Pair the Smart Alarm with the Rust+ app to get a notification."],
              ["A turret's signal outputs only send 1 rW, enough to trigger a Timer or Memory Cell but not to run a siren as well.",
               "The Audio Alarm has no output, so it always goes at the end of a line.",
               "Double-click the turret to fake a target."])
    wind = b.add("wind_turbine")
    bat = b.add("battery_large")
    br = b.add("branch", "Turret Branch", amount=11)
    tur = b.add("auto_turret")
    br2 = b.add("branch", "Alarm Branch", amount=2)
    tm = b.add("timer", "Alarm Timer", duration=20)
    sa = b.add("smart_alarm")
    aa = b.add("audio_alarm")
    light = b.add("search_light")
    b.chain(wind, bat, br)
    b.wire(br, "Branch Out", tur); b.wire(br, "Power Out", br2)
    b.wire(br2, "Branch Out", tm, "Power In"); b.wire(br2, "Power Out", light)
    b.wire(tur, "Has Target", tm, "Toggle On")
    b.wire(tm, 0, sa); b.wire(sa, 0, aa)
    b.checks = [("on", ["Auto Turret", "Search Light"]), ("off", ["Smart Alarm"]),
                ("act", "Auto Turret"), ("on", ["Smart Alarm", "Audio Alarm"]),
                ("act", "Auto Turret"), ("tick", 21), ("off", ["Smart Alarm", "Audio Alarm"])]
    out.append(_finish(b))

    b = Build("sam_defense", "SAM Site Air Defense", "Defense",
              "A SAM Site with a warning light that spins up when an aircraft is in range.",
              ["The Large Battery gives a 26 rW Branch to the SAM Site: 25 to run and 1 for its Has Target signal.",
               "Has Target lights a Siren Light while the SAM is shooting at something.",
               "The rest of the battery's power runs a Search Light."],
              ["A SAM Site is the biggest single draw in most bases (25 rW). A Medium Battery can't run one plus much else.",
               "Double-click the SAM Site to fake a helicopter."])
    wind = b.add("wind_turbine")
    bat = b.add("battery_large")
    br = b.add("branch", "SAM Branch", amount=26)
    sam = b.add("sam_site")
    siren = b.add("siren_light")
    search = b.add("search_light")
    b.chain(wind, bat, br)
    b.wire(br, "Branch Out", sam); b.wire(br, "Power Out", search)
    b.wire(sam, "Has Target", siren)
    b.checks = [("on", ["SAM Site", "Search Light"]), ("off", ["Siren Light"]),
                ("act", "SAM Site"), ("on", ["Siren Light"])]
    out.append(_finish(b))

    b = Build("raid_alarm", "Raid Alarm (latching)", "Defense",
              "A Seismic Sensor hears explosives, and the lights, siren and phone alert stay on until you reset them.",
              ["A Splitter feeds the Seismic Sensor, the Memory Cell's Power In and a reset Button.",
               "An explosion makes the sensor signal Set on the Memory Cell, which latches on.",
               "The Memory Cell's Output runs a Siren Light and a Smart Alarm, chained through their outputs, and an Audio Alarm at the end (it has no output).",
               "Pressing the Button signals Reset and turns everything off again."],
              ["Without the Memory Cell the alarm would only blip for the moment of the explosion.",
               "Double-click the Seismic Sensor to fake a C4 going off, then double-click it again to go quiet."])
    bat = b.add("battery_medium")
    sp = b.add("splitter")
    seis = b.add("seismic_sensor")
    btn = b.add("button", "Reset Button")
    mem = b.add("memory_cell", "Alarm Latch")
    siren, aa, sa = b.add("siren_light"), b.add("audio_alarm"), b.add("smart_alarm")
    b.wire(bat, 0, sp)
    b.wire(sp, 0, seis); b.wire(seis, 0, mem, "Set")
    b.wire(sp, 1, mem, "Power In")
    b.wire(sp, 2, btn); b.wire(btn, 0, mem, "Reset")
    b.wire(mem, "Output", siren); b.chain(siren, sa, aa)
    b.checks = [("off", ["Siren Light"]), ("act", "Seismic Sensor"), ("on", ["Siren Light", "Audio Alarm", "Smart Alarm"]),
                ("act", "Seismic Sensor"), ("on", ["Siren Light"]),
                ("act", "Reset Button"), ("off", ["Siren Light", "Smart Alarm"])]
    out.append(_finish(b))

    b = Build("laser_tripwire", "Laser Tripwire", "Defense",
              "A Laser Detector across a hallway that sets off a siren and flasher when someone walks through.",
              ["A Small Battery charged by a solar panel powers the Laser Detector (1 rW).",
               "While the beam is broken, the detector passes power on.",
               "That power runs a Flasher Light, and its Passthrough feeds an Audio Alarm at the end of the line."],
              ["Add a Memory Cell after the detector to keep the alarm going after the intruder has passed.",
               "Double-click the Laser Detector to break the beam."])
    sol = b.add("solar_panel")
    bat = b.add("battery_small")
    las = b.add("laser_detector")
    fl = b.add("flasher_light")
    aa = b.add("audio_alarm")
    b.chain(sol, bat, las, fl, aa)
    b.checks = [("off", ["Flasher Light"]), ("act", "Laser Detector"), ("on", ["Flasher Light", "Audio Alarm"])]
    out.append(_finish(b))

    # ================================================================ DOORS & ACCESS
    b = Build("rf_garage", "RF Garage Door", "Doors & access",
              "Open your garage door from your car with a handheld RF Transmitter.",
              ["A solar panel keeps a Small Battery charged.",
               "The battery powers an RF Receiver set to frequency 4560.",
               "While the receiver hears that frequency, it passes power to the Door Controller, which opens the door.",
               "Set your handheld RF Transmitter to the same frequency."],
              ["Pick a frequency nobody else would guess. Anyone on the same frequency can open it.",
               "Double-click the transmitter to hold its button."])
    sol = b.add("solar_panel")
    bat = b.add("battery_small")
    rx = b.add("rf_receiver", frequency=4560)
    door = b.add("door_controller", "Garage Door")
    tx = b.add("rf_transmitter", "Handheld Remote", frequency=4560)
    b.chain(sol, bat, rx, door)
    b.checks = [("off", ["Garage Door"]), ("act", "Handheld Remote"), ("on", ["Garage Door"]),
                ("act", "Handheld Remote"), ("off", ["Garage Door"])]
    out.append(_finish(b))

    b = Build("pressure_door", "Pressure Pad Door", "Doors & access",
              "A hands-free door that opens while you stand on a Pressure Pad.",
              ["A Small Battery powers the Pressure Pad.",
               "While someone stands on the pad, it passes power to the Door Controller and the door opens.",
               "Step off and the door closes."],
              ["Hide the pad under a floor tile, or put it inside so only people already in can use it.",
               "Anyone can step on it: don't use it as your only outer door."])
    bat = b.add("battery_small")
    pad = b.add("pressure_pad")
    door = b.add("door_controller", "Door")
    b.chain(bat, pad, door)
    b.checks = [("off", ["Door"]), ("act", "Pressure Pad"), ("on", ["Door"]), ("act", "Pressure Pad"), ("off", ["Door"])]
    out.append(_finish(b))

    b = Build("button_timer_door", "Button Door with Auto-Close", "Doors & access",
              "Press a button and the door opens for 5 seconds, then shuts on its own.",
              ["A Splitter powers both the Button and the Timer.",
               "The button's quick pulse starts the Timer through Toggle On.",
               "The Timer powers the Door Controller for 5 seconds, then cuts it and the door closes."],
              ["Change the Timer's duration to keep the door open longer.",
               "Great for vehicle bays where you'd forget to close the door."])
    bat = b.add("battery_small")
    sp = b.add("splitter")
    btn = b.add("button")
    tm = b.add("timer", "Door Timer", duration=5)
    door = b.add("door_controller", "Door")
    b.wire(bat, 0, sp)
    b.wire(sp, 0, btn); b.wire(btn, 0, tm, "Toggle On")
    b.wire(sp, 1, tm, "Power In")
    b.wire(tm, 0, door)
    b.checks = [("off", ["Door"]), ("act", "Button"), ("on", ["Door"]), ("tick", 2), ("on", ["Door"]),
                ("tick", 4), ("off", ["Door"])]
    out.append(_finish(b))

    b = Build("airlock", "Airlock (one door at a time)", "Doors & access",
              "Two doors that can never be open together, so nobody can rush through behind you.",
              ["A Splitter powers two Switches, one for each door.",
               "Each Switch goes through a Blocker to its Door Controller.",
               "Each Door Controller's Passthrough goes to the other door's Blocker. While door A is open, door B's power is blocked, and the other way round."],
              ["Close the first door before you open the second.",
               "Swap the Switches for Buttons and Timers if you want the doors to close by themselves."])
    bat = b.add("battery_small")
    sp = b.add("splitter")
    swa, swb = b.add("switch", "Switch A", on=False), b.add("switch", "Switch B", on=False)
    bla, blb = b.add("blocker", "Blocker A"), b.add("blocker", "Blocker B")
    da, db = b.add("door_controller", "Door A"), b.add("door_controller", "Door B")
    b.wire(bat, 0, sp)
    b.wire(sp, 0, swa); b.wire(sp, 1, swb)
    b.chain(swa, bla, da)
    b.chain(swb, blb, db)
    b.wire(da, "Passthrough", blb, "Block Passthrough", feedback=True)
    b.wire(db, "Passthrough", bla, "Block Passthrough", feedback=True)
    b.checks = [("off", ["Door A", "Door B"]), ("act", "Switch A"), ("on", ["Door A"]),
                ("act", "Switch B"), ("off", ["Door B"]), ("on", ["Door A"]),
                ("act", "Switch A"), ("on", ["Door B"]), ("off", ["Door A"])]
    out.append(_finish(b))

    b = Build("counter_lock", "Three-Press Door Lock", "Doors & access",
              "The door only opens after the button has been pressed three times. A second button clears it.",
              ["A Splitter powers the Counter, the press Button and the Clear Button.",
               "Each press of the first Button signals Increment Counter.",
               "The Counter is set to a target of 3. At 3 it passes power on to the Door Controller.",
               "The Clear Button signals Reset Counter, putting the count back to 0 and closing the door."],
              ["Hide the Clear Button inside so the door locks behind you.",
               "Change the target to make the sequence longer."])
    bat = b.add("battery_small")
    sp = b.add("splitter")
    btn = b.add("button", "Press Button")
    clr = b.add("button", "Clear Button")
    cnt = b.add("counter", target=3)
    door = b.add("door_controller", "Door")
    b.wire(bat, 0, sp)
    b.wire(sp, 0, cnt, "Power In")
    b.wire(sp, 1, btn); b.wire(btn, 0, cnt, "Increment Counter")
    b.wire(sp, 2, clr); b.wire(clr, 0, cnt, "Reset Counter")
    b.wire(cnt, 0, door)
    b.checks = [("off", ["Door"]),
                ("act", "Press Button"), ("tick", 4), ("act", "Press Button"), ("tick", 4), ("off", ["Door"]),
                ("act", "Press Button"), ("tick", 4), ("on", ["Door"]),
                ("act", "Clear Button"), ("off", ["Door"])]
    out.append(_finish(b))

    # ================================================================ LIGHTS & AUTOMATION
    b = Build("day_night_lights", "Day/Night Auto Lights", "Lights & automation",
              "Lights that switch on at dusk and off at dawn by themselves, using two Digital Clocks and a Memory Cell.",
              ["A Splitter powers two Digital Clocks and the Memory Cell's Power In.",
               "The Dusk clock has an alarm at 19:00 and is wired to Set. The Dawn clock has an alarm at 07:00 and is wired to Reset.",
               "A clock alarm is only a short pulse, so the Memory Cell remembers it and keeps its Output on.",
               "The Memory Cell's Output runs a chain of Ceiling Lights."],
              ["Set the alarm times in game to match your server's day cycle.",
               "Double-click a clock to make it ring now."])
    sol = b.add("solar_panel")
    bat = b.add("battery_medium")
    sp = b.add("splitter")
    dusk = b.add("digital_clock", "Dusk Clock", alarm="19:00")
    dawn = b.add("digital_clock", "Dawn Clock", alarm="07:00")
    mem = b.add("memory_cell", "Light Latch")
    l1, l2, l3 = (b.add("ceiling_light", f"Ceiling Light {i}") for i in (1, 2, 3))
    b.chain(sol, bat, sp)
    b.wire(sp, 0, dusk); b.wire(dusk, 0, mem, "Set")
    b.wire(sp, 1, dawn); b.wire(dawn, 0, mem, "Reset")
    b.wire(sp, 2, mem, "Power In")
    b.wire(mem, "Output", l1); b.chain(l1, l2, l3)
    b.checks = [("off", ["Ceiling Light 1"]), ("act", "Dusk Clock"), ("on", ["Ceiling Light 1", "Ceiling Light 3"]),
                ("tick", 10), ("on", ["Ceiling Light 1"]),
                ("act", "Dawn Clock"), ("off", ["Ceiling Light 1"])]
    out.append(_finish(b))

    b = Build("two_way_switch", "Two-Way Light Switch", "Lights & automation",
              "Control one set of lights from two switches, like a hallway with a switch at each end.",
              ["A Splitter powers two Switches.",
               "Both Switches go into an XOR Switch, which passes power when exactly one of them is on.",
               "Flipping either switch changes the XOR's output, so either one turns the lights on or off."],
              ["An OR Switch here would need both switches off to turn the lights off. XOR lets either one toggle them.",
               "Double-click either switch to try it."])
    bat = b.add("battery_small")
    sp = b.add("splitter")
    swa, swb = b.add("switch", "Hall Switch A", on=False), b.add("switch", "Hall Switch B", on=False)
    xor = b.add("xor_switch")
    l1, l2 = b.add("ceiling_light", "Ceiling Light 1"), b.add("ceiling_light", "Ceiling Light 2")
    b.wire(bat, 0, sp)
    b.wire(sp, 0, swa); b.wire(sp, 1, swb)
    b.wire(swa, 0, xor, "Input A"); b.wire(swb, 0, xor, "Input B")
    b.chain(xor, l1, l2)
    b.checks = [("off", ["Ceiling Light 1"]), ("act", "Hall Switch A"), ("on", ["Ceiling Light 1", "Ceiling Light 2"]),
                ("act", "Hall Switch B"), ("off", ["Ceiling Light 1"]), ("act", "Hall Switch A"), ("on", ["Ceiling Light 1"])]
    out.append(_finish(b))

    b = Build("winter_farm", "Winter Farm Heat & Light", "Lights & automation",
              "Keeps a farm room warm and lit through cold nights on solar power.",
              ["Two solar panels go into a Root Combiner and charge a Medium Battery.",
               "One Switch turns the whole room on or off.",
               "Two Electric Heaters and two Ceiling Lights are chained through their Passthroughs: 3 + 3 + 2 + 2 = 10 rW."],
              ["Plants grow better warm and lit. Heaters only need to be near the planters.",
               "At 10 rW the Medium Battery lasts about 15 hours with no sun."])
    s1, s2 = b.add("solar_panel", "Solar Panel 1"), b.add("solar_panel", "Solar Panel 2")
    rc = b.add("root_combiner")
    bat = b.add("battery_medium")
    sw = b.add("switch", "Farm Switch")
    h1, h2 = b.add("electric_heater", "Electric Heater 1"), b.add("electric_heater", "Electric Heater 2")
    l1, l2 = b.add("ceiling_light", "Ceiling Light 1"), b.add("ceiling_light", "Ceiling Light 2")
    b.wire(s1, 0, rc, 0); b.wire(s2, 0, rc, 1)
    b.chain(rc, bat, sw, h1, h2, l1, l2)
    b.checks = [("on", ["Electric Heater 1", "Electric Heater 2", "Ceiling Light 2"])]
    out.append(_finish(b))

    STAGES = 20     # stage 20 is the grand finale
    GAP = 15        # seconds between stages
    SHOW = 315      # master timer: how long the show rail stays powered
    b = Build("fireworks_show", "Fireworks Show (20 stages + grand finale)", "Lights & automation",
              f"Press your RF remote and {STAGES - 1} stages fire {GAP} seconds apart, then a 9-igniter grand finale "
              f"at {(STAGES - 1) * GAP // 60}:{(STAGES - 1) * GAP % 60:02d}. Runs on wind power.",
              ["Two Wind Turbines each charge a Large Battery. The Show Battery powers the fireworks; the Control Battery runs the start signal and the timers.",
               "Your handheld RF Transmitter (frequency 1221) is the start button. The Remote Receiver at base hears it and powers the RF Broadcaster, which sends the start signal on 2026.",
               "The Launch Receiver (2026) hears the broadcast. Start Branch C sends 1 rW to start the Master Timer and the rest down the START rail.",
               f"The Master Timer ({SHOW} s) powers the SHOW rail for the length of the show. Each SHOW rail branch gives its stage 2 rW.",
               "The START rail (1 rW per branch) starts every stage timer at the same moment, and the POWER rail (1 rW per branch) keeps each timer running.",
               f"Each stage timer holds its Blocker shut. Stage 2 waits {GAP} s, stage 3 waits {2 * GAP} s, and so on, so the stages go off one after another {GAP} seconds apart. Stage 1 has no timer and fires straight away.",
               f"Stage {STAGES} is the grand finale: its Blocker feeds a Splitter into three more Splitters and 9 Igniters, all lit at once.",
               f"At {SHOW} s the Master Timer stops, the SHOW rail goes dead and every Igniter shuts off."],
              ["Fireworks are used up when they launch. Load each stage with the fireworks you want in that burst; its Igniter lights everything next to it at once. The finale's 9 Igniters can light a big cluster.",
               "In Rust the handheld remote is itself a transmitter, so the Remote Receiver and RF Broadcaster relay its press to the launch rig on 2026. Set your remote to 1221.",
               f"Want slower stages? Change each stage timer to (stage - 1) x your gap, and make the Master Timer a few seconds longer than the last stage.",
               "Press the remote again after the show to run it again (after reloading the fireworks).",
               "In CircuitForge, double-click the Show Remote twice (press, release) to start it, and watch the stages light up left to right."])
    wt_show, wt_ctrl = b.add("wind_turbine", "Wind Turbine 1"), b.add("wind_turbine", "Wind Turbine 2")
    bat_show = b.add("battery_large", "Show Battery")
    bat_ctrl = b.add("battery_large", "Control Battery")
    master = b.add("timer", "Master Timer", duration=SHOW)
    remote = b.add("rf_transmitter", "Show Remote", frequency=1221)
    br_remote = b.add("branch", "Remote Branch", amount=5)
    rx_remote = b.add("rf_receiver", "Remote Receiver", frequency=1221)
    bc = b.add("rf_broadcaster", "RF Broadcaster", frequency=2026)
    br_launch = b.add("branch", "Launch Branch", amount=25)
    rx_launch = b.add("rf_receiver", "Launch Receiver", frequency=2026)
    br_c = b.add("branch", "Start Branch C", amount=1)
    b.wire(wt_show, 0, bat_show); b.wire(wt_ctrl, 0, bat_ctrl)
    b.wire(bat_show, "Power Output", master, "Power In")
    b.wire(bat_ctrl, "Power Output", br_remote)
    b.wire(br_remote, "Branch Out", rx_remote); b.wire(rx_remote, 0, bc)
    b.wire(br_remote, "Power Out", br_launch)
    b.wire(br_launch, "Branch Out", rx_launch); b.wire(rx_launch, 0, br_c)
    b.wire(br_c, "Branch Out", master, "Toggle On")
    show_feed, start_feed, power_feed = (master, 0), (br_c, "Power Out"), (br_launch, "Power Out")
    for k in range(1, STAGES + 1):
        last = k == STAGES
        if last:
            show_out = show_feed                      # the finale takes what's left of the SHOW rail
        else:
            sb = b.add("branch", f"Show Rail {k}", amount=2)
            b.wire(show_feed[0], show_feed[1], sb)
            show_out, show_feed = (sb, "Branch Out"), (sb, "Power Out")
        if k == 1:
            ig = b.add("igniter", "Stage 1 Igniter")
            b.wire(show_out[0], show_out[1], ig)
            continue
        if last:
            start_out, power_out = start_feed, power_feed
        else:
            st = b.add("branch", f"Start Rail {k}", amount=1)
            pw = b.add("branch", f"Power Rail {k}", amount=1)
            b.wire(start_feed[0], start_feed[1], st); b.wire(power_feed[0], power_feed[1], pw)
            start_out, start_feed = (st, "Branch Out"), (st, "Power Out")
            power_out, power_feed = (pw, "Branch Out"), (pw, "Power Out")
        tm = b.add("timer", f"Stage {k} Timer", duration=(k - 1) * GAP)
        blk = b.add("blocker", f"Stage {k} Blocker")
        b.wire(power_out[0], power_out[1], tm, "Power In")
        b.wire(start_out[0], start_out[1], tm, "Toggle On")
        b.wire(show_out[0], show_out[1], blk, "Power In")
        b.wire(tm, 0, blk, "Block Passthrough")
        if not last:
            b.wire(blk, 0, b.add("igniter", f"Stage {k} Igniter"))
        else:
            fs = b.add("splitter", "Finale Splitter")
            b.wire(blk, 0, fs)
            for j in range(3):
                sub = b.add("splitter", f"Finale Splitter {'ABC'[j]}")
                b.wire(fs, j, sub)
                for i in range(3):
                    b.wire(sub, i, b.add("igniter", f"Finale Igniter {j * 3 + i + 1}"))

    # layout like a rail diagram: stage columns left to right, rails along the bottom
    col = lambda k: 3 + k
    b.positions = {
        "Wind Turbine 1": (0, 450), "Show Battery": (1, 450), "Master Timer": (2, 450),
        "Launch Receiver": (2, 600), "Start Branch C": (3, 600),
        "Wind Turbine 2": (0, 750), "Control Battery": (1, 750), "Remote Branch": (2, 750), "Launch Branch": (3, 750),
        "Show Remote": (1, 900), "Remote Receiver": (2, 900), "RF Broadcaster": (3, 900),
        "Stage 1 Igniter": (col(1), 0),
        "Finale Splitter": (col(STAGES), 0),
    }
    for k in range(1, STAGES + 1):
        c = col(k)
        if k < STAGES:
            b.positions[f"Show Rail {k}"] = (c, 450)
            b.positions[f"Stage {k} Igniter"] = (c, 0)
        if k > 1:
            b.positions.update({f"Stage {k} Timer": (c, 300), f"Stage {k} Blocker": (c, 150)})
        if 1 < k < STAGES:
            b.positions.update({f"Start Rail {k}": (c, 600), f"Power Rail {k}": (c, 750)})
    for j in range(3):
        b.positions[f"Finale Splitter {'ABC'[j]}"] = (col(STAGES) - 4 + 4 * j, -170)
    for i in range(9):
        b.positions[f"Finale Igniter {i + 1}"] = (col(STAGES) - 3 + 4 * (i // 3) + i % 3, -340)

    def stages(*ks):
        return [f"Stage {k} Igniter" for k in ks]
    finale = [f"Finale Igniter {i}" for i in range(1, 10)]
    every = stages(*range(1, STAGES)) + finale
    b.checks = [("off", every),
                ("act", "Show Remote"), ("act", "Show Remote"),        # press and release
                ("on", stages(1)), ("off", stages(*range(2, STAGES)) + finale),
                ("tick", GAP), ("on", stages(1, 2)), ("off", stages(*range(3, STAGES)) + finale),
                ("tick", GAP), ("on", stages(1, 2, 3)), ("off", stages(4, 19) + finale),
                ("tick", GAP * 15), ("on", stages(*range(1, 19))), ("off", stages(19) + finale),
                ("tick", GAP), ("on", stages(*range(1, 20))), ("off", finale),
                ("tick", GAP), ("on", every),
                ("tick", SHOW - (STAGES - 1) * GAP), ("off", every)]
    out.append(_finish(b))

    b = Build("smart_switch_base", "Phone-Controlled Base", "Lights & automation",
              "Turn your turret, lights and furnace on and off from the Rust+ app with Smart Switches.",
              ["A Large Battery feeds a Branch chain: 10 rW for the turret line, then the rest for the base.",
               "Each circuit goes through its own Smart Switch, paired with the Rust+ app.",
               "A Storage Monitor on the tool cupboard reports upkeep to your phone (1 rW)."],
              ["Pair each Smart Switch and the Storage Monitor with a hammer.",
               "Turning the furnace off when you log out saves the battery for the turret."])
    wind = b.add("wind_turbine")
    bat = b.add("battery_large")
    br1 = b.add("branch", "Turret Branch", amount=10)
    ss1 = b.add("smart_switch", "Turret Smart Switch")
    tur = b.add("auto_turret")
    br2 = b.add("branch", "Monitor Branch", amount=1)
    mon = b.add("storage_monitor", "TC Storage Monitor")
    sp = b.add("splitter")
    ss2 = b.add("smart_switch", "Lights Smart Switch")
    ss3 = b.add("smart_switch", "Furnace Smart Switch")
    l1, l2 = b.add("ceiling_light", "Ceiling Light 1"), b.add("ceiling_light", "Ceiling Light 2")
    fur = b.add("electric_furnace")
    b.chain(wind, bat, br1)
    b.wire(br1, "Branch Out", ss1); b.chain(ss1, tur)
    b.wire(br1, "Power Out", br2)
    b.wire(br2, "Branch Out", mon)
    b.wire(br2, "Power Out", sp)
    b.wire(sp, 0, ss2); b.chain(ss2, l1, l2)
    b.wire(sp, 1, ss3); b.chain(ss3, fur)
    b.checks = [("on", ["Auto Turret", "Ceiling Light 2", "Electric Furnace", "TC Storage Monitor"]),
                ("act", "Furnace Smart Switch"), ("off", ["Electric Furnace"]), ("on", ["Ceiling Light 1"])]
    out.append(_finish(b))

    return out


BUILDS: list[Build] = _builds()
BY_ID = {b.id: b for b in BUILDS}


def run_checks(build: Build) -> list[str]:
    """Run a build's check script. Returns a list of failures (empty when it works)."""
    from .sim import Simulator

    circuit = build.make()
    sim = Simulator(circuit, seed=1)
    for _ in range(3):
        sim.tick(0.5)
    failures = []
    for step in build.checks:
        kind, arg = step
        if kind == "act":
            if not sim.action(circuit.find(arg).id):
                failures.append(f"'{arg}' has no action")
            sim.tick(0.0)
        elif kind == "tick":
            sim.tick(float(arg))
        else:
            for title in arg:
                on = sim.is_on(circuit.find(title).id)
                if on != (kind == "on"):
                    st = sim.states[circuit.find(title).id]
                    failures.append(f"{title} should be {kind} but is {st.status} ({st.text})")
    return failures
