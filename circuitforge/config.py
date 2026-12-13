"""Where CircuitForge keeps settings and the user's own builds."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def data_dir() -> Path:
    if os.environ.get("CIRCUITFORGE_HOME"):
        base = Path(os.environ["CIRCUITFORGE_HOME"])
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "CircuitForge"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "circuitforge"
    base.mkdir(parents=True, exist_ok=True)
    return base


def builds_dir() -> Path:
    """Default folder for saved builds: Documents\\CircuitForge."""
    if os.environ.get("CIRCUITFORGE_HOME"):
        folder = Path(os.environ["CIRCUITFORGE_HOME"]) / "builds"
    else:
        docs = Path.home() / "Documents"
        folder = (docs if docs.is_dir() else Path.home()) / "CircuitForge"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


class Settings:
    def __init__(self):
        self.path = data_dir() / "settings.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value) -> None:
        self.data[key] = value
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except OSError:
            pass
