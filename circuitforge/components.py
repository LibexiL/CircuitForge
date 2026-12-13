"""Every Rust electrical part CircuitForge knows about.

Numbers follow the game as of late 2026:
- Power use, outputs and battery sizes from the official Rust Wiki (wiki.facepunch.com),
  wiki.rustclash.com and the Rustrician components wiki.
- Since the March 2024 update, logic parts (AND, OR, XOR, Memory Cell, Timer, Blocker, RAND,
  Counter, Switch, Smart Switch, Splitter, Root Combiner, Electrical Branch) use no power.

Power is in rW. Battery storage is in rWm: 1 rW for 1 minute.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CATEGORIES = [
    "Power",
    "Storage",
    "Routing",
    "Logic",
    "Inputs & sensors",
    "Wireless",
    "Defense",
    "Doors",
    "Lights",
    "Appliances",
]

CATEGORY_COLORS = {
    "Power": "#f2c14e",
    "Storage": "#3ecf8e",
    "Routing": "#4aa8ff",
    "Logic": "#a07bff",
    "Inputs & sensors": "#ff9f43",
    "Wireless": "#e57cd8",
    "Defense": "#ff6b6b",
    "Doors": "#c8a15a",
    "Lights": "#ffe28a",
    "Appliances": "#5fd3d3",
}


@dataclass(frozen=True)
class Param:
    key: str
    label: str
    kind: str  # "int", "bool", "choice", "text"
    default: object
    minimum: int = 0
    maximum: int = 999
    suffix: str = ""
    choices: tuple[str, ...] = ()
    help: str = ""


@dataclass(frozen=True)
class Part:
    id: str
    name: str
    category: str
    kind: str
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    consumption: int = 0
    makes: str = ""          # what it produces/stores, for the reference table
    max_output: int = 0      # generators and batteries
    capacity: int = 0        # batteries, rWm
    max_charge: int = 0      # batteries, rW accepted on Power In
    params: tuple[Param, ...] = ()
    action: str = ""         # what double-clicking it does
    description: str = ""
    tips: tuple[str, ...] = ()
    passthrough: bool = False  # last output passes leftover power on
    calc: bool = True        # list it in the power calculator

    @property
    def color(self) -> str:
        return CATEGORY_COLORS.get(self.category, "#8f96a3")


# Shared parameter definitions
_FREQ = Param("frequency", "Frequency", "int", 1, 1, 9999, help="Broadcasters and receivers on the same frequency are linked, map-wide.")


def _device(pid: str, name: str, use: int, category: str = "Appliances", passthrough: bool = False,
            description: str = "", tips: tuple[str, ...] = ()) -> Part:
    outs = ("Passthrough",) if passthrough else ()
    return Part(pid, name, category, "device", ("Power In",), outs, use, passthrough=passthrough,
                description=description, tips=tips)


PARTS: list[Part] = [
    # ---------------- Power ----------------
    Part("solar_panel", "Large Solar Panel", "Power", "solar", (), ("Power Out",), max_output=20, makes="0-20 rW",
         params=(Param("sun", "Sunlight", "int", 100, 0, 100, "%", help="How much direct sun the panel gets. 0 at night or in shade."),),
         description="Makes up to 20 rW in direct sunlight and nothing at night. Output drops when the panel is damaged or shaded.",
         tips=("Aim it at the sun's path and keep it clear of walls and roofs.",
               "Combine several with Root Combiners to charge a battery faster.")),
    Part("wind_turbine", "Wind Turbine", "Power", "wind", (), ("Power Out",), max_output=150, makes="0-150 rW",
         params=(Param("wind", "Wind strength", "int", 60, 0, 100, "%", help="Wind varies over time. Higher placement means stronger wind."),),
         description="Makes 0-150 rW depending on the wind. Works day and night, and gets more wind the higher it sits.",
         tips=("Place it 3-4 floors above the ground for steady output.",
               "It's exposed and easy to shoot down, so feed a battery instead of devices directly.")),
    Part("small_generator", "Small Generator", "Power", "generator", (), ("Power Out",), max_output=40, makes="40 rW",
         params=(Param("running", "Running", "bool", True, help="Needs Low Grade Fuel and must be switched on."),),
         action="Turn on/off",
         description="Burns Low Grade Fuel for a steady 40 rW, day or night.",
         tips=("A good backup for nights or bad weather. Wire it to a battery so the fuel isn't wasted.",)),
    Part("water_wheel", "Water Wheel", "Power", "waterwheel", (), ("Power Out",), max_output=60, makes="0-60 rW",
         params=(Param("flow", "Water flow", "int", 100, 0, 100, "%", help="Must sit in flowing water such as a river."),),
         description="Makes up to 60 rW when placed in flowing water.",
         tips=("Only works in rivers and streams.",)),
    Part("test_generator", "Test Generator", "Power", "testgen", (), ("Power Out",), max_output=100, makes="100 rW",
         params=(Param("output", "Output", "int", 100, 0, 1000, " rW", help="Admin-only. Set any output to test a circuit."),),
         description="Admin/creative-only generator with adjustable output. Handy for testing circuits.",
         tips=("Not available in normal gameplay.",), calc=False),

    # ---------------- Storage ----------------
    Part("battery_small", "Small Rechargeable Battery", "Storage", "battery", ("Power In",), ("Power Out",),
         max_output=15, capacity=400, max_charge=60, makes="15 rW out, 400 rWm",
         params=(Param("charge", "Starting charge", "int", 100, 0, 100, "%"),),
         description="Stores 400 rWm and gives out up to 15 rW. Needs at least 5 seconds of charge before it will discharge. Charges at up to 80% efficiency.",
         tips=("Fine for a few lights or a heater, too weak for turrets.",)),
    Part("battery_medium", "Medium Rechargeable Battery", "Storage", "battery", ("Power In",), ("Power Out",),
         max_output=50, capacity=9000, max_charge=200, makes="50 rW out, 9,000 rWm",
         params=(Param("charge", "Starting charge", "int", 100, 0, 100, "%"),),
         description="Stores 9,000 rWm and gives out up to 50 rW. Charges at up to 80% efficiency.",
         tips=("Runs one or two turrets plus doors and lights for a small base.",)),
    Part("battery_large", "Large Rechargeable Battery", "Storage", "battery", ("Power In",), ("Power Out",),
         max_output=100, capacity=24000, max_charge=400, makes="100 rW out, 24,000 rWm",
         params=(Param("charge", "Starting charge", "int", 100, 0, 100, "%"),),
         description="Stores 24,000 rWm and gives out up to 100 rW. Charges at up to 80% efficiency.",
         tips=("Two Large Batteries into a Root Combiner give 200 rW out.",)),

    # ---------------- Routing ----------------
    Part("root_combiner", "Root Combiner", "Routing", "combiner", ("Power In A", "Power In B"), ("Power Out",),
         description="Adds two root power sources together, such as two solar panels or two batteries.",
         tips=("Only root sources work: generators, batteries or other Root Combiners. Power that went through a Splitter, Branch or Switch first won't combine.",
               "Chain up to about 15 before hitting the depth limit.")),
    Part("splitter", "Splitter", "Routing", "splitter", ("Power In",), ("Power Out 1", "Power Out 2", "Power Out 3"),
         description="Splits power evenly between the outputs that have wires. Any leftover goes to the first outputs.",
         tips=("Leave unused outputs empty: power only divides between wired outputs.",
               "Use a Branch instead when one line needs an exact amount.")),
    Part("branch", "Electrical Branch", "Routing", "branch", ("Power In",), ("Power Out", "Branch Out"),
         params=(Param("amount", "Branch amount", "int", 10, 1, 10000, " rW", help="Exactly this much goes to Branch Out. The rest continues on Power Out."),),
         description="Sends a set amount of power out of Branch Out and passes the rest on through Power Out.",
         tips=("The classic way to feed turrets: Branch 10 for each Auto Turret, 25 for each SAM Site.",
               "Since 2024 branches don't waste any power.")),

    # ---------------- Logic ----------------
    Part("switch", "Switch", "Logic", "switch", ("Power In", "Switch On", "Switch Off"), ("Power Out",),
         params=(Param("on", "On", "bool", True),), action="Flip",
         description="A simple on/off switch. Power on Switch On or Switch Off flips it remotely.",
         tips=("Put one right after a battery to cut a whole circuit at once.",)),
    Part("smart_switch", "Smart Switch", "Logic", "switch", ("Power In", "Switch On", "Switch Off"), ("Power Out",),
         params=(Param("on", "On", "bool", True),), action="Flip",
         description="A switch you can pair with the Rust+ companion app and flip from your phone.",
         tips=("Pair it with a hammer to control lights, turrets or doors from the app.",)),
    Part("blocker", "Blocker", "Logic", "blocker", ("Power In", "Block Passthrough"), ("Power Out",),
         description="Passes power through unless Block Passthrough has power.",
         tips=("Blocking doesn't drain a battery, so it's a clean way to cut a circuit from a signal.",)),
    Part("and_switch", "AND Switch", "Logic", "and", ("Input A", "Input B"), ("Output",),
         description="Passes power only when both inputs have power. Output is the greater of the two.",
         tips=()),
    Part("or_switch", "OR Switch", "Logic", "or", ("Input A", "Input B"), ("Output",),
         description="Passes power when either input has power. Output is the greater of the two.",
         tips=("Combine two triggers, such as a button inside and an RF receiver outside.",)),
    Part("xor_switch", "XOR Switch", "Logic", "xor", ("Input A", "Input B"), ("Output",),
         description="Passes power when exactly one input has power. Outputs nothing when both do.",
         tips=()),
    Part("timer", "Timer", "Logic", "timer", ("Power In", "Toggle On"), ("Power Out",),
         params=(Param("duration", "Duration", "int", 30, 1, 3600, " s", help="The game allows down to 0.25 s; CircuitForge works in whole seconds."),),
         action="Start",
         description="When Toggle On gets a signal, passes power for the set time, then stops. Defaults to 30 seconds.",
         tips=("A short pulse from a button, HBHF sensor or clock is enough to start it.",)),
    Part("memory_cell", "Memory Cell", "Logic", "memory", ("Power In", "Set", "Reset", "Toggle"), ("Output", "Inverted Output"),
         params=(Param("stored", "Stored bit", "bool", False),), action="Toggle",
         description="Remembers on/off. Set turns it on, Reset turns it off, Toggle flips it. Output has power while on, Inverted Output while off.",
         tips=("Latches a short pulse into a steady signal, such as a clock alarm turning lights on until morning.",)),
    Part("rand_switch", "RAND Switch", "Logic", "rand", ("Power In", "Roll", "Reset"), ("Power Out",),
         params=(Param("on", "Passing", "bool", False),), action="Roll",
         description="Each time Roll gets a signal it has a 50% chance to start passing power. Reset turns it off.",
         tips=()),
    Part("counter", "Counter", "Logic", "counter", ("Power In", "Increment", "Decrement", "Reset"), ("Passthrough",),
         params=(Param("target", "Target", "int", 1, 0, 999),
                 Param("mode", "Mode", "choice", "Count to target", choices=("Count to target", "Show power")),
                 Param("count", "Count", "int", 0, 0, 999)),
         action="Increment",
         description="Counts signals from 0 to 999. In count mode it passes power once the count reaches the target. In display mode it shows the power it gets and always passes it.",
         tips=()),

    # ---------------- Inputs & sensors ----------------
    Part("button", "Button", "Inputs & sensors", "button", ("Power In",), ("Power Out",),
         params=(Param("press_time", "Press time", "int", 1, 1, 60, " s"),), action="Press",
         description="Passes power for a moment when pressed (1 second by default).",
         tips=("Feed a Timer's Toggle On to keep a door open longer than the press.",)),
    Part("pressure_pad", "Pressure Pad", "Inputs & sensors", "pad", ("Power In",), ("Power Out",),
         params=(Param("pressed", "Stepped on", "bool", False),), action="Step on/off",
         description="Passes power while someone stands on it.",
         tips=("Hide it under a floor tile in front of a door for a hands-free entrance.",)),
    Part("hbhf_sensor", "HBHF Sensor", "Inputs & sensors", "hbhf", ("Power In",), ("Power Out",), 1,
         params=(Param("people", "People detected", "int", 0, 0, 20),), action="Detect someone",
         description="Detects heartbeats, breath and footsteps within about 3.6 squares in line of sight. Uses 1 rW. Output equals the number of people it sees, up to what it has left after its own use.",
         tips=("Give it at least 2 rW so it can put out 1.",
               "Its small output is a trigger: feed a Timer or Memory Cell, not a turret directly.")),
    Part("laser_detector", "Laser Detector", "Inputs & sensors", "sensor", ("Power In",), ("Passthrough",), 1,
         params=(Param("tripped", "Beam broken", "bool", False),), action="Break beam",
         description="Shoots a laser beam and passes power on while something breaks it. Uses 1 rW.",
         tips=()),
    Part("seismic_sensor", "Seismic Sensor", "Inputs & sensors", "seismic", ("Power In",), ("Passthrough",), 1,
         params=(Param("level", "Explosion strength", "int", 0, 0, 3, help="Outputs 1-3 depending on the explosion."),),
         action="Explosion",
         description="Detects nearby explosions and outputs 1-3 rW depending on how strong they are. Uses 1 rW.",
         tips=("Latch it with a Memory Cell so a raid alarm keeps going after the blast.",)),
    Part("storage_monitor", "Storage Monitor", "Inputs & sensors", "sensor", ("Power In",), ("Passthrough",), 1,
         params=(Param("tripped", "Has items", "bool", True),), action="Toggle items",
         description="Attaches to a box or tool cupboard and reports its contents to the Rust+ app. Uses 1 rW and passes power on while the container holds items.",
         tips=("Put one on your tool cupboard to watch upkeep from your phone.",)),
    Part("digital_clock", "Digital Clock", "Inputs & sensors", "clock", ("Power In",), ("Power Out",), 1,
         params=(Param("alarm", "Alarm time", "text", "19:00", help="For your notes. In the simulation, use Ring to fire the alarm."),
                 Param("ring_time", "Ring length", "int", 5, 1, 60, " s", help="How long the simulated alarm passes power.")),
         action="Ring",
         description="Shows the in-game time and passes power on briefly when one of its alarms rings. Uses 1 rW.",
         tips=("Two clocks and a Memory Cell make lights that turn on at dusk and off at dawn.",)),

    # ---------------- Wireless ----------------
    Part("rf_broadcaster", "RF Broadcaster", "Wireless", "rf_broadcaster", ("Power In",), (), 1,
         params=(_FREQ,),
         description="Broadcasts a signal on its frequency, map-wide, while it has power. Uses 1 rW.",
         tips=("Pair with RF Receivers on the same frequency to link two bases or a remote trigger.",)),
    Part("rf_receiver", "RF Receiver", "Wireless", "rf_receiver", ("Power In",), ("Power Out",), 1,
         params=(_FREQ,),
         description="Passes power on while it hears a signal on its frequency. Uses 1 rW.",
         tips=("Pairs with a handheld RF Transmitter for garage doors.",)),
    Part("rf_transmitter", "RF Transmitter (handheld)", "Wireless", "rf_transmitter", (), (),
         params=(_FREQ, Param("sending", "Sending", "bool", False)), action="Press",
         description="Handheld remote. Sends a signal on its frequency while you hold the button. Needs no wires or power.",
         tips=("Not placed in the base. It's here so you can test RF Receivers.",), calc=False),

    # ---------------- Defense ----------------
    Part("auto_turret", "Auto Turret", "Defense", "turret", ("Power In",), ("Has Target", "Low Ammo", "No Ammo"), 10,
         params=(Param("has_target", "Has target", "bool", False), Param("low_ammo", "Low ammo", "bool", False),
                 Param("no_ammo", "No ammo", "bool", False)),
         action="Spot a target",
         description="Needs 10 rW to run. Its side outputs signal Has Target, Low Ammo and No Ammo, and need 11 rW in total to work.",
         tips=("Feed each turret with a Branch set to 10 (or 11 if you use its outputs).",
               "Turn it off before refilling ammo.")),
    Part("sam_site", "SAM Site", "Defense", "sam", ("Power In",), ("Has Target", "Low Ammo", "No Ammo", "Passthrough"), 25,
         params=(Param("has_target", "Has target", "bool", False), Param("low_ammo", "Low ammo", "bool", False),
                 Param("no_ammo", "No ammo", "bool", False)),
         action="Spot a target",
         description="Shoots down helicopters and other aircraft. Needs 25 rW. Its side outputs need 26 rW in total. Passthrough carries leftover power on.",
         tips=("The biggest single draw in most bases: plan a Large Battery around it.",)),
    _device("search_light", "Search Light", 10, "Defense",
            description="A bright, aimable light for spotting raiders at night. Uses 10 rW."),
    _device("tesla_coil", "Tesla Coil", 25, "Defense",
            description="Zaps anyone nearby. Uses up to 25 rW.", tips=("It damages itself while running, so put it on a switch or sensor.",)),
    _device("cctv_camera", "CCTV Camera", 3, "Defense", description="Watch your base from a computer station or the Rust+ app. Uses 3 rW."),
    _device("ptz_camera", "PTZ CCTV Camera", 3, "Defense", description="A CCTV camera you can pan and zoom. Uses 3 rW."),
    _device("smart_alarm", "Smart Alarm", 1, "Defense",
            description="Sends a notification to your phone through the Rust+ app when it gets power. Uses 1 rW."),
    _device("audio_alarm", "Audio Alarm", 1, "Defense", passthrough=True,
            description="Sounds a siren while powered. Uses 1 rW."),

    # ---------------- Doors ----------------
    Part("door_controller", "Door Controller", "Doors", "door", ("Power In", "Open", "Close"), ("Passthrough",), 1,
         params=(Param("open", "Door open", "bool", False, help="Only used when Open/Close inputs are wired."),),
         description="Opens the nearest door while it has power and closes it when power stops. With Open or Close wired, a signal on those sets the door instead. Uses 1 rW.",
         tips=("Place it close to the door it should control.",)),

    # ---------------- Lights ----------------
    _device("ceiling_light", "Ceiling Light", 2, "Lights", passthrough=True,
            description="A basic ceiling light. Uses 2 rW and passes the rest on.",
            tips=("Chain several through their Passthrough. Each one takes 2 rW off the line.",)),
    _device("simple_light", "Simple Light", 1, "Lights", passthrough=True, description="A small light. Uses 1 rW."),
    _device("siren_light", "Siren Light", 1, "Lights", passthrough=True, description="A spinning warning light. Uses 1 rW."),
    _device("flasher_light", "Flasher Light", 1, "Lights", passthrough=True, description="A flashing warning light. Uses 1 rW."),
    _device("fluorescent_light", "Fluorescent Light", 1, "Lights", description="A long tube light. Uses 1 rW."),
    _device("industrial_wall_light", "Industrial Wall Light", 1, "Lights", description="A caged wall light. Uses 1 rW."),
    _device("table_lamp", "Electric Table Lamp", 1, "Lights", description="Uses 1 rW."),
    _device("spot_light", "Spot Light", 5, "Lights", description="Uses 5 rW."),
    _device("string_lights", "Bulb String Lights", 5, "Lights", description="Uses 5 rW."),
    _device("chandelier", "Chandelier", 4, "Lights", description="Uses 4 rW."),

    # ---------------- Appliances ----------------
    _device("electric_heater", "Electric Heater", 3, passthrough=True,
            description="Keeps a room warm, handy for winter farms. Uses 3 rW."),
    _device("electric_furnace", "Electric Furnace", 3, description="Smelts ore with power instead of wood. Uses 3 rW."),
    _device("igniter", "Igniter", 2, description="Lights nearby campfires, furnaces and fireplaces. Uses 2 rW."),
    _device("water_pump", "Water Pump", 5, description="Pumps water from below the ground. Uses 5 rW."),
    _device("water_purifier", "Powered Water Purifier", 5, description="Turns salt water into fresh water. Uses 5 rW."),
    _device("fridge", "Fridge", 5, description="Keeps food from spoiling. Uses 5 rW."),
    _device("mini_fridge", "Mini Fridge", 2, description="Uses 2 rW."),
    _device("hopper", "Hopper", 8, description="Collects items that drop on it. Uses 8 rW."),
    _device("elevator", "Elevator", 5, description="Uses 5 rW."),
    _device("car_lift", "Modular Car Lift", 5, description="Lifts modular cars for repairs. Uses 5 rW."),
    _device("vending_machine", "Vending Machine", 5, description="Uses 5 rW."),
    _device("computer_station", "Computer Station", 5, description="View CCTV cameras. Uses 5 rW."),
    _device("boom_box", "Boom Box", 10, description="Uses 10 rW."),
    _device("industrial_conveyor", "Industrial Conveyor", 1, description="Moves items between containers. Uses 1 rW."),
    _device("industrial_crafter", "Industrial Crafter", 1, description="Crafts automatically. Uses 1 rW."),
    _device("telephone", "Telephone", 1, description="Uses 1 rW."),
]

BY_ID: dict[str, Part] = {p.id: p for p in PARTS}

GENERATOR_KINDS = {"solar", "wind", "generator", "waterwheel", "testgen"}
ROOT_KINDS = GENERATOR_KINDS | {"battery", "combiner"}


def get(part_id: str) -> Part:
    try:
        return BY_ID[part_id]
    except KeyError as exc:
        raise KeyError(f"Unknown part '{part_id}'") from exc


def by_category() -> dict[str, list[Part]]:
    out: dict[str, list[Part]] = {c: [] for c in CATEGORIES}
    for p in PARTS:
        out[p.category].append(p)
    return out


def default_params(part: Part) -> dict:
    return {p.key: p.default for p in part.params}


BASICS = [
    ("Units", "Power flows in rW. Batteries store rWm: 1 rW for one minute. A Large Battery holding 24,000 rWm runs a 10 rW turret for 2,400 minutes (40 hours)."),
    ("Power flows one way", "From a source (generator or battery), through routing and logic, to the devices at the end. There's no voltage or current, just a number of rW on each wire."),
    ("One wire per slot", "Every input and every output takes exactly one wire. To feed several things from one line, use a Splitter or Electrical Branch."),
    ("Devices use power", "A device needs at least its power use to turn on. Devices with a Passthrough output pass on what's left: 10 rW into a Ceiling Light (2) leaves 8 rW."),
    ("Logic is free", "Since the March 2024 update, Switches, Smart Switches, Splitters, Branches, Root Combiners, Blockers, Timers, Memory Cells, Counters, RAND and AND/OR/XOR use no power."),
    ("Batteries", "A battery outputs up to its maximum (15, 50 or 100 rW) and drains by what is actually used downstream. Charging is at most 80% efficient, and a battery needs 5 seconds of charge before it discharges."),
    ("Root Combiner", "Adds two root sources together. Only generators, batteries and other Root Combiners count as roots: anything that went through a Splitter, Branch or Switch first won't combine."),
    ("Splitter vs. Branch", "A Splitter shares power evenly between its wired outputs. A Branch sends an exact amount out of Branch Out and passes the rest on. Use Branches for turrets."),
    ("Sensors trigger", "Sensors like the HBHF only put out a small signal. Use it to start a Timer or set a Memory Cell, which then switches the real power line."),
]
