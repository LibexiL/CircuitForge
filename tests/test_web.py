"""The Android app's JavaScript simulator matches the Python one on every build."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from circuitforge.builds import BUILDS
from circuitforge.sim import Simulator

ROOT = Path(__file__).resolve().parents[1]
WWW = ROOT / "android" / "app" / "assets" / "www"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js isn't installed")

SCRIPT = r"""
const fs = require("fs");
globalThis.window = globalThis;
eval(fs.readFileSync(process.argv[process.argv.length - 2], "utf8"));
eval(fs.readFileSync(process.argv[process.argv.length - 1], "utf8"));
const CF = globalThis.CF, out = {};
for (const b of CF.D.builds) {
  const c = CF.buildCircuit(b);
  const sim = new CF.Simulator(c, true, 1);
  for (let i = 0; i < 3; i++) sim.tick(0.5);
  sim.tick(600);
  const night = CF.buildCircuit(b);
  const ns = new CF.Simulator(night, false, 1);
  ns.tick(600);
  out[b.id] = {
    failures: CF.runChecks(b),
    wires: sim.wirePower, status: Object.fromEntries(Object.entries(sim.states).map(([k, v]) => [k, v.status])),
    totals: sim.totals, nightWires: ns.wirePower, nightTotals: ns.totals,
  };
}
const budget = CF.budget({devices: {auto_turret: 2, sam_site: 1}, generators: {solar_panel: [2, 60], wind_turbine: [1, 50]},
                          batteries: {battery_large: 1}, dayMin: 45, nightMin: 15});
out.__budget = budget;
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def js():
    import sys
    sys.path.insert(0, str(ROOT))
    from tools.export_web import main as export
    export()
    res = subprocess.run([NODE, "-e", SCRIPT, "--", str(WWW / "data.js"), str(WWW / "sim.js")],
                         capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


@pytest.mark.parametrize("build", BUILDS, ids=[b.id for b in BUILDS])
def test_js_sim_matches_python(js, build):
    r = js[build.id]
    assert r["failures"] == []
    c = build.make()
    sim = Simulator(c, seed=1)
    for _ in range(3):
        sim.tick(0.5)
    sim.tick(600)
    assert r["wires"] == sim.wire_power
    assert r["status"] == {k: v.status for k, v in sim.states.items()}
    t = sim.totals
    assert r["totals"]["load"] == t.load and r["totals"]["generation"] == t.generation
    assert r["totals"]["stored"] == pytest.approx(t.stored)
    night = Simulator(build.make(), daytime=False, seed=1)
    night.tick(600)
    assert r["nightWires"] == night.wire_power
    assert r["nightTotals"]["stored"] == pytest.approx(night.totals.stored)


def test_js_budget_matches_python(js):
    from circuitforge.budget import BudgetInput, compute
    b = compute(BudgetInput({"auto_turret": 2, "sam_site": 1}, {"solar_panel": (2, 60), "wind_turbine": (1, 50)},
                            {"battery_large": 1}))
    j = js["__budget"]
    assert j["verdict"] == b.verdict
    assert j["draw"] == b.draw and j["nightNeed"] == pytest.approx(b.night_need)
    assert j["notes"] == b.notes
