"""Replay 13 Nov 05:00 through 14 Nov 05:00 on the planner's own coefficients.

Uses the proposed datasheet set (``LIVING_DATASHEET_ROOM`` with
``LIVING_HEAT_PUMP_DATASHEET``, room_fits.py). Inputs are the fixture
``fixture_living_room_13nov_meter_hourly.csv``: measured room, Erik's Room and
outdoor temperature, the metered heat-pump electricity (hourly) and the solar
gain recomputed at the house's latitude and longitude (the logged solar of
that day was computed at 0/0). The heat is the metered electricity through
the pump's own datasheet COP, so the test checks the room set and the COP
model together.

The earlier version replayed the packaged November set (fitted with a 0.15
heater scale) on the unscaled pump and was a strict expected failure.
"""

from __future__ import annotations

import csv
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
from heatingassistant.engine.room_fits import (
    ERIK_LIVING_LINK_R,
    LIVING_DATASHEET_ROOM,
    LIVING_HEAT_PUMP_DATASHEET,
)

FIXTURES = Path(__file__).parent / "fixtures"
DAY = FIXTURES / "fixture_living_room_13nov_meter_hourly.csv"
COPENHAGEN = ZoneInfo("Europe/Copenhagen")
SOURCE = "Living Room Heater"


def _config() -> dict:
    room = {k: v for k, v in LIVING_DATASHEET_ROOM.items() if k != "source"}
    return {
        "nmpc_period": 900,
        "nmpc_fast_substeps": 1,
        "nmpc_horizon_h": 0.25,
        "rooms": [{"name": "Living Room", "thermal_mass": 9.0e6, "r_external": 0.05,
                   "setpoint": 21.0}],
        "heat_sources": [dict(LIVING_HEAT_PUMP_DATASHEET, name=SOURCE, type="heat_pump",
                              room="Living Room", hvac_mode="heat_cool", cooling_cop=2.9)],
        "estimated_params": {
            "active": {
                "rooms": {"Living Room": dict(room, is_estimated=True,
                                              estimated_at="2026-12-05T00:00:00+00:00",
                                              estimation_source="datasheet-refit-2026-12-05")},
                "sources": {SOURCE: {}},
                "estimated_at": "2026-12-05T00:00:00+00:00",
                "source": "datasheet-refit-2026-12-05",
            },
            "history": [],
        },
    }


def _load_day() -> dict[str, np.ndarray]:
    with DAY.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    def column(name: str) -> np.ndarray:
        return np.array([float(row[name] or 0.0) for row in rows], dtype=float)

    hours = np.array(
        [datetime.fromisoformat(row["t"]).astimezone(COPENHAGEN).hour for row in rows],
        dtype=int,
    )
    return {
        "t_room": column("T_room"),
        "t_out": column("T_out"),
        "t_erik": column("T_erik"),
        "p_el_w": column("P_el_W"),
        "solar_w": column("solar_W"),
        "hours": hours,
    }


def _planner():
    config = _config()
    engine = ControlEngine(config)
    restore_estimated_parameters(
        engine.model, engine.heat_sources, estimated_params_snapshot(config),
    )
    sde = engine._controller._control_system
    room = sde._room_list[0]
    n_rooms = int(sde._n_rooms)
    coefficients = {
        "a_out": float(sde._G_d[0, 0]),
        "b_sol": float(sde._G_d[0, 1]),
        "inv_c": float(sde._inv_C_cap[0]),
        "q_internal": float(sde._G_d[0, 1 + n_rooms])
        * float(sde._model.rooms[room].internal_gain),
    }
    return engine.heat_sources[0], coefficients


def _replay(day, pump, c, dt: float = 3600.0) -> np.ndarray:
    a_link = c["inv_c"] / ERIK_LIVING_LINK_R
    a_total = c["a_out"] + a_link
    predicted = [float(day["t_room"][0])]
    for k in range(len(day["t_room"]) - 1):
        t_out = float(day["t_out"][k])
        heat = pump._ds.heat_from_p(float(day["p_el_w"][k]), t_out)
        rate = (
            heat * c["inv_c"]
            + c["b_sol"] * float(day["solar_w"][k])
            + c["q_internal"]
            + c["a_out"] * t_out
            + a_link * float(day["t_erik"][k])
        )
        equilibrium = rate / a_total
        predicted.append(equilibrium + (predicted[-1] - equilibrium) * np.exp(-a_total * dt))
    return np.asarray(predicted, dtype=float)


def test_planner_uses_the_proposed_set() -> None:
    pump, c = _planner()
    assert pump.uses_datasheet
    # The unit is rated 6.3 kW at 7 C (datasheet), but the setpoint-offset actuation
    # reaches 0.233 of its maximum electrical power at 7 C: about 2.2 kW of heat.
    assert pump._ds.q_max(7.0) == 6300.0
    assert 2000.0 < pump.heating_capacity(7.0) < 2500.0
    assert pump.measured_actuation
    assert np.isclose(1.0 / c["inv_c"], LIVING_DATASHEET_ROOM["thermal_mass"])
    assert np.isclose(c["a_out"] / c["inv_c"], 126.8, rtol=1e-6)
    assert np.isclose(c["b_sol"] / c["inv_c"], 1.0)
    assert np.isclose(c["q_internal"] / c["inv_c"], 600.0)


def _replay_errors() -> tuple[float, float, float]:
    day = _load_day()
    pump, c = _planner()
    predicted = _replay(day, pump, c)
    measured = day["t_room"]
    rmse = float(np.sqrt(np.mean((predicted - measured) ** 2)))
    night = (day["hours"] >= 23) | (day["hours"] <= 2)
    measured_rate = float(np.diff(measured)[night[:-1]].mean())
    modelled_rate = float(np.diff(predicted)[night[:-1]].mean())
    return rmse, measured_rate, modelled_rate


def test_planner_tracks_logged_day() -> None:
    rmse, _, _ = _replay_errors()
    # 0.72 K with the proposed set; 1.0 K is the acceptance limit.
    assert rmse <= 1.0, f"24 h open-loop error {rmse:.2f} K > 1.0 K"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "One-node limit: at 22:00 night mode drops the air 1 K within an hour and "
        "the room then holds flat on 200-300 W of metered electricity. A single "
        "capacity cannot do both, so the replay cools 0.14 K/h over the night "
        "against 0.00 K/h measured. No one-node set tried passes (0.12-0.17 K/h); "
        "an air node plus a mass node is the fix."
    ),
)
def test_planner_night_cooling_rate() -> None:
    _, measured_rate, modelled_rate = _replay_errors()
    assert abs(modelled_rate - measured_rate) <= 0.1, (
        f"night cooling rate off by {modelled_rate - measured_rate:.2f} K/h"
    )
