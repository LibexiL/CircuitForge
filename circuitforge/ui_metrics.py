"""Sizes of a part on the canvas, shared by the layout code and the UI (no Qt needed)."""

from __future__ import annotations

NODE_WIDTH = 210
HEADER = 28
ROW = 22
FOOTER = 26


def rows(defn) -> int:
    return max(len(defn.inputs), len(defn.outputs), 1)


def node_height(defn) -> float:
    return HEADER + rows(defn) * ROW + FOOTER


def port_y(index: int) -> float:
    return HEADER + index * ROW + ROW / 2
