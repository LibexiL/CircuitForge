"""A circuit: placed parts (nodes) and the wires between their slots."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import components as C

FORMAT = "circuitforge"
FORMAT_VERSION = 1
FILE_SUFFIX = ".cfb"


class CircuitError(ValueError):
    pass


@dataclass
class Node:
    id: str
    part: str
    x: float = 0.0
    y: float = 0.0
    label: str = ""
    params: dict = field(default_factory=dict)

    @property
    def defn(self) -> C.Part:
        return C.get(self.part)

    @property
    def title(self) -> str:
        return self.label or self.defn.name

    def param(self, key: str):
        if key in self.params:
            return self.params[key]
        for p in self.defn.params:
            if p.key == key:
                return p.default
        raise KeyError(key)


@dataclass
class Wire:
    id: str
    src: str
    src_port: int
    dst: str
    dst_port: int


@dataclass
class Circuit:
    name: str = "Untitled build"
    description: str = ""
    nodes: dict[str, Node] = field(default_factory=dict)
    wires: dict[str, Wire] = field(default_factory=dict)
    _next: int = 1

    # ---------- ids ----------
    def _new_id(self, prefix: str) -> str:
        while True:
            ident = f"{prefix}{self._next}"
            self._next += 1
            if ident not in self.nodes and ident not in self.wires:
                return ident

    # ---------- nodes ----------
    def add(self, part: str, x: float = 0.0, y: float = 0.0, label: str = "", params: dict | None = None,
            node_id: str | None = None) -> Node:
        defn = C.get(part)
        merged = C.default_params(defn)
        merged.update(params or {})
        node = Node(node_id or self._new_id("n"), part, float(x), float(y), label, merged)
        if node.id in self.nodes:
            raise CircuitError(f"Duplicate node id {node.id}")
        self.nodes[node.id] = node
        return node

    def remove(self, node_id: str) -> None:
        self.nodes.pop(node_id, None)
        for wid in [w.id for w in self.wires.values() if node_id in (w.src, w.dst)]:
            del self.wires[wid]

    def default_label(self, part: str) -> str:
        """'Auto Turret 2' style labels so similar parts are easy to tell apart."""
        name = C.get(part).name
        taken = {n.title for n in self.nodes.values()}
        if name not in taken:
            return ""
        i = 2
        while f"{name} {i}" in taken:
            i += 1
        return f"{name} {i}"

    # ---------- wires ----------
    def wire_into(self, node_id: str, port: int) -> Wire | None:
        for w in self.wires.values():
            if w.dst == node_id and w.dst_port == port:
                return w
        return None

    def wire_from(self, node_id: str, port: int) -> Wire | None:
        for w in self.wires.values():
            if w.src == node_id and w.src_port == port:
                return w
        return None

    def can_connect(self, src: str, src_port: int, dst: str, dst_port: int) -> str | None:
        """None if the wire is allowed, otherwise the reason it isn't."""
        if src not in self.nodes or dst not in self.nodes:
            return "That part no longer exists."
        if src == dst:
            return "A part can't be wired to itself."
        s, d = self.nodes[src].defn, self.nodes[dst].defn
        if not 0 <= src_port < len(s.outputs) or not 0 <= dst_port < len(d.inputs):
            return "That slot doesn't exist."
        if self.wire_from(src, src_port):
            return f"{s.outputs[src_port]} already has a wire. Each slot takes one wire: use a Splitter or Branch."
        if self.wire_into(dst, dst_port):
            return f"{d.inputs[dst_port]} already has a wire. Each slot takes one wire: use a Root Combiner or OR Switch."
        return None

    def connect(self, src: str, src_port: int | str, dst: str, dst_port: int | str, wire_id: str | None = None) -> Wire:
        sp = self._port_index(src, src_port, outputs=True)
        dp = self._port_index(dst, dst_port, outputs=False)
        reason = self.can_connect(src, sp, dst, dp)
        if reason:
            raise CircuitError(reason)
        wire = Wire(wire_id or self._new_id("w"), src, sp, dst, dp)
        self.wires[wire.id] = wire
        return wire

    def disconnect(self, wire_id: str) -> None:
        self.wires.pop(wire_id, None)

    def _port_index(self, node_id: str, port: int | str, outputs: bool) -> int:
        if isinstance(port, int):
            return port
        if node_id not in self.nodes:
            raise CircuitError(f"No part {node_id}")
        names = self.nodes[node_id].defn.outputs if outputs else self.nodes[node_id].defn.inputs
        try:
            return names.index(port)
        except ValueError as exc:
            raise CircuitError(f"{self.nodes[node_id].defn.name} has no slot '{port}'") from exc

    # ---------- queries ----------
    def find(self, title: str) -> Node:
        for n in self.nodes.values():
            if n.title == title:
                return n
        raise KeyError(title)

    def part_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for n in self.nodes.values():
            counts[n.part] = counts.get(n.part, 0) + 1
        return counts

    # ---------- layout ----------
    def auto_layout(self, col_gap: float = 250.0, row_gap: float = 30.0, skip: set[str] | frozenset = frozenset()) -> None:
        """Arrange parts left to right by how far they are from a power source."""
        from .ui_metrics import layout_height as node_height

        # Ignore wires that loop back (feedback), then place each part one column right of its furthest feeder.
        outgoing: dict[str, list[str]] = {nid: [] for nid in self.nodes}
        incoming: dict[str, int] = {nid: 0 for nid in self.nodes}
        for w in self.wires.values():
            if w.id in skip:
                continue
            if w.src in outgoing and w.dst in incoming:
                outgoing[w.src].append(w.dst)
                incoming[w.dst] += 1
        back: set[tuple[str, str]] = set()
        state: dict[str, int] = {}

        def visit(start: str) -> None:
            stack = [(start, iter(outgoing[start]))]
            state[start] = 1
            while stack:
                nid, it = stack[-1]
                nxt = next(it, None)
                if nxt is None:
                    state[nid] = 2
                    stack.pop()
                elif state.get(nxt) == 1:
                    back.add((nid, nxt))
                elif nxt not in state:
                    state[nxt] = 1
                    stack.append((nxt, iter(outgoing[nxt])))

        for nid in [n for n in self.nodes if incoming[n] == 0] + list(self.nodes):
            if nid not in state:
                visit(nid)
        depth: dict[str, int] = {nid: 0 for nid in self.nodes}
        for _ in range(len(self.nodes) + 1):
            changed = False
            for w in self.wires.values():
                if w.id in skip or (w.src, w.dst) in back or w.src not in depth or w.dst not in depth:
                    continue
                if depth[w.dst] < depth[w.src] + 1:
                    depth[w.dst] = depth[w.src] + 1
                    changed = True
            if not changed:
                break
        cols: dict[int, list[str]] = {}
        for nid in self.nodes:  # keeps insertion order within a column
            cols.setdefault(depth[nid], []).append(nid)
        for col, ids in cols.items():
            # order by the average row of the parts feeding them, to reduce crossings
            if col > 0:
                def key(nid: str) -> float:
                    ys = [self.nodes[w.src].y for w in self.wires.values() if w.dst == nid]
                    return sum(ys) / len(ys) if ys else 1e9
                ids.sort(key=key)
            y = 0.0
            for nid in ids:
                n = self.nodes[nid]
                n.x, n.y = col * col_gap, y
                y += node_height(n.defn) + row_gap

    # ---------- files ----------
    def to_dict(self) -> dict:
        return {
            "format": FORMAT,
            "version": FORMAT_VERSION,
            "name": self.name,
            "description": self.description,
            "nodes": [
                {"id": n.id, "part": n.part, "x": round(n.x, 1), "y": round(n.y, 1), "label": n.label, "params": n.params}
                for n in self.nodes.values()
            ],
            "wires": [
                {"id": w.id,
                 "from": [w.src, self.nodes[w.src].defn.outputs[w.src_port]],
                 "to": [w.dst, self.nodes[w.dst].defn.inputs[w.dst_port]]}
                for w in self.wires.values()
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Circuit":
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise CircuitError("This isn't a CircuitForge build file.")
        if int(data.get("version", 1)) > FORMAT_VERSION:
            raise CircuitError("This build was saved by a newer CircuitForge. Update the app to open it.")
        c = cls(name=str(data.get("name") or "Untitled build"), description=str(data.get("description") or ""))
        for nd in data.get("nodes", []):
            if nd.get("part") not in C.BY_ID:
                raise CircuitError(f"Unknown part '{nd.get('part')}' in the file.")
            c.add(nd["part"], nd.get("x", 0), nd.get("y", 0), nd.get("label", ""), nd.get("params") or {}, node_id=str(nd["id"]))
        for wd in data.get("wires", []):
            (src, sp), (dst, dp) = wd["from"], wd["to"]
            src, dst = str(src), str(dst)
            if isinstance(sp, str) and src in c.nodes:
                sp = C.PORT_ALIASES.get(c.nodes[src].part, {}).get(sp, sp)
            if isinstance(dp, str) and dst in c.nodes:
                dp = C.PORT_ALIASES.get(c.nodes[dst].part, {}).get(dp, dp)
            c.connect(src, sp, dst, dp, wire_id=str(wd.get("id")) if wd.get("id") else None)
        return c

    def copy(self) -> "Circuit":
        return copy.deepcopy(self)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Circuit":
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CircuitError(f"The file is damaged ({exc.msg}).") from exc
        return cls.from_dict(data)
