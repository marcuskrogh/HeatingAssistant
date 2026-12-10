"""Constraint limits on the room and Tuning plots are shaded, never stroked."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_ROOT = Path(__file__).resolve().parents[1]


def test_power_and_comfort_limits_are_shade_only() -> None:
    harness = _ROOT / "tests" / "panel_heat_pump_power.harness.mjs"
    result = subprocess.run(
        ["node", str(harness)],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
