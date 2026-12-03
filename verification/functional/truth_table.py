"""Catalog and measurement names shared by the TT generator and comparator."""

from __future__ import annotations

import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[2] / "design" / "cells.json"


def cells() -> list[dict]:
    return json.loads(CATALOG.read_text())["cells"]


def meas_name(cell: str, out: str, k: int) -> str:
    return f"v_{cell}_{out}_{k}".lower()
