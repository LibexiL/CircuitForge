// CircuitForge simulator for the Android app: a line-by-line port of circuitforge/model.py,
// circuitforge/sim.py and circuitforge/budget.py. tests/test_web.py checks it against the Python
// version on every premade build.
(function (G) {
  "use strict";
  const D = G.CF_DATA;
  const PARTS = {};
  D.parts.forEach(p => { PARTS[p.id] = p; });
  const GEN = new Set(D.generatorKinds);
  const ROOT = new Set(D.rootKinds);
  const MAX_SETTLE = 64;
  const ON_STATES = ["on", "open", "charging"];

  function part(id) {
    const p = PARTS[id];
    if (!p) throw new Error("Unknown part '" + id + "'");
    return p;
  }
  function defaultParams(p) {
    const o = {};
    p.params.forEach(x => { o[x.key] = x.default; });
    return o;
  }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  // ------------------------------------------------------------------ circuit
  const NODE_WIDTH = 210, HEADER = 28, ROW = 22, FOOTER = 26, MODEL_W = 170, MODEL_H = 116;
  function rows(d) { return Math.max(d.inputs.length, d.outputs.length, 1); }
  function nodeHeight(d) { return HEADER + rows(d) * ROW + FOOTER; }
  function layoutHeight(d) { return Math.max(nodeHeight(d), MODEL_H); }

  class Circuit {
    constructor(name, description) {
      this.name = name || "Untitled build";
      this.description = description || "";
      this.nodes = new Map();
      this.wires = new Map();
      this.next = 1;
    }
    newId(prefix) {
      for (;;) {
        const id = prefix + (this.next++);
        if (!this.nodes.has(id) && !this.wires.has(id)) return id;
      }
    }
    add(partId, x, y, label, params, nodeId) {
      const d = part(partId);
      const merged = Object.assign(defaultParams(d), params || {});
      const node = { id: nodeId || this.newId("n"), part: partId, x: +x || 0, y: +y || 0, label: label || "", params: merged };
      if (this.nodes.has(node.id)) throw new Error("Duplicate node id " + node.id);
      this.nodes.set(node.id, node);
      return node;
    }
    remove(id) {
      this.nodes.delete(id);
      for (const [wid, w] of [...this.wires]) if (w.src === id || w.dst === id) this.wires.delete(wid);
    }
    defaultLabel(partId) {
      const name = part(partId).name;
      const taken = new Set([...this.nodes.values()].map(title));
      if (!taken.has(name)) return "";
      let i = 2;
      while (taken.has(name + " " + i)) i++;
      return name + " " + i;
    }
    wireInto(nid, port) { for (const w of this.wires.values()) if (w.dst === nid && w.dstPort === port) return w; return null; }
    wireFrom(nid, port) { for (const w of this.wires.values()) if (w.src === nid && w.srcPort === port) return w; return null; }
    canConnect(src, sp, dst, dp) {
      if (!this.nodes.has(src) || !this.nodes.has(dst)) return "That part no longer exists.";
      if (src === dst) return "A part can't be wired to itself.";
      const s = def(this.nodes.get(src)), d = def(this.nodes.get(dst));
      if (sp < 0 || sp >= s.outputs.length || dp < 0 || dp >= d.inputs.length) return "That slot doesn't exist.";
      if (this.wireFrom(src, sp)) return s.outputs[sp] + " already has a wire. Each slot takes one wire: use a Splitter or Branch.";
      if (this.wireInto(dst, dp)) return d.inputs[dp] + " already has a wire. Each slot takes one wire: use a Root Combiner or OR Switch.";
      return null;
    }
    connect(src, sp, dst, dp, wireId) {
      sp = this.portIndex(src, sp, true);
      dp = this.portIndex(dst, dp, false);
      const why = this.canConnect(src, sp, dst, dp);
      if (why) throw new Error(why);
      const w = { id: wireId || this.newId("w"), src, srcPort: sp, dst, dstPort: dp };
      this.wires.set(w.id, w);
      return w;
    }
    portIndex(nid, port, outputs) {
      if (typeof port === "number") return port;
      const n = this.nodes.get(nid);
      if (!n) throw new Error("No part " + nid);
      const names = outputs ? def(n).outputs : def(n).inputs;
      const i = names.indexOf(port);
      if (i < 0) throw new Error(def(n).name + " has no slot '" + port + "'");
      return i;
    }
    find(t) { for (const n of this.nodes.values()) if (title(n) === t) return n; throw new Error(t); }
    partCounts() {
      const c = {};
      for (const n of this.nodes.values()) c[n.part] = (c[n.part] || 0) + 1;
      return c;
    }
    autoLayout(colGap, rowGap, skip, wrap) {
      colGap = colGap || 250; rowGap = rowGap || 30; skip = skip || new Set();
      const ids = [...this.nodes.keys()];
      const outgoing = {}, incoming = {};
      ids.forEach(id => { outgoing[id] = []; incoming[id] = 0; });
      for (const w of this.wires.values()) {
        if (skip.has(w.id)) continue;
        if (w.src in outgoing && w.dst in incoming) { outgoing[w.src].push(w.dst); incoming[w.dst]++; }
      }
      const back = new Set(), state = {};
      const visit = start => {
        const stack = [[start, 0]];
        state[start] = 1;
        while (stack.length) {
          const top = stack[stack.length - 1];
          const nid = top[0];
          if (top[1] >= outgoing[nid].length) { state[nid] = 2; stack.pop(); continue; }
          const nxt = outgoing[nid][top[1]++];
          if (state[nxt] === 1) back.add(nid + ">" + nxt);
          else if (!(nxt in state)) { state[nxt] = 1; stack.push([nxt, 0]); }
        }
      };
      ids.filter(i => incoming[i] === 0).concat(ids).forEach(i => { if (!(i in state)) visit(i); });
      const depth = {};
      ids.forEach(id => { depth[id] = 0; });
      for (let k = 0; k <= ids.length; k++) {
        let changed = false;
        for (const w of this.wires.values()) {
          if (skip.has(w.id) || back.has(w.src + ">" + w.dst) || !(w.src in depth) || !(w.dst in depth)) continue;
          if (depth[w.dst] < depth[w.src] + 1) { depth[w.dst] = depth[w.src] + 1; changed = true; }
        }
        if (!changed) break;
      }
      const cols = {};
      ids.forEach(id => { (cols[depth[id]] = cols[depth[id]] || []).push(id); });
      // wrap: on a phone, fold the columns into bands `wrap` columns wide, one band under the other
      let bandTop = 0, bandBottom = 0;
      Object.keys(cols).map(Number).sort((a, b) => a - b).forEach(col => {
        const slot = wrap ? col % wrap : col;
        if (wrap && col > 0 && slot === 0) bandTop = bandBottom + rowGap * 3;
        const list = cols[col];
        if (col > 0) {
          const key = nid => {
            const ys = [...this.wires.values()].filter(w => w.dst === nid).map(w => this.nodes.get(w.src).y);
            return ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : 1e9;
          };
          list.sort((a, b) => key(a) - key(b));
        }
        let y = bandTop;
        list.forEach(nid => {
          const n = this.nodes.get(nid);
          n.x = slot * colGap; n.y = y;
          y += layoutHeight(def(n)) + rowGap;
        });
        bandBottom = Math.max(bandBottom, y - rowGap);
      });
    }
    toDict() {
      return {
        format: "circuitforge", version: 1, name: this.name, description: this.description,
        nodes: [...this.nodes.values()].map(n => ({ id: n.id, part: n.part, x: Math.round(n.x * 10) / 10, y: Math.round(n.y * 10) / 10, label: n.label, params: n.params })),
        wires: [...this.wires.values()].map(w => ({ id: w.id, from: [w.src, def(this.nodes.get(w.src)).outputs[w.srcPort]], to: [w.dst, def(this.nodes.get(w.dst)).inputs[w.dstPort]] })),
      };
    }
    static fromDict(data) {
      if (!data || data.format !== "circuitforge") throw new Error("This isn't a CircuitForge build file.");
      if ((data.version || 1) > 1) throw new Error("This build was saved by a newer CircuitForge. Update the app to open it.");
      const c = new Circuit(data.name || "Untitled build", data.description || "");
      (data.nodes || []).forEach(nd => {
        if (!PARTS[nd.part]) throw new Error("Unknown part '" + nd.part + "' in the file.");
        c.add(nd.part, nd.x || 0, nd.y || 0, nd.label || "", nd.params || {}, String(nd.id));
      });
      let maxN = 0;
      c.nodes.forEach((_, id) => { const m = /^n(\d+)$/.exec(id); if (m) maxN = Math.max(maxN, +m[1]); });
      const alias = (nid, port) => {
        const n = c.nodes.get(nid);
        if (typeof port !== "string" || !n) return port;
        const a = (D.portAliases || {})[n.part];
        return a && a[port] ? a[port] : port;
      };
      (data.wires || []).forEach(wd => {
        const src = String(wd.from[0]), dst = String(wd.to[0]);
        c.connect(src, alias(src, wd.from[1]), dst, alias(dst, wd.to[1]), wd.id ? String(wd.id) : null);
      });
      c.wires.forEach((_, id) => { const m = /^w(\d+)$/.exec(id); if (m) maxN = Math.max(maxN, +m[1]); });
      c.next = maxN + 1;
      return c;
    }
    copy() { const c = Circuit.fromDict(this.toDict()); c.next = Math.max(c.next, this.next); return c; }
  }

  function def(n) { return part(n.part); }
  function title(n) { return n.label || part(n.part).name; }
  function param(n, key) {
    if (key in n.params) return n.params[key];
    const p = part(n.part).params.find(x => x.key === key);
    if (!p) throw new Error(key);
    return p.default;
  }

  // ------------------------------------------------------------------ simulator
  function fresh(n) {
    const d = def(n);
    const st = { ins: d.inputs.map(() => 0), outs: d.outputs.map(() => 0), prev: d.inputs.map(() => 0), status: "off", text: "",
                 draw: 0, charge: 0, charging: 0, remaining: 0, load: 0, mix: {} };
    if (d.kind === "battery") st.charge = d.capacity * Math.max(0, Math.min(100, +param(n, "charge"))) / 100;
    return st;
  }

  class Simulator {
    constructor(circuit, daytime, seed) {
      this.circuit = circuit;
      this.daytime = daytime !== false;
      let s = (seed === undefined ? Date.now() : seed) >>> 0 || 1;
      this.random = () => { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
      this.reset();
    }
    reset() {
      this.states = {};
      this.wirePower = {};
      this.circuit.wires.forEach((_, id) => { this.wirePower[id] = 0; });
      this.rfActive = new Set();
      this.clock = 0;
      this.circuit.nodes.forEach(n => { this.states[n.id] = fresh(n); });
      this.tick(0);
    }
    sync() {
      for (const id of Object.keys(this.states)) if (!this.circuit.nodes.has(id)) delete this.states[id];
      this.circuit.nodes.forEach(n => {
        const st = this.states[n.id], d = def(n);
        if (!st || st.ins.length !== d.inputs.length || st.outs.length !== d.outputs.length) this.states[n.id] = fresh(n);
      });
      const wp = {};
      this.circuit.wires.forEach((_, id) => { wp[id] = this.wirePower[id] || 0; });
      this.wirePower = wp;
    }
    action(nid) {
      const n = this.circuit.nodes.get(nid);
      if (!n) return "";
      const st = this.states[nid], p = n.params, k = def(n).kind;
      let msg = "";
      if (k === "switch") { p.on = !param(n, "on"); msg = p.on ? "on" : "off"; }
      else if (k === "generator") { p.running = !param(n, "running"); msg = p.running ? "running" : "stopped"; }
      else if (k === "button") { st.remaining = +param(n, "press_time"); msg = "pressed"; }
      else if (k === "pad") { p.pressed = !param(n, "pressed"); msg = p.pressed ? "stepped on" : "released"; }
      else if (k === "hbhf") { p.people = +param(n, "people") ? 0 : 1; msg = p.people + " people"; }
      else if (k === "sensor") { p.tripped = !param(n, "tripped"); msg = p.tripped ? "triggered" : "clear"; }
      else if (k === "monitor") { st.remaining = +param(n, "pulse_time"); msg = "contents changed"; }
      else if (k === "target") { p.down = !param(n, "down"); msg = p.down ? "knocked down" : "standing"; }
      else if (k === "machine") { p.on = !param(n, "on"); msg = p.on ? "on" : "off"; }
      else if (k === "fluidswitch") { p.open = !param(n, "open"); msg = p.open ? "open" : "closed"; }
      else if (k === "seismic") { p.level = +param(n, "level") ? 0 : 2; msg = p.level ? "explosion" : "quiet"; }
      else if (k === "clock") { st.remaining = +param(n, "ring_time"); msg = "ringing"; }
      else if (k === "rf_transmitter") { p.sending = !param(n, "sending"); msg = p.sending ? "sending" : "released"; }
      else if (k === "turret" || k === "sam") { p.has_target = !param(n, "has_target"); msg = p.has_target ? "target spotted" : "no target"; }
      else if (k === "timer") { st.remaining = +param(n, "duration"); msg = "started"; }
      else if (k === "memory") { p.stored = !param(n, "stored"); msg = p.stored ? "set" : "reset"; }
      else if (k === "rand") { p.on = this.random() < 0.5; msg = p.on ? "passing" : "blocked"; }
      else if (k === "counter") { p.count = Math.min(999, +param(n, "count") + 1); msg = "count " + p.count; }
      else return "";
      this.tick(0);
      return msg;
    }
    tick(dt) {
      this.sync();
      this.clock += dt;
      if (dt > 0) this.circuit.nodes.forEach(n => { const st = this.states[n.id]; if (st.remaining > 0) st.remaining = Math.max(0, st.remaining - dt); });
      const nodes = [...this.circuit.nodes.values()];
      const into = {}, outWired = new Set();
      this.circuit.wires.forEach(w => { into[w.dst + "|" + w.dstPort] = w.id; outWired.add(w.src + "|" + w.srcPort); });
      for (let it = 0; it < MAX_SETTLE; it++) {
        nodes.forEach(n => {
          const st = this.states[n.id];
          st.ins = def(n).inputs.map((_, i) => this.wirePower[into[n.id + "|" + i]] || 0);
        });
        const rf = new Set();
        nodes.forEach(n => {
          const st = this.states[n.id], d = def(n);
          const cin = new Set();
          d.inputs.forEach((_, i) => { if ((n.id + "|" + i) in into) cin.add(i); });
          const cout = [];
          d.outputs.forEach((_, i) => { if (outWired.has(n.id + "|" + i)) cout.push(i); });
          st.outs = this.evaluate(n, st, cin, cout, rf);
          st.prev = st.ins.slice();
        });
        const next = {};
        let stable = true;
        this.circuit.wires.forEach(w => {
          const outs = this.states[w.src].outs;
          next[w.id] = w.srcPort < outs.length ? outs[w.srcPort] : 0;
          if (next[w.id] !== this.wirePower[w.id]) stable = false;
        });
        if (rf.size !== this.rfActive.size || [...rf].some(f => !this.rfActive.has(f))) stable = false;
        this.wirePower = next;
        this.rfActive = rf;
        if (stable) break;
      }
      this.account(dt, into);
    }
    evaluate(n, st, cin, cout, rf) {
      const d = def(n), k = d.kind, ins = st.ins;
      const i0 = ins.length ? ins[0] : 0;
      const outs = d.outputs.map(() => 0);
      const p = n.params;
      st.draw = 0;
      const rising = i => ins[i] > 0 && (i < st.prev.length ? st.prev[i] : 0) <= 0;
      const use = c => {
        if (i0 >= c && i0 > 0) { st.draw = c; return true; }
        st.status = i0 > 0 ? "under" : "off";
        return false;
      };
      st.text = "";
      st.status = "idle";

      if (GEN.has(k)) {
        let v;
        if (k === "solar") v = this.daytime ? Math.floor(d.max_output * +param(n, "sun") / 100) : 0;
        else if (k === "wind") v = Math.floor(d.max_output * +param(n, "wind") / 100);
        else if (k === "generator") {
          if (rising(0)) p.running = true;
          if (rising(1)) p.running = false;
          v = param(n, "running") ? d.max_output : 0;
        }
        else if (k === "waterwheel") v = Math.floor(d.max_output * +param(n, "flow") / 100);
        else v = d.max_output;
        for (let j = 0; j < outs.length; j++) outs[j] = Math.max(0, v);  // Test Generator: full power on each output
        st.status = v > 0 ? "on" : "off";
        st.text = v > 0 ? "Makes " + v + " rW" : (k === "solar" && !this.daytime ? "Night: no sun" : "Making nothing");
      } else if (k === "battery") {
        st.charging = Math.min(i0, d.max_charge);
        if (st.charge >= d.capacity - 0.01) st.charging = Math.min(st.charging, Math.ceil(st.load / 0.8));
        const usable = st.charge >= 0.5;
        outs[0] = usable ? d.max_output : 0;
        if (outs.length > 1) outs[1] = st.charge >= d.capacity - 0.5 ? 1 : 0;  // Fully Charged signal
        const pct = d.capacity ? 100 * st.charge / d.capacity : 0;
        st.status = st.charging > 0 ? "charging" : (usable ? "on" : "off");
        st.text = usable ? pct.toFixed(0) + "% · " + Math.round(st.charge).toLocaleString("en-US") + " rWm" : "Empty";
      } else if (k === "combiner") {
        outs[0] = ins[0] + ins[1];
        st.status = outs[0] ? "on" : "idle";
      } else if (k === "splitter") {
        if (cout.length) {
          const share = Math.floor(i0 / cout.length), extra = i0 % cout.length;
          cout.forEach((port, j) => { outs[port] = share + (j < extra ? 1 : 0); });
        }
        st.status = i0 ? "on" : "idle";
      } else if (k === "branch") {
        const amount = Math.max(1, +param(n, "amount"));
        const b = cout.includes(1) ? Math.min(amount, i0) : 0;
        outs[1] = b; outs[0] = i0 - b;
        st.status = i0 ? "on" : "idle";
        st.text = "Branch " + amount + " rW";
      } else if (k === "switch") {
        if (ins[1] > 0) p.on = true;
        if (ins[2] > 0) p.on = false;
        const on = !!param(n, "on");
        outs[0] = on ? i0 : 0;
        st.status = on && i0 ? "on" : (on ? "idle" : "off");
        st.text = on ? "Switched on" : "Switched off";
      } else if (k === "blocker") {
        const blocked = ins[1] > 0;
        outs[0] = blocked ? 0 : i0;
        st.status = blocked ? "off" : (i0 ? "on" : "idle");
        st.text = blocked ? "Blocking" : "Passing";
      } else if (k === "and" || k === "or" || k === "xor") {
        const a = ins[0], b = ins[1];
        if (k === "and") outs[0] = a > 0 && b > 0 ? Math.max(a, b) : 0;
        else if (k === "or") outs[0] = Math.max(a, b);
        else outs[0] = (a > 0) !== (b > 0) ? (a || b) : 0;
        st.status = outs[0] ? "on" : "idle";
      } else if (k === "timer") {
        if (rising(1)) st.remaining = +param(n, "duration");
        const running = st.remaining > 0;
        outs[0] = running ? i0 : 0;
        st.status = running && i0 ? "on" : "idle";
        st.text = running ? st.remaining.toFixed(0) + " s left" : "Stopped (" + param(n, "duration") + " s)";
      } else if (k === "memory") {
        if (ins[1] > 0) p.stored = true;
        if (ins[2] > 0) p.stored = false;
        if (rising(3)) p.stored = !param(n, "stored");
        const bit = !!param(n, "stored");
        outs[0] = bit ? i0 : 0;
        outs[1] = bit ? 0 : i0;
        st.status = bit ? "on" : "idle";
        st.text = bit ? "Stored: ON" : "Stored: OFF";
      } else if (k === "rand") {
        if (rising(1)) p.on = this.random() < 0.5;
        if (ins[2] > 0) p.on = false;
        const on = !!param(n, "on");
        outs[0] = on ? i0 : 0;
        st.status = on && i0 ? "on" : "idle";
        st.text = on ? "Passing" : "Blocked";
      } else if (k === "counter") {
        let count = +param(n, "count");
        if (rising(1)) count = Math.min(999, count + 1);
        if (rising(2)) count = Math.max(0, count - 1);
        if (ins[3] > 0) count = 0;
        p.count = count;
        const target = +param(n, "target");
        const show = param(n, "mode") === "Show power";
        const passing = show || count >= target;
        outs[0] = passing ? i0 : 0;
        st.status = passing && i0 ? "on" : "idle";
        st.text = show ? "Shows " + i0 : "Count " + count + " / " + target;
      } else if (k === "button") {
        const pressed = st.remaining > 0;
        outs[0] = pressed ? i0 : 0;
        st.status = pressed && i0 ? "on" : "idle";
        st.text = pressed ? "Pressed" : "Not pressed";
      } else if (k === "pad") {
        const pressed = !!param(n, "pressed");
        outs[0] = pressed ? i0 : 0;
        st.status = pressed && i0 ? "on" : "idle";
        st.text = pressed ? "Stepped on" : "Nobody on it";
      } else if (k === "hbhf") {
        const people = +param(n, "people");
        if (use(d.consumption)) {
          outs[0] = people > 0 ? Math.min(i0 - d.consumption, people) : 0;
          st.status = "on";
          st.text = people ? "Sees " + people : "Watching";
        }
      } else if (k === "sensor") {
        if (use(d.consumption)) {
          const hit = !!param(n, "tripped");
          outs[0] = hit ? i0 - d.consumption : 0;
          st.status = "on";
          const mon = d.id === "storage_monitor";
          st.text = hit ? (mon ? "Has items" : "Beam broken") : (mon ? "Empty" : "Beam clear");
        }
      } else if (k === "monitor") {
        if (use(d.consumption)) {
          outs[0] = i0 - d.consumption;
          const pulsing = st.remaining > 0;
          outs[1] = pulsing ? i0 - d.consumption : 0;
          st.status = "on";
          st.text = pulsing ? "Contents changed" : "Watching";
        }
      } else if (k === "target") {
        if (rising(2)) p.down = true;
        if (rising(1)) p.down = false;
        if (use(d.consumption)) {
          const down = !!param(n, "down");
          outs[0] = down ? i0 - d.consumption : 0;
          st.status = "on";
          st.text = down ? "Knocked down" : "Standing";
        }
      } else if (k === "machine") {
        const names = d.inputs;
        if (names.includes("Turn On") && rising(names.indexOf("Turn On"))) p.on = true;
        if (names.includes("Turn Off") && rising(names.indexOf("Turn Off"))) p.on = false;
        if (names.includes("Toggle") && rising(names.indexOf("Toggle"))) p.on = !param(n, "on");
        const running = !!param(n, "on");
        if (running && use(d.consumption)) {
          st.status = "on";
          st.text = "Running";
          if (d.pass_out >= 0) outs[d.pass_out] = i0 - d.consumption;
          const flt = "filter" in p ? p.filter : "None";
          if (d.outputs.includes("Filter Pass") && flt === "Matches filter") outs[d.outputs.indexOf("Filter Pass")] = 1;
          if (d.outputs.includes("Filter Fail") && flt === "Doesn't match") outs[d.outputs.indexOf("Filter Fail")] = 1;
        } else if (!running) {
          st.status = "idle";
          st.text = "Turned off";
          if (d.pass_out >= 0) outs[d.pass_out] = i0;
        }
      } else if (k === "fluidswitch") {
        if (rising(1)) p.open = !param(n, "open");
        const open = !!param(n, "open");
        st.status = open ? "on" : "idle";
        st.text = (open ? "Open" : "Closed") + (i0 > 0 ? " · pumping" : "");
      } else if (k === "seismic") {
        if (use(d.consumption)) {
          const level = +param(n, "level");
          outs[0] = level > 0 ? Math.min(i0 - d.consumption, level) : 0;
          st.status = "on";
          st.text = level ? "Explosion!" : "Listening";
        }
      } else if (k === "clock") {
        if (use(d.consumption)) {
          const ringing = st.remaining > 0;
          outs[0] = ringing ? i0 - d.consumption : 0;
          st.status = "on";
          st.text = ringing ? "Ringing" : "Alarm " + param(n, "alarm");
        }
      } else if (k === "rf_broadcaster") {
        if (use(d.consumption)) {
          rf.add(+param(n, "frequency"));
          st.status = "on";
          st.text = "Broadcasting " + param(n, "frequency");
        }
      } else if (k === "rf_transmitter") {
        const sending = !!param(n, "sending");
        if (sending) rf.add(+param(n, "frequency"));
        st.status = sending ? "on" : "idle";
        st.text = sending ? "Sending " + param(n, "frequency") : "Freq " + param(n, "frequency");
      } else if (k === "rf_receiver") {
        if (use(d.consumption)) {
          const hearing = this.rfActive.has(+param(n, "frequency"));
          outs[0] = hearing ? i0 - d.consumption : 0;
          st.status = "on";
          st.text = (hearing ? "Hearing " : "Listening ") + param(n, "frequency");
        }
      } else if (k === "turret" || k === "sam") {
        if (use(d.consumption)) {
          let spare = i0 - d.consumption;
          const flags = [!!param(n, "has_target"), !!param(n, "low_ammo"), !!param(n, "no_ammo")];
          flags.forEach((f, j) => { if (f && spare >= 1) { outs[j] = 1; spare -= 1; } });  // each signal sends 1 rW
          if (k === "sam") outs[3] = spare;
          st.status = "on";
          st.text = flags[0] ? "Target!" : "Armed";
          if (k === "sam" && ins[1] > 0) st.text += " · inverted";
        }
      } else if (k === "door") {
        if (use(d.consumption)) {
          outs[0] = i0 - d.consumption;
          let open;
          if (cin.has(1) || cin.has(2)) {
            if (rising(1)) p.open = true;
            if (rising(2)) p.open = false;
            open = !!param(n, "open");
          } else open = true;
          st.status = open ? "open" : "closed";
          st.text = open ? "Door open" : "Door closed";
        } else st.text = "Door closed";
      } else if (k === "device") {
        if (use(d.consumption)) {
          st.status = "on";
          if (d.pass_out >= 0) outs[d.pass_out] = i0 - d.consumption;
        }
      }
      if (st.status === "under") st.text = "Needs " + d.consumption + ", gets " + i0;
      else if (st.status === "off" && !st.text) st.text = "No power";
      else if (st.status === "on" && !st.text && st.draw) st.text = "Uses " + st.draw + " rW";
      return outs;
    }
    account(dt, into) {
      const nodes = this.circuit.nodes, wires = this.circuit.wires;
      const inMix = (n, i) => { const wid = into[n.id + "|" + i]; return wid ? this.states[wires.get(wid).src].mix : {}; };
      nodes.forEach(n => { this.states[n.id].mix = {}; });
      for (let it = 0; it < MAX_SETTLE; it++) {
        let changed = false;
        nodes.forEach(n => {
          const st = this.states[n.id], k = def(n).kind;
          let mix;
          if (GEN.has(k) || k === "battery") { mix = {}; mix[n.id] = 1; }
          else if (k === "combiner") mix = blend([[inMix(n, 0), st.ins[0]], [inMix(n, 1), st.ins[1]]]);
          else if (k === "and" || k === "or" || k === "xor") { const a = st.ins[0], b = st.ins[1]; mix = a >= b && a > 0 ? inMix(n, 0) : inMix(n, 1); }
          else if (def(n).inputs.length) mix = inMix(n, 0);
          else mix = {};
          if (!sameMix(mix, st.mix)) { st.mix = mix; changed = true; }
        });
        if (!changed) break;
      }
      const load = {};
      const chargeTo = (nid, amount) => {
        const wid = into[nid + "|0"];
        if (!wid || amount <= 0) return;
        const mix = this.states[wires.get(wid).src].mix;
        for (const src in mix) load[src] = (load[src] || 0) + amount * mix[src];
      };
      const t = { generation: 0, generationMax: 0, load: 0, charging: 0, stored: 0, capacity: 0, batteryOut: 0, batteryMaxOut: 0,
                  runtimeMin: null, devicesOn: 0, devices: 0 };
      nodes.forEach(n => {
        const st = this.states[n.id], d = def(n);
        if (st.draw) { chargeTo(n.id, st.draw); t.load += st.draw; }
        if (d.kind === "battery" && st.charging) chargeTo(n.id, st.charging);
        if (d.consumption > 0) { t.devices++; if (st.draw) t.devicesOn++; }
      });
      const minutes = dt / 60;
      let chargeIn = 0;
      nodes.forEach(n => {
        const st = this.states[n.id], d = def(n);
        st.load = load[n.id] || 0;
        if (GEN.has(d.kind)) {
          const mult = d.kind === "testgen" ? d.outputs.length : 1;
          t.generation += st.outs.length ? st.outs[0] * mult : 0;
          t.generationMax += d.max_output * mult;
          const made = (st.outs[0] || 0) * mult;
          if (st.status === "on") st.text = "Makes " + made + " rW · " + Math.min(st.load, made).toFixed(0) + " used";
        } else if (d.kind === "battery") {
          t.charging += st.charging;
          t.batteryOut += st.load;
          t.batteryMaxOut += d.max_output;
          chargeIn += st.charging * 0.8;
          if (minutes > 0) {
            st.charge += (st.charging * 0.8 - st.load) * minutes;
            st.charge = Math.max(0, Math.min(d.capacity, st.charge));
          }
          t.stored += st.charge;
          t.capacity += d.capacity;
          if (st.charge >= 0.5) {
            const parts = [(100 * st.charge / d.capacity).toFixed(0) + "%"];
            if (st.load) parts.push("out " + st.load.toFixed(0));
            if (st.charging) parts.push("in " + st.charging);
            st.text = parts.join(" · ");
          }
        }
      });
      const drain = t.batteryOut - chargeIn;
      t.runtimeMin = drain > 0.01 ? t.stored / drain : null;
      this.totals = t;
      this.warn(into);
    }
    warn(into) {
      const out = [], nodes = this.circuit.nodes, wires = this.circuit.wires;
      nodes.forEach(n => {
        const st = this.states[n.id], d = def(n);
        if (st.status === "under") out.push([n.id, title(n) + " gets " + st.ins[0] + " rW but needs " + d.consumption + " rW."]);
        if (d.kind === "combiner") {
          [0, 1].forEach(i => {
            const wid = into[n.id + "|" + i];
            if (wid) {
              const src = nodes.get(wires.get(wid).src);
              if (!ROOT.has(def(src).kind))
                out.push([n.id, title(n) + ": " + title(src) + " isn't a root source, so it won't combine in game. Wire generators, batteries or other Root Combiners straight in."]);
            }
          });
        }
        if ((d.kind === "turret" || d.kind === "sam") && st.draw) {
          const auxWired = [...wires.values()].some(w => w.src === n.id && w.srcPort < 3);
          if (auxWired && st.ins[0] <= d.consumption)
            out.push([n.id, title(n) + "'s signal outputs need " + (d.consumption + 1) + " rW; it only gets " + st.ins[0] + "."]);
        }
        if (d.kind === "battery" && st.charge < 0.5) out.push([n.id, title(n) + " is empty."]);
        if (d.kind === "branch" && st.ins.length && st.ins[0] && [...wires.values()].some(w => w.src === n.id && w.srcPort === 1)) {
          const amount = +param(n, "amount");
          if (st.ins[0] < amount) out.push([n.id, title(n) + " is set to " + amount + " rW but only gets " + st.ins[0] + "."]);
        }
        if (d.kind === "rf_receiver" && st.draw) {
          const f = +param(n, "frequency");
          const senders = [...nodes.values()].filter(m => (def(m).kind === "rf_broadcaster" || def(m).kind === "rf_transmitter") && +param(m, "frequency") === f);
          if (!senders.length) out.push([n.id, title(n) + ": nothing broadcasts on frequency " + f + "."]);
        }
      });
      this.warnings = out;
    }
    isOn(nid) { return ON_STATES.includes(this.states[nid].status); }
  }

  function blend(parts) {
    const total = parts.reduce((a, [, w]) => a + (w > 0 ? w : 0), 0);
    if (total <= 0) return {};
    const out = {};
    parts.forEach(([mix, w]) => { if (w <= 0) return; for (const k in mix) out[k] = (out[k] || 0) + mix[k] * w / total; });
    return out;
  }
  function sameMix(a, b) {
    const ka = Object.keys(a), kb = Object.keys(b);
    if (ka.length !== kb.length) return false;
    return ka.every(k => b[k] === a[k]);
  }

  function formatMinutes(m) {
    if (m === null || m === undefined) return "Not draining";
    if (m >= 60 * 24 * 30) return "Over a month";
    const total = Math.round(m);
    const d = Math.floor(total / 1440), rem = total % 1440, h = Math.floor(rem / 60), mm = rem % 60;
    if (d) return d + "d " + h + "h";
    if (h) return h + "h " + String(mm).padStart(2, "0") + "m";
    return mm + " min";
  }

  // ------------------------------------------------------------------ budget
  function budget(b) {
    let draw = 0, genDay = 0, genNight = 0, storage = 0, batteryOut = 0, chargeLimit = 0;
    for (const id in b.devices) if (b.devices[id] > 0) draw += part(id).consumption * b.devices[id];
    for (const id in b.generators) {
      const [q, pct] = b.generators[id];
      if (q <= 0) continue;
      const p = part(id);
      const out = p.max_output * q * Math.max(0, Math.min(100, pct)) / 100;
      genDay += out;
      if (p.kind !== "solar") genNight += out;
    }
    for (const id in b.batteries) {
      const q = b.batteries[id];
      if (q > 0) { const p = part(id); storage += p.capacity * q; batteryOut += p.max_output * q; chargeLimit += p.max_charge * q; }
    }
    const netDay = genDay - draw, netNight = genNight - draw;
    const nightNeed = Math.max(0, -netNight) * b.nightMin;
    const dayIn = storage ? Math.min(Math.max(0, netDay), chargeLimit) : 0;
    const dayStore = Math.min(storage, dayIn * 0.8 * b.dayMin);
    const runtime = draw && storage ? storage / draw : null;
    const full = dayIn > 0 && storage ? storage / (dayIn * 0.8) : null;
    const notes = [];
    let verdict;
    const fmt = x => Math.round(x).toLocaleString("en-US");
    if (draw === 0) verdict = "idle";
    else if (genDay === 0 && storage === 0) verdict = "no-power";
    else if (netDay < 0) { verdict = "short"; notes.push("Even in daytime your generators make " + genDay.toFixed(0) + " rW for " + draw + " rW of devices."); }
    else if (netNight >= 0) { verdict = "sustainable"; notes.push("Your generators cover everything day and night."); }
    else if (storage === 0) { verdict = "short"; notes.push("Nothing runs at night without a battery."); }
    else if (nightNeed > storage) { verdict = "short"; notes.push("A night needs " + fmt(nightNeed) + " rWm but the batteries hold " + fmt(storage) + " rWm."); }
    else if (dayStore >= nightNeed) { verdict = "sustainable"; notes.push("Daytime surplus refills what the batteries use overnight."); }
    else { verdict = "survives"; notes.push("The batteries get through a night, but a day only puts back " + fmt(dayStore) + " of the " + fmt(nightNeed) + " rWm used. They'll slowly run down."); }
    if (storage && draw > batteryOut && genNight < draw)
      notes.push("Your batteries can only put out " + batteryOut + " rW together, less than the " + draw + " rW of devices. Add batteries and combine them with a Root Combiner.");
    if (storage && netDay > chargeLimit)
      notes.push("The batteries can only take in " + chargeLimit + " rW together, so " + (netDay - chargeLimit).toFixed(0) + " rW of daytime power goes unused.");
    if (b.devices.sam_site && !b.batteries.battery_large) notes.push("A SAM Site needs 25 rW: plan at least one Large Battery for it.");
    return { draw, genDay, genNight, storage, batteryOut, chargeLimit, netDay, netNight, nightNeed, dayStore, runtimeMin: runtime,
             fullChargeMin: full, verdict, notes };
  }

  function budgetFromCircuit(c) {
    const devices = {}, generators = {}, batteries = {};
    c.nodes.forEach(n => {
      const d = def(n);
      if (GEN.has(d.kind) && d.kind !== "testgen") {
        const [q, pct] = generators[d.id] || [0, 0];
        const key = { solar: "sun", wind: "wind", waterwheel: "flow" }[d.kind];
        const v = key ? +param(n, key) : (param(n, "running") ? 100 : 0);
        generators[d.id] = [q + 1, Math.round((pct * q + v) / (q + 1))];
      } else if (d.kind === "battery") batteries[d.id] = (batteries[d.id] || 0) + 1;
      else if (d.consumption > 0 && d.calc) devices[d.id] = (devices[d.id] || 0) + 1;
    });
    return { devices, generators, batteries, dayMin: 45, nightMin: 15 };
  }

  // ------------------------------------------------------------------ builds
  function buildCircuit(b, wrap) {
    const c = Circuit.fromDict(b.circuit);
    c.name = b.name;
    if (wrap) c.autoLayout(250, 30, new Set(b.feedback || []), wrap);
    return c;
  }
  function runChecks(b) {
    const c = buildCircuit(b);
    const sim = new Simulator(c, true, 1);
    for (let i = 0; i < 3; i++) sim.tick(0.5);
    const failures = [];
    b.checks.forEach(([kind, arg]) => {
      if (kind === "act") { if (!sim.action(c.find(arg).id)) failures.push("'" + arg + "' has no action"); sim.tick(0); }
      else if (kind === "tick") sim.tick(+arg);
      else arg.forEach(t => {
        const on = sim.isOn(c.find(t).id);
        if (on !== (kind === "on")) { const st = sim.states[c.find(t).id]; failures.push(t + " should be " + kind + " but is " + st.status + " (" + st.text + ")"); }
      });
    });
    return failures;
  }

  // ------------------------------------------------------------------ model drawing helpers
  function check(cond, status, vals) {
    if (cond === null || cond === undefined) return true;
    if (Array.isArray(cond)) return cond.every(c => check(c, status, vals));
    if (cond === "on") return ON_STATES.includes(status);
    if (cond === "!on") return !ON_STATES.includes(status);
    if (cond === "off") return status === "off" || status === "under";
    if (["under", "charging", "open", "closed"].includes(cond)) return status === cond;
    if (cond.startsWith("!p:")) return !vals[cond.slice(3)];
    if (cond.startsWith("p:")) return !!vals[cond.slice(2)];
    if (cond.startsWith("has:")) return (+vals[cond.slice(4)] || 0) > 0;
    return true;
  }
  function liveValues(n, st) {
    const vals = Object.assign({}, n.params), d = def(n);
    if (st) {
      if (d.kind === "battery" && d.capacity) { vals.charge = Math.round(100 * st.charge / d.capacity); vals._level = st.charge / d.capacity; }
      if (d.kind === "timer") vals.remaining = st.remaining > 0 ? st.remaining.toFixed(0) : "--";
      if (d.kind === "clock") vals._ringing = st.remaining > 0 && st.status === "on";
      if (d.kind === "monitor") vals._pulse = st.remaining > 0 && st.status === "on";
    }
    if (d.kind === "memory") vals.stored = vals.stored ? "ON" : "OFF";
    return vals;
  }
  function fillText(text, vals) {
    return text.replace(/\{(\w+)\}/g, (m, k) => (k in vals ? String(vals[k]) : m));
  }

  G.CF = {
    D, PARTS, part, def, title, param, Circuit, Simulator, formatMinutes, budget, budgetFromCircuit, buildCircuit, runChecks,
    check, liveValues, fillText, ON_STATES, GEN, ROOT,
    metrics: { NODE_WIDTH, HEADER, ROW, FOOTER, MODEL_W, MODEL_H, ART_X: 40, ART_Y: 4, ART_SCALE: 0.9, PORT_GAP: 18, nodeHeight, layoutHeight },
  };
})(typeof window !== "undefined" ? window : globalThis);
