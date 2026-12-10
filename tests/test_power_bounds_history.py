"""Historical reachable power bounds on the forecast payload.

Display only. The array is absent until the payload builder fills it from
the outdoor-temperature history and the same capacity functions the
forecast uses.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from collections import deque
from pathlib import Path
import time

from heatingassistant.app.forecast_payload import build_app_forecast_payload
from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.mqtt.bridge import InMemoryMqttBus

pytestmark = pytest.mark.unit

_NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
_OUTDOOR = [
    {"time": "2026-12-08T10:00:00+00:00", "outdoor_temp": -5.0},
    {"time": "2026-12-08T11:00:00+00:00", "outdoor_temp": 7.0},
]


def _engine() -> ControlEngine:
    return ControlEngine(
        {
            "rooms": [
                {"name": "Living Room", "setpoint": 21.0},
                {"name": "Office", "setpoint": 21.0},
            ],
            "heat_sources": [
                {
                    "name": "Living Room Heater",
                    "type": "heat_pump",
                    "room": "Living Room",
                    "max_power": 2340.4,
                    "cop_rated": 5.859,
                    "cop_temp_ref": 7.0,
                    "min_load_fraction": 0.7201,
                    "elec_temp_coeff": 0.08079,
                    "cooling_cop": 2.9,
                    "hvac_mode": "heat_cool",
                },
                {
                    "name": "Office Panel",
                    "type": "electric_heater",
                    "room": "Office",
                    "max_power": 1300.0,
                    "efficiency": 1.0,
                },
            ],
        }
    )


def _payload(engine: ControlEngine, **extra):
    return build_app_forecast_payload(
        rooms=[
            {"name": "Living Room", "setpoint": 21.0, "comfort_offset": 1.0},
            {"name": "Office", "setpoint": 21.0, "comfort_offset": 1.0},
        ],
        room_temperatures={"Living Room": 22.0, "Office": 21.0},
        outdoor_temp=7.0,
        energy_price=0.2,
        snapshot={"dt": 900.0, "predictions": [], "outdoor_forecast": []},
        now=_NOW,
        room_capacity=engine.room_heating_capacity,
        room_cooling_capacity=engine.room_cooling_capacity,
        outdoor_history=list(_OUTDOOR),
        **extra,
    )


def test_power_bounds_history_follows_outdoor_and_capacity() -> None:
    engine = _engine()
    payload = _payload(engine)
    living = payload["rooms"]["living_room"]["power_bounds_history"]
    office = payload["rooms"]["office"]["power_bounds_history"]

    assert [row["time"] for row in living] == [row["time"] for row in _OUTDOOR]
    heats = [row["max_heating_power_W"] for row in living]
    assert heats[0] != heats[1]
    for sample, row in zip(_OUTDOOR, living):
        outdoor = float(sample["outdoor_temp"])
        assert row["max_heating_power_W"] == engine.room_heating_capacity(
            "Living Room", outdoor
        )
        assert row["max_cooling_power_W"] == engine.room_cooling_capacity(
            "Living Room", outdoor
        )
        assert row["max_cooling_power_W"] > 0.0
        assert "datasheet_max_heating_power_W" not in row
        assert "datasheet_max_cooling_power_W" not in row

    for sample, row in zip(_OUTDOOR, office):
        outdoor = float(sample["outdoor_temp"])
        assert row["max_heating_power_W"] == engine.room_heating_capacity("Office", outdoor)
        assert row["max_cooling_power_W"] == 0.0


def test_forecast_fields_unchanged_without_datasheet_reference() -> None:
    engine = _engine()
    bare = build_app_forecast_payload(
        rooms=[{"name": "Living Room", "setpoint": 21.0}],
        room_temperatures={"Living Room": 22.0},
        outdoor_temp=2.0,
        energy_price=None,
        snapshot={
            "dt": 900.0,
            "predictions": [{"Living Room": 22.1}],
            "outdoor_forecast": [2.0],
            "power_trace": [
                {
                    "Living Room": {
                        "delivered_thermal_power_W": 100.0,
                        "max_heating_power_W": 2800.0,
                        "max_cooling_power_W": 1100.0,
                        "electrical_power_W": 400.0,
                        "cop": 2.5,
                    }
                }
            ],
        },
        now=_NOW,
        room_capacity=engine.room_heating_capacity,
    )
    assert "power_bounds_history" not in bare["rooms"]["living_room"]
    step = bare["rooms"]["living_room"]["forecast"][1]
    assert step["max_heating_power_W"] == 2800.0
    assert step["max_cooling_power_W"] == 1100.0
    assert step["cop"] == 2.5
    assert "datasheet_max_heating_power_W" not in step


def test_optional_datasheet_fields_join_history_and_forecast() -> None:
    """The reachable keys stay. Datasheet references are optional additions."""

    engine = _engine()

    def datasheet(room: str, outdoor: float) -> dict[str, float] | None:
        if room != "Living Room":
            return None
        return {
            "datasheet_max_heating_power_W": 6300.0,
            "datasheet_max_cooling_power_W": 3500.0,
        }

    payload = _payload(engine, room_datasheet_bounds=datasheet)
    history = payload["rooms"]["living_room"]["power_bounds_history"][0]
    assert history["max_heating_power_W"] == engine.room_heating_capacity(
        "Living Room", -5.0
    )
    assert history["datasheet_max_heating_power_W"] == 6300.0
    assert history["datasheet_max_cooling_power_W"] == 3500.0
    bridge = payload["rooms"]["living_room"]["forecast"][0]
    assert bridge["heating_capacity"] == engine.room_heating_capacity("Living Room", 7.0)
    assert bridge["datasheet_max_heating_power_W"] == 6300.0
    assert bridge["datasheet_max_cooling_power_W"] == 3500.0
    assert "datasheet_max_heating_power_W" not in payload["rooms"]["office"]["forecast"][0]


def test_runtime_reads_stored_outdoor_plot_history(tmp_path: Path) -> None:
    runtime = HeatingRuntime(
        tmp_path,
        bus=InMemoryMqttBus(),
        options={
            "instance_id": "haos",
            "plot_history_hours": 12,
            "rooms": [{"name": "Office", "setpoint": 21.0}],
            "heat_sources": [
                {
                    "name": "Office Panel",
                    "type": "electric_heater",
                    "room": "Office",
                    "max_power": 1300.0,
                }
            ],
        },
    )
    now = time.time()
    runtime._history["sensor.heating_assistant_outdoor_temperature_measured"] = deque(
        [
            {"s": "0.0", "lu": now - 7200.0},
            {"s": "5.0", "lu": now - 3600.0},
        ]
    )
    payload = runtime.forecasts()
    history = payload["rooms"]["office"]["power_bounds_history"]
    assert len(history) == 2
    assert history[0]["max_heating_power_W"] == 1300.0
    assert history[0]["max_cooling_power_W"] == 0.0
    assert history[1]["max_heating_power_W"] == 1300.0
    assert "datasheet_max_heating_power_W" not in history[0]
