"""Held-out living-room replay on the metered heat-pump input.

Train was 8–24 Nov 2026. These windows are 25 Nov–1 Dec, open-loop, starting
every hour, skipping any window that contains an open window. The bars are
set so the November model (1550 W internal gain and power_scale 0.15) fails
and the re-identified model passes.
"""

from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.heat_sources.heat_pump import HeatPump

FIXTURE = Path(__file__).parent / "fixtures" / "living_room_15min_2026-11-08.csv"
CONFIG = (
    Path(__file__).resolve().parents[1]
    / "heatingassistant"
    / "engine"
    / "data"
    / "living_room_estimated_params.json"
)
HOLD_START = datetime(2026, 11, 25, tzinfo=timezone.utc).date()
HOLD_END = datetime(2026, 12, 1, tzinfo=timezone.utc).date()
DT_S = 900.0


def _load() -> dict[str, np.ndarray]:
    ts: list[float] = []
    columns: dict[str, list[float]] = {name: [] for name in ("T", "u", "T_out", "sol", "win")}
    with FIXTURE.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ts.append(float(row["ts"]))
            for name in columns:
                columns[name].append(float(row[name]))
    days = np.array([datetime.fromtimestamp(stamp, timezone.utc).date() for stamp in ts])
    return {
        "days": days,
        "T": np.asarray(columns["T"]),
        "u": np.asarray(columns["u"]),
        "T_out": np.asarray(columns["T_out"]),
        "sol": np.asarray(columns["sol"]),
        "win": np.asarray(columns["win"]),
    }


def _score(
    day: dict[str, np.ndarray],
    heat: np.ndarray,
    *,
    capacity: float,
    ua: float,
    internal_gain: float,
    solar_scale: float,
    horizon: int,
) -> dict[str, float]:
    decay = math.exp(-ua / capacity * DT_S)
    errors = []
    n = len(day["T"])
    for start in range(0, n - horizon, 4):
        segment = slice(start, start + horizon)
        if not np.all((day["days"][segment] >= HOLD_START) & (day["days"][segment] <= HOLD_END)):
            continue
        if float(np.max(day["win"][segment])) > 0.0:
            continue
        predicted = np.empty(horizon)
        predicted[0] = float(day["T"][start])
        for step in range(horizon - 1):
            equilibrium = float(day["T_out"][start + step]) + (
                float(heat[start + step])
                + internal_gain
                + solar_scale * float(day["sol"][start + step])
            ) / ua
            predicted[step + 1] = equilibrium + (predicted[step] - equilibrium) * decay
        errors.append(predicted - day["T"][segment])
    stacked = np.asarray(errors)
    return {
        "n": float(len(stacked)),
        "rmse": float(np.sqrt(np.mean(stacked**2))),
        "bias": float(stacked[:, -1].mean()),
    }


def _assert_passes(scores: dict[int, dict[str, float]]) -> None:
    assert scores[16]["n"] > 50
    assert scores[16]["rmse"] < 0.50
    assert scores[48]["rmse"] < 0.80
    assert scores[96]["rmse"] < 0.90
    assert abs(scores[96]["bias"]) < 1.0


def test_metered_room_passes_the_holdout() -> None:
    day = _load()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    engine = ControlEngine(config)
    source = engine.heat_sources[0]
    room = engine.model.rooms["Living Room"]
    heat = np.array(
        [
            source.smooth_thermal_power(float(command), float(outdoor))
            for command, outdoor in zip(day["u"], day["T_out"])
        ]
    )
    scores = {
        horizon: _score(
            day,
            heat,
            capacity=float(room.thermal_mass),
            ua=1.0 / float(room.r_external),
            internal_gain=float(room.internal_gain),
            solar_scale=float(room.solar_scale),
            horizon=horizon,
        )
        for horizon in (16, 48, 96)
    }
    _assert_passes(scores)


def test_scaled_november_model_fails_the_holdout() -> None:
    """The shipped bars reject the 1550 W + power_scale 0.15 model."""

    day = _load()
    pump = HeatPump(
        "Heat pump",
        "Living Room",
        max_power=6760.0,
        cop_rated=5.2,
        cop_temp_ref=7.0,
        hvac_mode="heat",
        power_scale=0.15,
    )
    heat = np.array(
        [
            pump.smooth_thermal_power(float(command), float(outdoor))
            for command, outdoor in zip(day["u"], day["T_out"])
        ]
    )
    scores = {
        horizon: _score(
            day,
            heat,
            capacity=13_293_529.957768452,
            ua=1.0 / 0.009081036045610804,
            internal_gain=1550.0,
            solar_scale=0.17921358484884725,
            horizon=horizon,
        )
        for horizon in (16, 48, 96)
    }
    assert scores[96]["rmse"] > 0.90
    assert abs(scores[96]["bias"]) > 1.0
    with pytest.raises(AssertionError):
        _assert_passes(scores)
