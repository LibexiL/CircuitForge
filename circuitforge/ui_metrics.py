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

# ---- model view: the part's picture with its slots on either side
MODEL_W = 170
MODEL_H = 116
ART_X, ART_Y, ART_SCALE = 40, 4, 0.9   # the 100 x 80 drawing box, scaled to 90 x 72
PORT_GAP = 18


def model_port_y(index: int, count: int) -> float:
    center = ART_Y + 40 * ART_SCALE
    return center - (count - 1) * PORT_GAP / 2 + index * PORT_GAP


def layout_height(defn) -> float:
    """Room a part needs in either view, so tidy-up works for both."""
    return max(node_height(defn), MODEL_H)
