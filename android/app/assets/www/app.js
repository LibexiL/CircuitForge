// CircuitForge for Android: screens, editor state, sheets and the bridge to the Android app.
(function () {
  "use strict";
  const CF = window.CF, D = CF.D;
  const $ = id => document.getElementById(id);
  const store = {
    get(k, d) { try { const v = localStorage.getItem("cf." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("cf." + k, JSON.stringify(v)); } catch (e) { /* storage full or off */ } },
  };
  const Bridge = window.Android || null;
  const SPEEDS = [[1, "1×"], [10, "10×"], [60, "60×"], [600, "600×"], [0, "Paused"]];
  const CAT_COLORS = { "Base power": "#f2c14e", "Defense": "#ff6b6b", "Doors & access": "#c8a15a", "Lights & automation": "#ffe28a", "My builds": "#4aa8ff" };
  const fmt = n => Math.round(n).toLocaleString("en-US");

  // tiny DOM helper: h("div", {class: "x", onclick: fn}, "text", child...)
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      const v = attrs[k];
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "class") el.className = v;
      else if (k === "style") el.style.cssText = v;
      else el.setAttribute(k, v === true ? "" : v);
    }
    kids.flat().forEach(c => { if (c !== null && c !== undefined && c !== false) el.append(c.nodeType ? c : document.createTextNode(String(c))); });
    return el;
  }
  function tag(text, color) { return h("span", { class: "tag", style: `background:${color}28;color:${color};border:1px solid ${color}5a` }, text); }
  function section(text) { return h("div", { class: "section" }, text); }
  function kv(k, v, cls) { return h("div", { class: "kv" }, h("span", { class: "k" }, k), h("span", { class: "v " + (cls || "") }, v)); }

  // ================================================================ sheet / page / toast
  let sheetClose = null;
  function openSheet(content, opts) {
    opts = opts || {};
    const sheet = $("sheet"), body = $("sheetBody");
    if (sheetClose) { const f = sheetClose; sheetClose = null; f(true); }
    body.replaceChildren(content);
    body.scrollTop = 0;
    sheet.classList.toggle("peek", !!opts.peek);
    sheet.hidden = false;
    $("scrim").hidden = !opts.modal;
    $("addBtn").hidden = true;
    sheetClose = opts.onClose || null;
    sheet.dataset.kind = opts.kind || "";
  }
  function closeSheet() {
    const sheet = $("sheet");
    if (sheet.hidden) return false;
    sheet.hidden = true;
    $("scrim").hidden = true;
    $("addBtn").hidden = false;
    sheet.dataset.kind = "";
    if (sheetClose) { const f = sheetClose; sheetClose = null; f(false); }
    return true;
  }
  $("scrim").addEventListener("click", closeSheet);
  let sheetDrag = null;
  $("sheetHandle").addEventListener("pointerdown", e => { sheetDrag = e.clientY; });
  window.addEventListener("pointerup", e => { if (sheetDrag !== null && e.clientY - sheetDrag > 60) closeSheet(); sheetDrag = null; });

  let pageClose = null;
  function openPage(title, content, onClose) {
    if (pageClose) pageClose();
    $("pageTitle").textContent = title;
    $("pageBody").replaceChildren(content);
    $("pageBody").scrollTop = 0;
    $("page").hidden = false;
    pageClose = onClose || null;
  }
  function closePage() {
    if ($("page").hidden) return false;
    $("page").hidden = true;
    $("pageBody").replaceChildren();
    if (pageClose) { const f = pageClose; pageClose = null; f(); }
    return true;
  }
  $("pageBack").addEventListener("click", closePage);

  let toastTimer = null;
  function toast(text) {
    const t = $("toast");
    t.textContent = text;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 3200);
  }

  function confirmSheet(title, text, yes, onYes) {
    openSheet(h("div", null, h("h2", null, title), h("p", { class: "muted" }, text),
      h("div", { class: "row" }, h("button", { class: "secondary grow", onclick: closeSheet }, "Cancel"),
        h("button", { class: "primary grow", onclick: () => { closeSheet(); onYes(); } }, yes))), { modal: true });
  }

  // ================================================================ screens
  let screen = "editor";
  const SUBTITLES = { editor: "", builds: "Premade builds", parts: "Part reference", power: "Power calculator" };
  function show(name) {
    closeSheet();
    closePage();
    screen = name;
    document.querySelectorAll(".screen").forEach(s => s.classList.toggle("active", s.id === "screen-" + name));
    document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.screen === name));
    const actions = $("appbarActions");
    actions.replaceChildren();
    if (name === "editor") {
      actions.append(h("button", { class: "iconbtn", "aria-label": "Menu", onclick: editorMenu }, "⋯"));
      editor.cc.resize();
    }
    if (name === "builds") renderBuilds();
    if (name === "power") renderPower();
    updateSubtitle();
  }
  function updateSubtitle() {
    $("subtitle").textContent = screen === "editor" ? (editor.dirtyName()) : SUBTITLES[screen];
  }
  document.querySelectorAll("#tabs button").forEach(b => b.addEventListener("click", () => show(b.dataset.screen)));

  // ================================================================ editor
  const editor = {
    circuit: null, sim: null, cc: null, undo: [], undoIdx: -1, mode: store.get("viewMode", "panels"),
    daytime: true, speedIdx: 0, myKey: null, sel: null, live: {},

    init() {
      this.cc = new CircuitCanvas($("editorCanvas"));
      this.cc.on("edit", () => this.edited());
      this.cc.on("select", sel => this.selected(sel));
      this.cc.on("action", nid => this.act(nid));
      this.cc.on("message", toast);
      $("modeSeg").querySelectorAll("button").forEach(b => b.addEventListener("click", () => this.setMode(b.dataset.mode)));
      $("dayBtn").addEventListener("click", () => this.toggleDay());
      $("speedBtn").addEventListener("click", () => this.cycleSpeed());
      $("undoBtn").addEventListener("click", () => this.doUndo());
      $("redoBtn").addEventListener("click", () => this.doRedo());
      $("fitBtn").addEventListener("click", () => this.cc.fit());
      $("addBtn").addEventListener("click", () => this.partPicker());
      $("emptyBuilds").addEventListener("click", () => show("builds"));
      $("warnPill").addEventListener("click", () => this.showWarnings());
      const saved = store.get("current", null);
      let c = null;
      if (saved) { try { c = CF.Circuit.fromDict(saved.data); this.myKey = saved.myKey || null; } catch (e) { c = null; } }
      this.load(c || new CF.Circuit(), this.myKey, true);
      this.setMode(this.mode, true);
      setInterval(() => this.tick(), 100);
      setInterval(() => this.autosave(), 3000);
      document.addEventListener("visibilitychange", () => { if (document.hidden) this.autosave(); });
    },
    load(circuit, myKey, quiet) {
      this.circuit = circuit;
      this.myKey = myKey || null;
      this.sim = new CF.Simulator(circuit, this.daytime);
      this.cc.set(circuit, this.sim);
      this.undo = [circuit.toDict()];
      this.undoIdx = 0;
      this.closeInspector();
      this.updateButtons();
      this.updateStats();
      setTimeout(() => this.cc.fit(), 30);
      if (!quiet) this.autosave();
      updateSubtitle();
    },
    dirtyName() { return this.circuit ? this.circuit.name : ""; },
    autosave() { if (this.circuit) store.set("current", { data: this.circuit.toDict(), myKey: this.myKey }); },
    edited() {
      this.sim.tick(0);
      const snap = this.circuit.toDict();
      if (JSON.stringify(snap) !== JSON.stringify(this.undo[this.undoIdx])) {
        this.undo.splice(this.undoIdx + 1);
        this.undo.push(snap);
        if (this.undo.length > 150) this.undo.shift();
        this.undoIdx = this.undo.length - 1;
      }
      this.updateButtons();
      this.updateStats();
      this.cc.request();
      if (this.sel && this.sel.type === "wire" && !this.circuit.wires.has(this.sel.id)) this.closeInspector();
      if (this.sel && this.sel.type === "node" && !this.circuit.nodes.has(this.sel.id)) this.closeInspector();
    },
    restore(snap) {
      const c = CF.Circuit.fromDict(snap);
      c.next = Math.max(c.next, this.circuit.next);
      this.circuit = c;
      this.sim.circuit = c;
      this.sim.tick(0);
      this.cc.circuit = c;
      this.closeInspector();
      this.updateButtons();
      this.updateStats();
      this.cc.request();
    },
    doUndo() { if (this.undoIdx > 0) { this.undoIdx--; this.restore(this.undo[this.undoIdx]); } },
    doRedo() { if (this.undoIdx < this.undo.length - 1) { this.undoIdx++; this.restore(this.undo[this.undoIdx]); } },
    updateButtons() {
      $("undoBtn").disabled = this.undoIdx <= 0;
      $("redoBtn").disabled = this.undoIdx >= this.undo.length - 1;
      $("editorEmpty").hidden = this.circuit.nodes.size > 0;
    },
    setMode(mode, quiet) {
      this.mode = mode === "models" ? "models" : "panels";
      $("modeSeg").querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.mode === this.mode));
      this.cc.setMode(this.mode);
      store.set("viewMode", this.mode);
      if (!quiet) setTimeout(() => this.cc.fit(), 0);
    },
    toggleDay() {
      this.daytime = !this.daytime;
      $("dayBtn").textContent = this.daytime ? "☀ Day" : "☾ Night";
      $("dayBtn").classList.toggle("on", !this.daytime);
      this.sim.daytime = this.daytime;
      this.sim.tick(0);
      this.cc.request();
      this.updateStats();
    },
    cycleSpeed() {
      this.speedIdx = (this.speedIdx + 1) % SPEEDS.length;
      $("speedBtn").textContent = SPEEDS[this.speedIdx][1];
      $("speedBtn").classList.toggle("on", this.speedIdx !== 0);
      toast(SPEEDS[this.speedIdx][0] ? "Time runs at " + SPEEDS[this.speedIdx][1] + ": batteries drain and timers count that fast." : "Simulation paused.");
    },
    tick() {
      if (document.hidden || screen !== "editor" || !$("page").hidden) return;
      this.sim.tick(0.1 * SPEEDS[this.speedIdx][0]);
      this.cc.request();
      this.updateStats();
      this.updateLive();
    },
    act(nid) {
      const msg = this.sim.action(nid);
      if (msg) { this.cc.request(); this.updateStats(); this.updateLive(); if (this.sel && this.sel.id === nid) this.inspectNode(nid); }
      else if (this.sel && this.sel.id !== nid) this.cc.select({ type: "node", id: nid });
    },
    addPart(pid) {
      const [cx, cy] = this.cc.centerWorld();
      const n = this.circuit.add(pid, 0, 0, this.circuit.defaultLabel(pid));
      const [w, hh] = this.cc.size(n);
      const off = (this.circuit.nodes.size % 5) * 20;
      n.x = Math.round((cx - w / 2 + off) / 20) * 20;
      n.y = Math.round((cy - hh / 2 + off) / 20) * 20;
      this.edited();
      this.cc.select({ type: "node", id: n.id });
    },
    updateStats() {
      const t = this.sim.totals;
      const items = [
        ["Generating", t.generationMax ? t.generation + " / " + t.generationMax + " rW" : "–", t.generation ? "var(--accent)" : null],
        ["Devices use", t.load + " rW"],
        ["Charging", t.capacity ? t.charging + " rW" : "–", t.charging ? "var(--accent)" : null],
        ["Batteries", t.capacity ? (100 * t.stored / t.capacity).toFixed(0) + "% · " + fmt(t.stored) + " rWm" : "–",
         t.capacity && t.stored / t.capacity < 0.1 ? "var(--bad)" : null],
        ["Battery lasts", t.capacity ? CF.formatMinutes(t.runtimeMin) : "–", t.runtimeMin !== null && t.runtimeMin < 60 ? "var(--warn)" : null],
        ["Devices on", t.devices ? t.devicesOn + " / " + t.devices : "–"],
      ];
      const el = $("stats");
      if (el.children.length !== items.length) el.replaceChildren(...items.map(() => h("div", { class: "stat" }, h("div", { class: "k" }), h("div", { class: "v" }))));
      items.forEach(([k, v, color], i) => {
        const box = el.children[i];
        if (box.firstChild.textContent !== k) box.firstChild.textContent = k;
        if (box.lastChild.textContent !== v) box.lastChild.textContent = v;
        box.lastChild.style.color = color || "";
      });
      const n = this.sim.warnings.length;
      $("warnPill").hidden = n === 0;
      $("warnPill").textContent = "⚠ " + n + (n === 1 ? " warning" : " warnings");
    },
    showWarnings() {
      openSheet(h("div", null, h("h2", null, "Warnings"),
        ...this.sim.warnings.map(([nid, msg]) => h("div", { class: "card", onclick: () => { closeSheet(); if (nid) this.cc.select({ type: "node", id: nid }); } },
          h("span", { class: "warn" }, "⚠ "), msg))), { modal: true });
    },

    // ---------------- inspector
    selected(sel) {
      this.sel = sel;
      if (!sel) { if ($("sheet").dataset.kind === "inspector") closeSheet(); return; }
      if (sel.type === "node") this.inspectNode(sel.id);
      else this.inspectWire(sel.id);
    },
    closeInspector() {
      this.sel = null;
      this.cc.selection = null;
      if ($("sheet").dataset.kind === "inspector") closeSheet();
    },
    inspectNode(nid) {
      const n = this.circuit.nodes.get(nid);
      if (!n) return;
      const d = CF.def(n);
      this.live = {};
      const L = (key, el) => { this.live[key] = el; return el; };
      const body = h("div", null);
      body.append(h("div", { class: "row" }, h("div", { class: "grow" }, tag(d.category, d.color)),
        h("button", { class: "iconbtn", onclick: () => this.closeInspector(), "aria-label": "Close" }, "✕")));
      body.append(h("h2", null, d.name));
      const label = h("input", { class: "textin wide", value: n.label, placeholder: "Name on canvas (default: " + d.name + ")" });
      label.addEventListener("change", () => { n.label = label.value.trim() === d.name ? "" : label.value.trim(); this.edited(); });
      body.append(label);
      if (d.action) body.append(h("button", { class: "primary wide", style: "margin-top:10px", onclick: () => this.act(nid) }, d.action));
      body.append(section("Live"));
      body.append(kv("Status", L("status", h("span"))));
      d.inputs.forEach((name, i) => body.append(kv(name, L("in" + i, h("span")))));
      d.outputs.forEach((name, i) => body.append(kv(name, L("out" + i, h("span")))));
      if (d.consumption) body.append(kv("Power use", d.consumption + " rW"));
      if (d.kind === "battery") {
        body.append(kv("Stored", L("stored", h("span"))), kv("In / out", L("drain", h("span"))), kv("Lasts", L("lasts", h("span"))));
      }
      if (CF.GEN.has(d.kind)) body.append(kv("Being used", L("used", h("span"))));
      if (d.params.length) {
        body.append(section("Settings"));
        d.params.forEach(p => body.append(this.paramField(n, p)));
      }
      body.append(section("About"), h("p", { class: "muted", style: "margin:0" }, d.description));
      if (d.other_slots.length) body.append(h("p", { class: "muted", style: "margin:6px 0 0" }, "Also has: " + d.other_slots.join(", ") + ". These aren't power wires, so CircuitForge doesn't wire them."));
      d.tips.forEach(t => body.append(h("p", { class: "muted", style: "margin:6px 0 0" }, "Tip: " + t)));
      body.append(h("div", { class: "row", style: "margin-top:16px" },
        h("button", { class: "secondary grow", onclick: () => this.duplicate(nid) }, "Duplicate"),
        h("button", { class: "danger grow", onclick: () => this.deleteNode(nid) }, "Delete")));
      openSheet(body, { peek: true, kind: "inspector", onClose: replaced => { if (!replaced) { this.sel = null; this.cc.selection = null; this.cc.request(); } } });
      this.updateLive();
    },
    paramField(n, p) {
      const set = v => { n.params[p.key] = v; if (CF.def(n).kind === "battery" && p.key === "charge") this.sim.states[n.id].charge = CF.def(n).capacity * v / 100; this.edited(); this.updateLive(); };
      let ctrl;
      if (p.kind === "bool") {
        ctrl = h("button", { class: "toggle" + (CF.param(n, p.key) ? " on" : ""), "aria-label": p.label });
        ctrl.addEventListener("click", () => { const v = !CF.param(n, p.key); ctrl.classList.toggle("on", v); set(v); });
        this.live["param:" + p.key] = ctrl;
      } else if (p.kind === "choice") {
        ctrl = h("select", { class: "textin" }, ...p.choices.map(c => h("option", { value: c, selected: c === CF.param(n, p.key) }, c)));
        ctrl.addEventListener("change", () => set(ctrl.value));
      } else if (p.kind === "text") {
        ctrl = h("input", { class: "textin", value: CF.param(n, p.key), style: "width:110px" });
        ctrl.addEventListener("change", () => set(ctrl.value));
      } else {
        const input = h("input", { type: "number", inputmode: "numeric", value: CF.param(n, p.key), min: p.minimum, max: p.maximum });
        const clamp = v => Math.max(p.minimum, Math.min(p.maximum, Math.round(+v || 0)));
        const step = Math.max(1, Math.round((p.maximum - p.minimum) / 200)) > 10 && p.maximum > 1000 ? 10 : 1;
        input.addEventListener("change", () => { input.value = clamp(input.value); set(+input.value); });
        ctrl = h("div", { class: "stepper" },
          h("button", { onclick: () => { input.value = clamp(+input.value - step); set(+input.value); } }, "−"), input,
          h("button", { onclick: () => { input.value = clamp(+input.value + step); set(+input.value); } }, "+"));
        if (["count", "people", "level"].includes(p.key)) this.live["param:" + p.key] = input;
      }
      return h("div", { class: "field" }, h("label", null, p.label + (p.suffix ? " (" + p.suffix.trim() + ")" : "")), ctrl);
    },
    updateLive() {
      if (!this.sel || $("sheet").dataset.kind !== "inspector") return;
      const L = this.live, setT = (k, t) => { if (L[k] && L[k].textContent !== t) L[k].textContent = t; };
      if (this.sel.type === "wire") { setT("power", (this.sim.wirePower[this.sel.id] || 0) + " rW"); return; }
      const n = this.circuit.nodes.get(this.sel.id), st = this.sim.states[this.sel.id];
      if (!n || !st) return;
      const d = CF.def(n);
      const word = { on: "On", open: "Open", closed: "Closed", under: "Underpowered", charging: "Charging", off: "Off", idle: "Idle" }[st.status] || st.status;
      setT("status", word + (st.text ? " · " + st.text : ""));
      if (L.status) L.status.style.color = { on: "var(--good)", open: "var(--good)", under: "var(--warn)", charging: "var(--accent)" }[st.status] || "";
      st.ins.forEach((v, i) => setT("in" + i, v + " rW"));
      st.outs.forEach((v, i) => setT("out" + i, v + " rW"));
      if (d.kind === "battery") {
        setT("stored", fmt(st.charge) + " / " + fmt(d.capacity) + " rWm (" + (100 * st.charge / d.capacity).toFixed(0) + "%)");
        setT("drain", st.charging + " rW in · " + st.load.toFixed(0) + " rW out");
        const net = st.load - st.charging * 0.8;
        setT("lasts", net > 0.01 ? CF.formatMinutes(st.charge / net) : (st.charging ? "Charging" : "Not in use"));
      }
      if (CF.GEN.has(d.kind)) setT("used", Math.min(st.load, st.outs[0] || 0).toFixed(0) + " of " + (st.outs[0] || 0) + " rW");
      for (const k in L) {
        if (!k.startsWith("param:")) continue;
        const v = CF.param(n, k.slice(6)), el = L[k];
        if (el.classList.contains("toggle")) el.classList.toggle("on", !!v);
        else if (document.activeElement !== el && +el.value !== +v) el.value = v;
      }
    },
    inspectWire(wid) {
      const w = this.circuit.wires.get(wid);
      if (!w) return;
      const a = this.circuit.nodes.get(w.src), b = this.circuit.nodes.get(w.dst);
      this.live = {};
      const power = h("div", { class: "verdict", style: "margin:10px 0" });
      this.live.power = power;
      openSheet(h("div", null,
        h("div", { class: "row" }, h("h2", { class: "grow" }, "Wire"), h("button", { class: "iconbtn", onclick: () => this.closeInspector() }, "✕")),
        kv("From", CF.title(a) + " · " + CF.def(a).outputs[w.srcPort]), kv("To", CF.title(b) + " · " + CF.def(b).inputs[w.dstPort]),
        power, h("button", { class: "danger wide", onclick: () => { this.circuit.wires.delete(wid); this.closeInspector(); this.edited(); } }, "Delete wire")),
        { peek: true, kind: "inspector", onClose: r => { if (!r) { this.sel = null; this.cc.selection = null; this.cc.request(); } } });
      this.updateLive();
    },
    duplicate(nid) {
      const n = this.circuit.nodes.get(nid);
      const c = this.circuit.add(n.part, n.x + 40, n.y + 40, this.circuit.defaultLabel(n.part), JSON.parse(JSON.stringify(n.params)));
      this.edited();
      this.cc.select({ type: "node", id: c.id });
    },
    deleteNode(nid) { this.circuit.remove(nid); this.closeInspector(); this.edited(); },

    // ---------------- parts picker
    partPicker() {
      const list = h("div", { class: "list" });
      const search = h("input", { class: "search", type: "search", placeholder: "Search parts…" });
      const fill = () => {
        const q = search.value.trim().toLowerCase();
        list.replaceChildren();
        D.categories.forEach(cat => {
          const parts = D.parts.filter(p => p.category === cat && (!q || p.name.toLowerCase().includes(q) || cat.toLowerCase().includes(q)));
          if (!parts.length) return;
          list.append(section(cat));
          parts.forEach(p => list.append(h("div", { class: "item partrow", onclick: () => { closeSheet(); this.addPart(p.id); } },
            h("span", { class: "dot", style: "background:" + p.color }),
            h("div", { class: "grow" }, h("div", { class: "name" }, p.name),
              h("div", { class: "meta" }, p.consumption ? "Uses " + p.consumption + " rW" : (p.makes || "Uses no power"))))));
        });
      };
      search.addEventListener("input", fill);
      fill();
      openSheet(h("div", null, h("h2", null, "Add a part"), search, list), { modal: true });
    },

    // ---------------- files
    menu() { editorMenu(); },
    saveToMine() {
      const mine = store.get("mybuilds", []);
      const data = this.circuit.toDict();
      if (this.myKey) {
        const i = mine.findIndex(m => m.key === this.myKey);
        if (i >= 0) { mine[i].data = data; mine[i].savedAt = Date.now(); store.set("mybuilds", mine); toast("Saved “" + this.circuit.name + "”"); return; }
      }
      this.myKey = "b" + Date.now();
      mine.unshift({ key: this.myKey, savedAt: Date.now(), data });
      store.set("mybuilds", mine);
      this.autosave();
      toast("Saved to My builds");
    },
  };

  function safeName(name) { return (name.replace(/[^\w .-]+/g, " ").trim().replace(/\s+/g, " ") || "build") + ".cfb"; }

  function exportFile(circuit) {
    const text = JSON.stringify(circuit.toDict(), null, 2), name = safeName(circuit.name);
    if (Bridge && Bridge.saveFile) { Bridge.saveFile(name, text); return; }
    const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })), download: name });
    document.body.append(a); a.click(); a.remove();
  }
  function importFile() {
    if (Bridge && Bridge.openFile) { Bridge.openFile(); return; }
    $("fileInput").value = "";
    $("fileInput").click();
  }
  $("fileInput").addEventListener("change", () => {
    const f = $("fileInput").files[0];
    if (!f) return;
    f.text().then(t => window.CFApp.fileOpened(t, f.name));
  });

  function renameBuild() {
    const input = h("input", { class: "textin wide", value: editor.circuit.name });
    const notes = h("textarea", { class: "textin wide", rows: 3, placeholder: "Notes about this build", style: "margin-top:8px;resize:vertical" });
    notes.value = editor.circuit.description;
    openSheet(h("div", null, h("h2", null, "Build details"), input, notes,
      h("button", { class: "primary wide", style: "margin-top:12px", onclick: () => {
        editor.circuit.name = input.value.trim() || "Untitled build";
        editor.circuit.description = notes.value;
        closeSheet(); editor.edited(); updateSubtitle();
      } }, "Done")), { modal: true });
  }

  function editorMenu() {
    const item = (title, sub, fn) => h("button", { onclick: () => { closeSheet(); fn(); } }, title, sub ? h("span", { class: "muted" }, sub) : null);
    openSheet(h("div", null, h("h2", null, editor.circuit.name),
      h("div", { class: "menu" },
        item("New build", "Start from an empty canvas", () => {
          const go = () => { editor.load(new CF.Circuit(), null); };
          if (editor.circuit.nodes.size) confirmSheet("Start a new build?", "The current build stays in My builds only if you saved it.", "New build", go); else go();
        }),
        item("Save to My builds", editor.myKey ? "Updates your saved copy" : "Keep it in the Builds tab", () => editor.saveToMine()),
        item("Rename / notes", null, renameBuild),
        item("Export .cfb file", "Share with the desktop app or friends", () => exportFile(editor.circuit)),
        item("Open .cfb file", null, importFile),
        item("Tidy up", "Arrange parts by power flow, two columns per row", () => { editor.circuit.autoLayout(250, 30, null, 2); editor.edited(); editor.cc.fit(); }),
        item("Reset simulation", "Refill batteries and stop timers", () => { editor.sim.reset(); editor.cc.request(); editor.updateStats(); }),
        item("How to use the editor", null, helpSheet))), { modal: true });
  }

  function helpSheet() {
    const tips = ["Tap + to add a part. It lands in the middle of the screen.",
      "Drag a part to move it. Drag with one finger on empty space to pan, pinch to zoom.",
      "Drag from a slot dot to another slot dot to wire them: outputs are on the right, inputs on the left.",
      "Drag a wire's end off its slot to unplug it. Each slot takes one wire, just like in game.",
      "Tap a part to see its live power and settings. Double-tap it to use it: flip a switch, press a button, trip a sensor.",
      "Panels shows every slot by name; Models shows each part as a picture of the real thing."];
    openSheet(h("div", null, h("h2", null, "Using the editor"), ...tips.map(t => h("p", { class: "muted" }, "• " + t))), { modal: true });
  }

  // ================================================================ builds
  let buildCat = "All";
  function myEntries() {
    return store.get("mybuilds", []).map(m => {
      let c = null;
      try { c = CF.Circuit.fromDict(m.data); } catch (e) { return null; }
      return { key: m.key, name: c.name, category: "My builds", summary: c.description || "Saved " + new Date(m.savedAt).toLocaleDateString(), circuit: c, mine: true };
    }).filter(Boolean);
  }
  const WRAP = 2;  // phone layouts: two columns per band
  const libEntries = D.builds.map(b => ({ key: b.id, name: b.name, category: b.category, summary: b.summary, build: b, circuit: CF.buildCircuit(b, b.manual ? 0 : WRAP) }));
  function stats(c) {
    const sim = new CF.Simulator(c.copy(), true, 1);
    let draw = 0;
    c.nodes.forEach(n => { draw += CF.def(n).consumption; });
    return { draw, gen: sim.totals.generationMax, storage: sim.totals.capacity };
  }
  libEntries.forEach(e => { e.stats = stats(e.circuit); });

  function renderBuildChips() {
    const chips = $("buildChips");
    chips.replaceChildren(...["All", ...D.libraryCategories, "My builds"].map(cat =>
      h("button", { class: cat === buildCat ? "on" : "", onclick: () => { buildCat = cat; renderBuilds(); } }, cat)));
  }
  function renderBuilds() {
    renderBuildChips();
    const q = $("buildSearch").value.trim().toLowerCase();
    let pool = buildCat === "My builds" ? myEntries() : libEntries.filter(e => buildCat === "All" || e.category === buildCat);
    if (q) pool = pool.filter(e => e.name.toLowerCase().includes(q) || e.summary.toLowerCase().includes(q) ||
      Object.keys(e.circuit.partCounts()).some(p => CF.part(p).name.toLowerCase().includes(q)));
    const list = $("buildList");
    list.replaceChildren();
    if (!pool.length) list.append(h("p", { class: "muted" }, buildCat === "My builds" ? "No saved builds yet. In the editor, open the ⋯ menu and choose Save to My builds." : "No builds match."));
    pool.forEach(e => {
      const s = e.stats || stats(e.circuit);
      const bits = [e.circuit.nodes.size + " parts", "up to " + s.draw + " rW draw"];
      if (s.gen) bits.push("makes up to " + s.gen + " rW");
      list.append(h("div", { class: "card", onclick: () => openBuild(e) }, tag(e.category, CAT_COLORS[e.category] || "#8f96a3"),
        h("div", { class: "cardtitle" }, e.name), h("div", { class: "muted small" }, e.summary), h("div", { class: "faint small", style: "margin-top:6px" }, bits.join(" · "))));
    });
  }
  $("buildSearch").addEventListener("input", renderBuilds);

  function openBuild(e) {
    const circuit = e.circuit.copy();
    const sim = new CF.Simulator(circuit, true, 1);
    const canvas = h("canvas");
    const seg = h("div", { class: "seg" }, ...["panels", "models"].map(m => h("button", { "data-mode": m }, m === "panels" ? "Panels" : "Models")));
    const preview = h("div", { class: "preview" }, canvas, seg, h("div", { class: "hint" }, "Live preview: double-tap parts to try them"));
    const body = h("div", null, preview);
    const pad = h("div", { class: "pad" });
    body.append(pad);
    pad.append(tag(e.category, CAT_COLORS[e.category] || "#8f96a3"), h("h2", { style: "margin:8px 0 2px" }, e.name), h("p", { class: "muted", style: "margin:0 0 12px" }, e.summary));
    pad.append(h("button", { class: "primary wide", onclick: () => {
      const go = () => { closePage(); editor.load(e.circuit.copy(), e.mine ? e.key : null); show("editor"); };
      if (editor.circuit.nodes.size && !e.mine) confirmSheet("Open “" + e.name + "”?", "It replaces what's in the editor. Save your current build to My builds first if you want to keep it.", "Open", go); else go();
    } }, "Open in editor"));
    const s = e.stats || stats(e.circuit);
    pad.append(h("div", { class: "grid2", style: "margin-top:12px" },
      ...[["Parts", e.circuit.nodes.size], ["Peak draw", s.draw + " rW"], ["Generation", s.gen ? s.gen + " rW" : "–"], ["Storage", s.storage ? fmt(s.storage) + " rWm" : "–"]]
        .map(([k, v]) => h("div", { class: "statbox" }, h("div", { class: "k" }, k), h("div", { class: "v" }, String(v))))));
    if (e.build) {
      pad.append(section("How it works"), h("ol", { class: "steps" }, ...e.build.steps.map(t => h("li", null, t))));
      if (e.build.notes.length) pad.append(section("Good to know"), ...e.build.notes.map(t => h("p", { class: "muted", style: "margin:4px 0" }, "• " + t)));
    }
    pad.append(section("Parts to craft"));
    Object.entries(e.circuit.partCounts()).sort((a, b) => D.categories.indexOf(CF.part(a[0]).category) - D.categories.indexOf(CF.part(b[0]).category) || CF.part(a[0]).name.localeCompare(CF.part(b[0]).name))
      .forEach(([pid, n]) => pad.append(kv(CF.part(pid).name + (pid === "rf_transmitter" ? " (carried)" : ""), "×" + n)));
    if (e.mine) {
      pad.append(h("div", { class: "row", style: "margin-top:16px" },
        h("button", { class: "secondary grow", onclick: () => exportFile(e.circuit) }, "Export file"),
        h("button", { class: "danger grow", onclick: () => confirmSheet("Delete “" + e.name + "”?", "This removes it from My builds on this phone.", "Delete", () => {
          store.set("mybuilds", store.get("mybuilds", []).filter(m => m.key !== e.key));
          if (editor.myKey === e.key) editor.myKey = null;
          closePage(); renderBuilds();
        }) }, "Delete")));
    }
    let cc = null, timer = null;
    openPage(e.name, body, () => { clearInterval(timer); cc = null; });
    cc = new CircuitCanvas(canvas, { readOnly: true });
    const setMode = m => { seg.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.mode === m)); cc.setMode(m); setTimeout(() => cc.fit(0.9), 0); };
    seg.querySelectorAll("button").forEach(b => b.addEventListener("click", () => { editor.setMode(b.dataset.mode, true); setMode(b.dataset.mode); }));
    cc.set(circuit, sim);
    cc.on("action", nid => { sim.action(nid); cc.request(); });
    setMode(editor.mode);
    timer = setInterval(() => { if (cc && !document.hidden) { sim.tick(0.1); cc.request(); } }, 100);
  }

  // ================================================================ parts reference
  let partCat = "All";
  function renderParts() {
    $("partChips").replaceChildren(...["All", ...D.categories].map(cat =>
      h("button", { class: cat === partCat ? "on" : "", onclick: () => { partCat = cat; renderParts(); } }, cat)));
    const q = $("partSearch").value.trim().toLowerCase();
    const list = h("div", { class: "list" });
    D.parts.filter(p => (partCat === "All" || p.category === partCat) && (!q || p.name.toLowerCase().includes(q) || p.description.toLowerCase().includes(q)))
      .forEach(p => list.append(h("div", { class: "item partrow", onclick: () => partSheet(p) },
        h("span", { class: "dot", style: "background:" + p.color }),
        h("div", { class: "grow" }, h("div", { class: "name" }, p.name), h("div", { class: "meta" }, p.category + " · " + (p.consumption ? "uses " + p.consumption + " rW" : (p.makes || "uses no power")))),
        h("span", { class: "faint" }, "›"))));
    $("partList").replaceChildren(list);
  }
  $("partSearch").addEventListener("input", renderParts);
  function partSheet(p) {
    const facts = [["Power use", p.consumption ? p.consumption + " rW" : "None"]];
    if (p.max_output) facts.push(["Max output", p.max_output + " rW"]);
    if (p.capacity) { facts.push(["Capacity", fmt(p.capacity) + " rWm"]); facts.push(["Runs 10 rW for", dur(p.capacity / 10)]); }
    if (p.max_charge) facts.push(["Charge input", "up to about " + p.max_charge + " rW"]);
    facts.push(["Inputs", p.inputs.join(", ") || "None"], ["Outputs", p.outputs.join(", ") || "None"]);
    if (p.passthrough) facts.push(["Leftover power", p.outputs[p.pass_out] + " passes on what's left after its " + p.consumption + " rW"]);
    if (p.other_slots.length) facts.push(["Also has", p.other_slots.join(", ") + " (not power wires)"]);
    const art = h("canvas", { width: 300, height: 240, style: "width:150px;height:120px;display:block;margin:6px auto" });
    openSheet(h("div", null, tag(p.category, p.color), h("h2", null, p.name), art, h("p", { class: "muted" }, p.description),
      ...facts.map(([k, v]) => kv(k, v)),
      p.tips.length ? section("Tips") : null, ...p.tips.map(t => h("p", { class: "muted", style: "margin:4px 0" }, "• " + t)),
      h("button", { class: "primary wide", style: "margin-top:14px", onclick: () => { closeSheet(); show("editor"); setTimeout(() => editor.addPart(p.id), 50); } }, "Add to editor")),
      { modal: true });
    // the part as it looks working
    const ctx = art.getContext("2d");
    ctx.scale(3, 3);
    const vals = Object.assign(Object.fromEntries(p.params.map(x => [x.key, x.default])),
      { _level: 0.8, charge: 80, remaining: "30", stored: "ON", people: 1, level: 2, tripped: true, sending: true, has_target: false });
    window.CFDrawArt(ctx, D.models[p.id] || [], p.kind === "door" ? "open" : "on", vals, 0.4);
  }
  function dur(m) { const hrs = m / 60; return hrs >= 24 ? (hrs / 24).toFixed(1) + " days" : hrs >= 1 ? hrs.toFixed(1) + " hours" : m.toFixed(0) + " minutes"; }
  function renderBasics() {
    $("basicsBody").replaceChildren(...D.basics.flatMap(([t, b]) => [h("h4", null, t), h("p", null, b)]));
  }

  // ================================================================ power calculator
  const GEN_DEFAULT = { solar_panel: 60, wind_turbine: 50, small_generator: 100, water_wheel: 100 };
  const VERDICTS = {
    sustainable: ["Runs forever", "var(--good)", "Generation keeps up day and night."],
    survives: ["Makes it through the night", "var(--warn)", "But the batteries slowly drain over several days."],
    short: ["Not enough power", "var(--bad)", "Something will switch off."],
    "no-power": ["No power source", "var(--bad)", "Add a generator or battery."],
    idle: ["Add some devices", "var(--muted)", "Set how many of each device you plan to run."],
  };
  let calc = store.get("calc", null) || { devices: {}, generators: {}, batteries: {}, dayMin: 45, nightMin: 15 };
  function stepper(value, min, max, onChange, suffix) {
    const input = h("input", { type: "number", inputmode: "numeric", value, min, max });
    const clamp = v => Math.max(min, Math.min(max, Math.round(+v || 0)));
    const set = v => { input.value = clamp(v); onChange(+input.value); };
    input.addEventListener("change", () => set(input.value));
    return h("div", { class: "stepper" }, h("button", { onclick: () => set(+input.value - 1) }, "−"), input, h("button", { onclick: () => set(+input.value + 1) }, "+"),
      suffix ? h("span", { class: "mini", style: "padding-right:8px" }, suffix) : null);
  }
  function renderPower() {
    const body = $("powerBody");
    const scroll = $("screen-power").scrollTop;
    body.replaceChildren();
    const b = CF.budget(calc);
    const [title, color, sub] = VERDICTS[b.verdict];
    body.append(h("div", { class: "card" }, h("div", { class: "verdict", style: "color:" + color }, title), h("div", { class: "muted" }, sub),
      h("div", { class: "grid2", style: "margin-top:10px" },
        ...[["Devices use", b.draw + " rW"], ["Day generation", b.genDay.toFixed(0) + " rW"], ["Night generation", b.genNight.toFixed(0) + " rW"],
            ["Battery storage", b.storage ? fmt(b.storage) + " rWm" : "–"], ["One night needs", b.nightNeed ? fmt(b.nightNeed) + " rWm" : "Nothing"],
            ["One day refills", b.storage ? fmt(b.dayStore) + " rWm" : "–"], ["Batteries alone last", b.runtimeMin !== null ? CF.formatMinutes(b.runtimeMin) : "–"],
            ["Empty to full", b.fullChargeMin !== null ? CF.formatMinutes(b.fullChargeMin) : "–"]]
          .map(([k, v]) => h("div", { class: "statbox" }, h("div", { class: "k" }, k), h("div", { class: "v" }, v)))),
      ...b.notes.map(n => h("p", { class: "muted small", style: "margin:8px 0 0" }, n))));
    body.append(h("div", { class: "row" },
      h("button", { class: "secondary grow", onclick: () => { calc = CF.budgetFromCircuit(editor.circuit); calc.dayMin = +calc.dayMin; store.set("calc", calc); renderPower(); toast("Loaded “" + editor.circuit.name + "”"); } }, "Use editor build"),
      h("button", { class: "secondary grow", onclick: () => { calc = { devices: {}, generators: {}, batteries: {}, dayMin: calc.dayMin, nightMin: calc.nightMin }; store.set("calc", calc); renderPower(); } }, "Clear")));
    const changed = () => { store.set("calc", calc); renderPower(); };

    body.append(section("Generators"));
    D.parts.filter(p => CF.GEN.has(p.kind) && p.calc).forEach(p => {
      const [q, pct] = calc.generators[p.id] || [0, GEN_DEFAULT[p.id] || 100];
      body.append(h("div", { class: "card" }, h("div", { class: "row" }, h("div", { class: "grow" }, h("div", { class: "partrow name" }, p.name), h("div", { class: "mini" }, p.makes)),
        stepper(q, 0, 99, v => { calc.generators[p.id] = [v, pct]; if (!v) delete calc.generators[p.id]; changed(); })),
        q ? h("div", { class: "field" }, h("label", null, "Average output"), stepper(pct, 0, 100, v => { calc.generators[p.id] = [q, v]; changed(); }, "%")) : null));
    });
    body.append(section("Batteries"));
    D.parts.filter(p => p.kind === "battery").forEach(p => {
      body.append(h("div", { class: "field" }, h("label", null, p.name.replace(" Rechargeable", ""), h("div", { class: "mini" }, p.makes)),
        stepper(calc.batteries[p.id] || 0, 0, 20, v => { if (v) calc.batteries[p.id] = v; else delete calc.batteries[p.id]; changed(); })));
    });
    body.append(section("Devices"));
    const used = D.parts.filter(p => p.consumption > 0 && p.calc && calc.devices[p.id]);
    const rest = D.parts.filter(p => p.consumption > 0 && p.calc && !calc.devices[p.id]);
    const devRow = p => h("div", { class: "field" }, h("label", null, p.name, h("div", { class: "mini" }, "uses " + p.consumption + " rW" + (calc.devices[p.id] ? " · " + calc.devices[p.id] * p.consumption + " rW total" : ""))),
      stepper(calc.devices[p.id] || 0, 0, 99, v => { if (v) calc.devices[p.id] = v; else delete calc.devices[p.id]; changed(); }));
    used.forEach(p => body.append(devRow(p)));
    const more = h("details", null, h("summary", { class: "muted", style: "padding:10px 0" }, used.length ? "Add more devices" : "Pick devices"), ...rest.map(devRow));
    if (!used.length) more.open = true;
    body.append(more);
    body.append(section("Your server"),
      h("div", { class: "field" }, h("label", null, "Day length"), stepper(calc.dayMin, 1, 600, v => { calc.dayMin = v; changed(); }, "min")),
      h("div", { class: "field" }, h("label", null, "Night length"), stepper(calc.nightMin, 1, 600, v => { calc.nightMin = v; changed(); }, "min")),
      h("p", { class: "faint small" }, "Vanilla servers run about 45 minutes of day and 15 of night. Modded servers may differ."));
    $("screen-power").scrollTop = scroll;
  }

  // ================================================================ bridge callbacks
  window.CFApp = {
    fileOpened(text, name) {
      try {
        const c = CF.Circuit.fromDict(JSON.parse(text));
        const go = () => { editor.load(c, null); show("editor"); toast("Opened " + (name || c.name)); };
        if (editor.circuit.nodes.size) confirmSheet("Open “" + c.name + "”?", "It replaces what's in the editor.", "Open", go); else go();
      } catch (e) {
        toast("Couldn't open " + (name || "that file") + ": " + e.message);
      }
    },
    fileSaved(ok, message) { toast(message || (ok ? "Saved" : "Couldn't save the file")); },
    back() {
      if (!$("sheet").hidden) { if ($("sheet").dataset.kind === "inspector") editor.closeInspector(); else closeSheet(); return true; }
      if (closePage()) return true;
      if (screen !== "editor") { show("editor"); return true; }
      editor.autosave();
      return false;
    },
    pause() { editor.autosave(); },
  };

  // ================================================================ start
  window.CFDebug = { editor, show };
  editor.init();
  renderBasics();
  renderParts();
  show("editor");
  if (Bridge && Bridge.ready) Bridge.ready();
})();
