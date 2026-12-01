"""Replay 13 Nov 05:00 through 14 Nov 05:00 on the planner's own coefficients.

Heat is the metered pump curve at the logged setpoint offset and outdoor
temperature. Room coefficients are still the November fit with the pump
base removed from internal gain; the re-identification tightens the error.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.parameter_lifecycle import (
    estimated_params_snapshot,
    restore_estimated_parameters,
)

FIXTURES = Path(__file__).parent / "fixtures"
CONFIG = (
    Path(__file__).resolve().parents[1]
    / "heatingassistant"
    / "engine"
    / "data"
    / "living_room_estimated_params.json"
)
DAY = FIXTURES / "fixture_living_room_13nov_hourly.csv"
COPENHAGEN = ZoneInfo("Europe/Copenhagen")


def _load_day() -> dict[str, np.ndarray]:
    with DAY.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    index_key = list(rows[0].keys())[0]

    def column(name: str) -> np.ndarray:
        return np.array([float(row[name] or 0.0) for row in rows], dtype=float)

    hours = np.array(
        [
            datetime.fromisoformat(row[index_key]).astimezone(COPENHAGEN).hour
            for row in rows
        ],
        dtype=int,
    )
    return {
        "t_room": column("T_room"),
        "t_out": column("T_out"),
        "app_heat_w": column("app_heat_W"),
        "solar_w": column("app_solar_unscaled_W"),
        "hp_offset": column("hp_offset_K"),
        "hours": hours,
    }


def _planner_replay() -> tuple[np.ndarray, np.ndarray]:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    engine = ControlEngine(config)
    restore_estimated_parameters(
        engine.model,
        engine.heat_sources,
        estimated_params_snapshot(config),
    )
    day = _load_day()
    source = engine.heat_sources[0]
    heat = np.array(
        [
            source.smooth_thermal_power(
                source.fraction_from_setpoint_offset(float(offset)),
                float(outdoor),
            )
            for offset, outdoor in zip(day["hp_offset"], day["t_out"])
        ],
        dtype=float,
    )
    sde = engine._controller._control_system
    room = sde._room_list[0]
    n_rooms = int(sde._n_rooms)
    a_out = float(sde._G_d[0, 0])
    b_sol = float(sde._G_d[0, 1])
    inv_c = float(sde._inv_C_cap[0])
    internal = float(sde._model.rooms[room].internal_gain) * float(sde._G_d[0, 1 + n_rooms])
    temperatures = day["t_room"]
    predicted = [float(temperatures[0])]
    dt = 3600.0
    for k in range(len(temperatures) - 1):
        heat_rate = heat[k] * inv_c + b_sol * float(day["solar_w"][k]) + internal
        equilibrium = float(day["t_out"][k]) + heat_rate / a_out
        predicted.append(equilibrium + (predicted[-1] - equilibrium) * np.exp(-a_out * dt))
    return temperatures, np.asarray(predicted, dtype=float), day["hours"]


def test_planner_tracks_logged_day() -> None:
    measured, predicted, hours = _planner_replay()
    rmse = float(np.sqrt(np.mean((predicted - measured) ** 2)))
    night = (hours >= 23) | (hours <= 2)
    measured_rate = float(np.diff(measured)[night[:-1]].mean())
    modelled_rate = float(np.diff(predicted)[night[:-1]].mean())
    # Room coefficients are still the November fit (the 1550 W gain is gone and
    # the pump is the meter curve). The re-identification tightens this bound.
    assert rmse <= 5.0, f"24 h open-loop error {rmse:.2f} K > 5.0 K"
    assert abs(modelled_rate - measured_rate) <= 0.2, (
        f"night cooling rate off by {modelled_rate - measured_rate:.2f} K/h"
    )
