// Circuit canvas for the Android app: draws panels or physical models and handles touch.
(function (G) {
  "use strict";
  const CF = G.CF, M = CF.metrics;
  const COLORS = {
    card: "#1d2025", border: "#2a2e36", text: "#eceef2", muted: "#8f96a3", faint: "#5d6470", accent: "#f2c14e",
    good: "#3ecf8e", warn: "#ffb84d", canvas: "#0d0e11", grid: "#1a1c21", wireOff: "#4a505c", wireOn: "#f2c14e",
  };
  const STATUS = { on: COLORS.good, open: COLORS.good, charging: COLORS.accent, under: COLORS.warn };
  const GRID = 20, PORT_R = 6;

  function portY(i) { return M.HEADER + i * M.ROW + M.ROW / 2; }
  function modelPortY(i, n) { const c = M.ART_Y + 40 * M.ART_SCALE; return c - (n - 1) * M.PORT_GAP / 2 + i * M.PORT_GAP; }
  function font(px, bold) { return (bold ? "700 " : "500 ") + px + "px system-ui, -apple-system, Roboto, sans-serif"; }
  function hexAlpha(hex, a) {
    const h = hex.replace("#", "");
    const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
    return "rgba(" + r + "," + g + "," + b + "," + a + ")";
  }
  function rrect(ctx, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function ellipsize(ctx, text, max) {
    if (ctx.measureText(text).width <= max) return text;
    let t = text;
    while (t.length > 1 && ctx.measureText(t + "…").width > max) t = t.slice(0, -1);
    return t + "…";
  }
  function bezier(ax, ay, bx, by) {
    const dx = Math.max(40, Math.abs(bx - ax) * 0.5);
    return [ax, ay, ax + dx, ay, bx - dx, by, bx, by];
  }
  function bezPoint(b, t) {
    const u = 1 - t;
    return [u * u * u * b[0] + 3 * u * u * t * b[2] + 3 * u * t * t * b[4] + t * t * t * b[6],
            u * u * u * b[1] + 3 * u * u * t * b[3] + 3 * u * t * t * b[5] + t * t * t * b[7]];
  }

  // ---------------------------------------------------------------- model art
  function drawArt(ctx, items, status, vals, now) {
    const on = CF.ON_STATES.includes(status);
    items.forEach(it => drawItem(ctx, it, on, status, vals, now));
  }
  function drawItem(ctx, it, on, status, vals, now) {
    if (!CF.check(it.when, status, vals)) return;
    const t = it.t;
    if (t === "group") {
      ctx.save();
      if (it.spin && on) { ctx.translate(it.cx, it.cy); ctx.rotate(((now * it.spin) % 360) * Math.PI / 180); ctx.translate(-it.cx, -it.cy); }
      it.items.forEach(s => drawItem(ctx, s, on, status, vals, now));
      ctx.restore();
      return;
    }
    if (t === "glow") {
      const g = ctx.createRadialGradient(it.cx, it.cy, 0, it.cx, it.cy, it.rad);
      g.addColorStop(0, hexAlpha(it.color, 0.47)); g.addColorStop(1, hexAlpha(it.color, 0));
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(it.cx, it.cy, it.rad, 0, Math.PI * 2); ctx.fill();
      return;
    }
    if (t === "text") {
      const size = it.size || 8;
      ctx.font = font(size, it.bold !== false);
      ctx.fillStyle = on && it.on_color ? it.on_color : it.color;
      ctx.textAlign = it.align || "center";
      ctx.textBaseline = "middle";
      ctx.fillText(CF.fillText(it.text, vals), it.x, it.y - size * 0.3);
      return;
    }
    const fill = on && it.on_fill ? it.on_fill : it.fill;
    const stroke = on && it.on_stroke ? it.on_stroke : it.stroke;
    ctx.lineWidth = it.sw || 1.5;
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.beginPath();
    if (t === "rect") {
      let w = it.w;
      if (it.level === "charge") { w = w * Math.max(0, Math.min(1, +vals._level || 0)); if (w <= 0.2) return; }
      if (it.r) rrect(ctx, it.x, it.y, w, it.h, it.r); else ctx.rect(it.x, it.y, w, it.h);
    } else if (t === "circle") ctx.arc(it.cx, it.cy, it.rad, 0, Math.PI * 2);
    else if (t === "ellipse") ctx.ellipse(it.cx, it.cy, it.rx, it.ry, 0, 0, Math.PI * 2);
    else if (t === "line" || t === "poly") {
      it.pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
      if (t === "poly" && it.closed !== false) ctx.closePath();
    }
    const open = t === "line" || (t === "poly" && it.closed === false);
    if (fill && !open) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
  }

  // ---------------------------------------------------------------- the canvas
  class CircuitCanvas {
    constructor(canvas, opts) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.readOnly = !!(opts && opts.readOnly);
      this.mode = "panels";
      this.circuit = null; this.sim = null;
      this.view = { ox: 0, oy: 0, s: 1 };
      this.selection = null;           // {type:"node"|"wire", id}
      this.drag = null;
      this.pointers = new Map();
      this.lastTap = { id: null, time: 0 };
      this.listeners = {};
      this.pending = false;
      this.spinning = false;
      this.bind();
      new ResizeObserver(() => this.resize()).observe(canvas);
      this.resize();
    }
    on(ev, fn) { this.listeners[ev] = fn; return this; }
    emit(ev, ...a) { if (this.listeners[ev]) this.listeners[ev](...a); }

    set(circuit, sim) { this.circuit = circuit; this.sim = sim; this.selection = null; this.request(); }
    setMode(mode) { this.mode = mode; this.request(); }
    select(sel) { this.selection = sel; this.emit("select", sel); this.request(); }

    resize() {
      const r = this.canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      if (!r.width || !r.height) return;
      this.canvas.width = Math.round(r.width * dpr);
      this.canvas.height = Math.round(r.height * dpr);
      this.dpr = dpr; this.w = r.width; this.h = r.height;
      this.request();
    }
    request() {
      if (this.pending) return;
      this.pending = true;
      requestAnimationFrame(() => { this.pending = false; this.draw(); });
    }

    // geometry
    size(n) {
      const d = CF.def(n);
      return this.mode === "models" ? [M.MODEL_W, M.MODEL_H] : [M.NODE_WIDTH, M.nodeHeight(d)];
    }
    portPos(n, index, isOut) {
      const d = CF.def(n);
      if (this.mode === "models") {
        const count = (isOut ? d.outputs : d.inputs).length;
        return [n.x + (isOut ? M.MODEL_W : 0), n.y + modelPortY(index, count)];
      }
      return [n.x + (isOut ? M.NODE_WIDTH : 0), n.y + portY(index)];
    }
    toWorld(sx, sy) { return [(sx - this.view.ox) / this.view.s, (sy - this.view.oy) / this.view.s]; }
    bounds() {
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      if (!this.circuit) return null;
      this.circuit.nodes.forEach(n => {
        const [w, h] = this.size(n);
        x0 = Math.min(x0, n.x); y0 = Math.min(y0, n.y); x1 = Math.max(x1, n.x + w); y1 = Math.max(y1, n.y + h);
      });
      return x0 === Infinity ? null : [x0, y0, x1, y1];
    }
    fit(maxScale) {
      const b = this.bounds();
      if (!b || !this.w) { this.view = { ox: this.w / 2, oy: this.h / 3, s: 0.8 }; this.request(); return; }
      const pad = 30, top = this.readOnly ? 30 : 60, bottom = this.readOnly ? 20 : 80;
      const sx = (this.w - pad * 2) / (b[2] - b[0] + 20), sy = (this.h - top - bottom) / (b[3] - b[1] + 20);
      const s = Math.max(0.15, Math.min(maxScale || 1.1, sx, sy));
      this.view = { s, ox: (this.w - (b[2] - b[0]) * s) / 2 - b[0] * s, oy: top + (this.h - top - bottom - (b[3] - b[1]) * s) / 2 - b[1] * s };
      this.request();
    }
    centerWorld() { return this.toWorld(this.w / 2, this.h / 2); }

    // hit tests (screen coords)
    portAt(sx, sy, radius) {
      const [wx, wy] = this.toWorld(sx, sy);
      const r = (radius || 22) / this.view.s;
      let best = null, bestD = r * r;
      this.circuit.nodes.forEach(n => {
        const d = CF.def(n);
        [[d.inputs, false], [d.outputs, true]].forEach(([names, isOut]) => names.forEach((_, i) => {
          const [px, py] = this.portPos(n, i, isOut);
          const dd = (px - wx) ** 2 + (py - wy) ** 2;
          if (dd < bestD) { bestD = dd; best = { node: n.id, index: i, isOut }; }
        }));
      });
      return best;
    }
    nodeAt(sx, sy) {
      const [wx, wy] = this.toWorld(sx, sy);
      const nodes = [...this.circuit.nodes.values()].reverse();
      for (const n of nodes) {
        const [w, h] = this.size(n);
        if (wx >= n.x && wx <= n.x + w && wy >= n.y && wy <= n.y + h) return n.id;
      }
      return null;
    }
    wireAt(sx, sy) {
      const [wx, wy] = this.toWorld(sx, sy);
      const lim = (12 / this.view.s) ** 2;
      for (const w of this.circuit.wires.values()) {
        const b = this.wireCurve(w);
        for (let i = 0; i <= 24; i++) {
          const [x, y] = bezPoint(b, i / 24);
          if ((x - wx) ** 2 + (y - wy) ** 2 < lim) return w.id;
        }
      }
      return null;
    }
    wireCurve(w) {
      const a = this.portPos(this.circuit.nodes.get(w.src), w.srcPort, true);
      const b = this.portPos(this.circuit.nodes.get(w.dst), w.dstPort, false);
      return bezier(a[0], a[1], b[0], b[1]);
    }

    // ------------------------------------------------------------- input
    bind() {
      const c = this.canvas;
      c.addEventListener("pointerdown", e => this.down(e));
      c.addEventListener("pointermove", e => this.move(e));
      c.addEventListener("pointerup", e => this.up(e));
      c.addEventListener("pointercancel", e => this.up(e, true));
      c.addEventListener("wheel", e => {
        e.preventDefault();
        const r = c.getBoundingClientRect();
        this.zoomAt(e.clientX - r.left, e.clientY - r.top, e.deltaY < 0 ? 1.15 : 1 / 1.15);
      }, { passive: false });
    }
    local(e) { const r = this.canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
    zoomAt(sx, sy, f) {
      const s = Math.max(0.15, Math.min(3, this.view.s * f));
      f = s / this.view.s;
      this.view.ox = sx - (sx - this.view.ox) * f;
      this.view.oy = sy - (sy - this.view.oy) * f;
      this.view.s = s;
      this.request();
    }
    down(e) {
      if (!this.circuit) return;
      this.canvas.setPointerCapture(e.pointerId);
      const [x, y] = this.local(e);
      this.pointers.set(e.pointerId, { x, y });
      if (this.pointers.size === 2) {
        const [a, b] = [...this.pointers.values()];
        if (this.drag && this.drag.kind === "wire") this.drag = null;
        this.drag = { kind: "pinch", dist: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
        this.request();
        return;
      }
      if (this.pointers.size > 2) return;
      const t0 = performance.now();
      const port = this.readOnly ? null : this.portAt(x, y, this.view.s < 0.6 ? 16 : 22);
      if (port) {
        let start = port;
        const c = this.circuit;
        if (!port.isOut) {
          const w = c.wireInto(port.node, port.index);
          if (w) { c.wires.delete(w.id); start = { node: w.src, index: w.srcPort, isOut: true }; this.emit("edit", "Unwire"); }
        } else {
          const w = c.wireFrom(port.node, port.index);
          if (w) { c.wires.delete(w.id); start = { node: w.dst, index: w.dstPort, isOut: false }; this.emit("edit", "Unwire"); }
        }
        this.drag = { kind: "wire", from: start, x, y, sx: x, sy: y, t0 };
        this.request();
        return;
      }
      const nid = this.nodeAt(x, y);
      if (nid) {
        const n = this.circuit.nodes.get(nid);
        this.drag = { kind: "node", id: nid, sx: x, sy: y, nx: n.x, ny: n.y, moved: false, t0 };
        return;
      }
      this.drag = { kind: "pan", sx: x, sy: y, ox: this.view.ox, oy: this.view.oy, moved: false, t0 };
    }
    move(e) {
      if (!this.pointers.has(e.pointerId)) return;
      const [x, y] = this.local(e);
      this.pointers.set(e.pointerId, { x, y });
      const d = this.drag;
      if (!d) return;
      if (d.kind === "pinch" && this.pointers.size >= 2) {
        const [a, b] = [...this.pointers.values()];
        const dist = Math.hypot(a.x - b.x, a.y - b.y), mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
        this.view.ox += mx - d.mx; this.view.oy += my - d.my;
        if (d.dist > 0) this.zoomAt(mx, my, dist / d.dist);
        d.dist = dist; d.mx = mx; d.my = my;
        this.request();
        return;
      }
      const far = Math.hypot(x - d.sx, y - d.sy) > 8;
      if (d.kind === "wire") { d.x = x; d.y = y; this.request(); }
      else if (d.kind === "node" && !this.readOnly && (d.moved || far)) {
        d.moved = true;
        const n = this.circuit.nodes.get(d.id);
        n.x = d.nx + (x - d.sx) / this.view.s; n.y = d.ny + (y - d.sy) / this.view.s;
        this.request();
      } else if (d.kind === "pan" || (d.kind === "node" && this.readOnly)) {
        if (d.moved || far) {
          if (d.kind === "node") { this.drag = { kind: "pan", sx: d.sx, sy: d.sy, ox: this.view.ox, oy: this.view.oy, moved: true }; }
          const p = this.drag;
          p.moved = true;
          this.view.ox = p.ox + (x - p.sx); this.view.oy = p.oy + (y - p.sy);
          this.request();
        }
      }
    }
    up(e, cancel) {
      const had = this.pointers.has(e.pointerId);
      this.pointers.delete(e.pointerId);
      if (!had) return;
      const d = this.drag;
      if (!d) return;
      if (d.kind === "pinch") { if (this.pointers.size === 0) this.drag = null; return; }
      this.drag = null;
      const [x, y] = this.local(e);
      if (cancel) { this.request(); return; }
      if (d.kind === "wire") {
        const target = this.portAt(x, y, 26);
        if (target && !(target.node === d.from.node && target.index === d.from.index && target.isOut === d.from.isOut)) {
          if (target.isOut === d.from.isOut) this.emit("message", "Wire an output (right side) to an input (left side).");
          else {
            const out = d.from.isOut ? d.from : target, inp = d.from.isOut ? target : d.from;
            const why = this.circuit.canConnect(out.node, out.index, inp.node, inp.index);
            if (why) this.emit("message", why);
            else { this.circuit.connect(out.node, out.index, inp.node, inp.index); this.emit("edit", "Wire"); }
          }
        } else if (Math.hypot(x - d.sx, y - d.sy) < 8) {
          this.emit("message", "Drag from a slot to another slot to wire them.");
        }
        this.request();
        return;
      }
      if (d.kind === "node" && d.moved) {
        const n = this.circuit.nodes.get(d.id);
        n.x = Math.round(n.x / GRID) * GRID; n.y = Math.round(n.y / GRID) * GRID;
        this.emit("edit", "Move");
        this.request();
        return;
      }
      if (d.moved) return;
      // a tap
      const now = performance.now();
      if (d.kind === "node") {
        if (this.lastTap.id === d.id && now - this.lastTap.time < 380) {
          this.lastTap = { id: null, time: 0 };
          this.emit("action", d.id);
        } else {
          this.lastTap = { id: d.id, time: now };
          this.select({ type: "node", id: d.id });
        }
        return;
      }
      const wid = this.wireAt(x, y);
      this.lastTap = { id: null, time: 0 };
      this.select(wid ? { type: "wire", id: wid } : null);
    }

    // ------------------------------------------------------------- drawing
    draw() {
      const ctx = this.ctx, dpr = this.dpr || 1;
      if (!this.w) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = COLORS.canvas;
      ctx.fillRect(0, 0, this.w, this.h);
      const { ox, oy, s } = this.view;
      // grid dots
      const step = s < 0.6 ? GRID * 4 : GRID;
      const [wx0, wy0] = this.toWorld(0, 0), [wx1, wy1] = this.toWorld(this.w, this.h);
      ctx.fillStyle = COLORS.grid;
      for (let gx = Math.floor(wx0 / step) * step; gx < wx1; gx += step)
        for (let gy = Math.floor(wy0 / step) * step; gy < wy1; gy += step) ctx.fillRect(gx * s + ox - 1, gy * s + oy - 1, 2, 2);
      if (!this.circuit) return;
      ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * ox, dpr * oy);
      const now = performance.now() / 1000;
      this.spinning = false;
      // wires
      this.circuit.wires.forEach(w => this.drawWire(ctx, w));
      // nodes
      this.circuit.nodes.forEach(n => (this.mode === "models" ? this.drawModel(ctx, n, now) : this.drawPanel(ctx, n)));
      // ports
      this.circuit.nodes.forEach(n => this.drawPorts(ctx, n));
      // wire being drawn
      const d = this.drag;
      if (d && d.kind === "wire") {
        const n = this.circuit.nodes.get(d.from.node);
        const [ax, ay] = this.portPos(n, d.from.index, d.from.isOut);
        const [bx, by] = this.toWorld(d.x, d.y);
        const b = d.from.isOut ? bezier(ax, ay, bx, by) : bezier(bx, by, ax, ay);
        ctx.setLineDash([6, 5]);
        ctx.strokeStyle = COLORS.accent; ctx.lineWidth = 2.4 / Math.min(1, s);
        ctx.beginPath(); ctx.moveTo(b[0], b[1]); ctx.bezierCurveTo(b[2], b[3], b[4], b[5], b[6], b[7]); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = COLORS.accent;
        ctx.beginPath(); ctx.arc(bx, by, 7, 0, Math.PI * 2); ctx.fill();
      }
      ctx.setTransform(1, 0, 0, 1, 0, 0);
    }
    drawWire(ctx, w) {
      const power = this.sim ? this.sim.wirePower[w.id] || 0 : 0;
      const sel = this.selection && this.selection.type === "wire" && this.selection.id === w.id;
      const b = this.wireCurve(w);
      ctx.strokeStyle = sel ? "#ffffff" : power > 0 ? COLORS.wireOn : COLORS.wireOff;
      ctx.lineWidth = (power > 0 ? 2.6 : 2) + (sel ? 1 : 0);
      ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(b[0], b[1]); ctx.bezierCurveTo(b[2], b[3], b[4], b[5], b[6], b[7]); ctx.stroke();
      if (power > 0 || sel) {
        const [mx, my] = bezPoint(b, 0.5);
        const label = String(power);
        ctx.font = font(10.5, true);
        const tw = ctx.measureText(label).width + 12;
        rrect(ctx, mx - tw / 2, my - 9, tw, 18, 9);
        ctx.fillStyle = power > 0 ? "#2d2716" : COLORS.card; ctx.fill();
        ctx.strokeStyle = power > 0 ? COLORS.wireOn : COLORS.wireOff; ctx.lineWidth = 1; ctx.stroke();
        ctx.fillStyle = power > 0 ? COLORS.wireOn : COLORS.muted;
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(label, mx, my + 0.5);
      }
    }
    nodeState(n) {
      const st = this.sim && this.sim.states[n.id];
      return st || { status: "idle", text: "", ins: [], outs: [] };
    }
    drawPanel(ctx, n) {
      const d = CF.def(n), st = this.nodeState(n);
      const W = M.NODE_WIDTH, H = M.nodeHeight(d), x = n.x, y = n.y;
      const statusCol = STATUS[st.status] || COLORS.faint;
      const sel = this.selection && this.selection.type === "node" && this.selection.id === n.id;
      ctx.save(); ctx.translate(x, y);
      rrect(ctx, 0, 0, W, H, 10); ctx.fillStyle = COLORS.card; ctx.fill();
      ctx.save(); rrect(ctx, 0, 0, W, H, 10); ctx.clip();
      ctx.fillStyle = hexAlpha(d.color, 0.18); ctx.fillRect(0, 0, W, M.HEADER);
      ctx.restore();
      ctx.strokeStyle = hexAlpha(d.color, 0.35); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, M.HEADER); ctx.lineTo(W, M.HEADER); ctx.stroke();
      ctx.fillStyle = statusCol; ctx.beginPath(); ctx.arc(14, M.HEADER / 2, 4.5, 0, Math.PI * 2); ctx.fill();
      ctx.font = font(12.5, true); ctx.fillStyle = COLORS.text; ctx.textAlign = "left"; ctx.textBaseline = "middle";
      ctx.fillText(ellipsize(ctx, CF.title(n), W - 34), 26, M.HEADER / 2 + 0.5);
      ctx.font = font(11); ctx.fillStyle = COLORS.muted;
      const half = W / 2 - 8;
      d.inputs.forEach((name, i) => { ctx.textAlign = "left"; ctx.fillText(ellipsize(ctx, name, half), 12, portY(i)); });
      d.outputs.forEach((name, i) => { ctx.textAlign = "right"; ctx.fillText(ellipsize(ctx, name, half), W - 12, portY(i)); });
      if (!d.inputs.length && !d.outputs.length) { ctx.textAlign = "left"; ctx.fillText("No wires: wireless", 12, portY(0)); }
      const fy = H - M.FOOTER;
      ctx.strokeStyle = COLORS.border; ctx.beginPath(); ctx.moveTo(8, fy); ctx.lineTo(W - 8, fy); ctx.stroke();
      ctx.font = font(11, st.status === "under");
      ctx.fillStyle = ["on", "open", "under", "charging"].includes(st.status) ? statusCol : COLORS.muted;
      ctx.textAlign = "left";
      ctx.fillText(ellipsize(ctx, st.text || "", W - 60), 12, fy + M.FOOTER / 2);
      if (d.consumption) { ctx.textAlign = "right"; ctx.fillStyle = COLORS.faint; ctx.fillText(d.consumption + " rW", W - 12, fy + M.FOOTER / 2); }
      rrect(ctx, 0, 0, W, H, 10);
      ctx.strokeStyle = sel ? COLORS.accent : st.status === "under" ? COLORS.warn : COLORS.border;
      ctx.lineWidth = sel ? 2 : 1.2; ctx.stroke();
      ctx.restore();
    }
    drawModel(ctx, n, now) {
      const d = CF.def(n), st = this.nodeState(n);
      const W = M.MODEL_W, H = M.MODEL_H;
      const sel = this.selection && this.selection.type === "node" && this.selection.id === n.id;
      const statusCol = STATUS[st.status] || COLORS.faint;
      const vals = CF.liveValues(n, this.sim && this.sim.states[n.id]);
      const art = CF.D.models[n.part] || [];
      ctx.save(); ctx.translate(n.x, n.y);
      if (sel || st.status === "under") {
        rrect(ctx, 2, 0, W - 4, H, 12);
        if (sel) { ctx.fillStyle = "rgba(242,193,78,.07)"; ctx.fill(); }
        ctx.strokeStyle = sel ? COLORS.accent : COLORS.warn; ctx.lineWidth = 1.6;
        if (!sel) ctx.setLineDash([5, 4]);
        ctx.stroke(); ctx.setLineDash([]);
      }
      ctx.save();
      ctx.translate(M.ART_X, M.ART_Y); ctx.scale(M.ART_SCALE, M.ART_SCALE);
      if (st.status === "off" || st.status === "under") ctx.globalAlpha = 0.55;
      drawArt(ctx, art, st.status, vals, now);
      ctx.restore();
      if (art.some(i => i.t === "group" && i.spin) && CF.ON_STATES.includes(st.status)) this.spinning = true;
      ctx.font = font(9.5); ctx.fillStyle = COLORS.faint; ctx.textBaseline = "middle";
      [[d.inputs, false], [d.outputs, true]].forEach(([names, isOut]) => {
        if (names.length < 2) return;
        names.forEach((name, i) => {
          const y = modelPortY(i, names.length), short = CF.D.shortPorts[name] || name;
          ctx.textAlign = isOut ? "right" : "left";
          ctx.fillText(short, isOut ? W - 12 : 12, y);
        });
      });
      ctx.textAlign = "center";
      ctx.font = font(11.5, true); ctx.fillStyle = COLORS.text;
      ctx.fillText(ellipsize(ctx, CF.title(n), W - 8), W / 2, H - 26);
      ctx.font = font(10, st.status === "under");
      ctx.fillStyle = ["on", "open", "under", "charging"].includes(st.status) ? statusCol : COLORS.muted;
      ctx.fillText(ellipsize(ctx, st.text || "", W - 8), W / 2, H - 12);
      ctx.restore();
    }
    drawPorts(ctx, n) {
      const d = CF.def(n), st = this.nodeState(n);
      [[d.inputs, false, st.ins], [d.outputs, true, st.outs]].forEach(([names, isOut, vals]) => names.forEach((_, i) => {
        const [px, py] = this.portPos(n, i, isOut);
        ctx.beginPath(); ctx.arc(px, py, PORT_R, 0, Math.PI * 2);
        ctx.fillStyle = vals && vals[i] > 0 ? COLORS.wireOn : "#2b2f37"; ctx.fill();
        ctx.strokeStyle = "#5a616d"; ctx.lineWidth = 1.6; ctx.stroke();
      }));
    }
  }

  G.CircuitCanvas = CircuitCanvas;
  G.CFDrawArt = drawArt;
})(window);
