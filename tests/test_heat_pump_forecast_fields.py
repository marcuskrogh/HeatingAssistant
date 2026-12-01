"""Forecast steps carry the heat pump's outdoor-dependent power trace.

The NMPC decision stays an activation. Each step's heating and cooling
limits are the metered curve at that step's outdoor temperature.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest

from heatingassistant.app.forecast_payload import build_app_forecast_payload
from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine.heat_sources.metered_curve import (
    curve_to_mapping,
    living_room_metered_curve,
)
from heatingassistant.mqtt.bridge import InMemoryMqttBus
from heatingassistant.mqtt.topics import MqttTagPayload


def test_payload_keeps_old_fields_and_adds_the_trace() -> None:
    now = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    payload = build_app_forecast_payload(
        rooms=[{"name": "Living Room", "setpoint": 21.0}],
        room_temperatures={"Living Room": 20.0},
        outdoor_temp=2.0,
        energy_price=0.4,
        snapshot={
            "dt": 900.0,
            "predictions": [{"Living Room": 20.2}, {"Living Room": 20.4}],
            "heating_schedule": [
                {"Living Room": 2100.0},
                {"Living Room": 1800.0},
            ],
            "outdoor_forecast": [0.0, 6.0],
            "power_trace": [
                {
                    "Living Room": {
                        "delivered_thermal_power_W": 2100.0,
                        "max_heating_power_W": 2809.8,
                        "max_cooling_power_W": 1648.7,
                        "electrical_power_W": 659.6,
                        "cop": 3.184,
                    }
                },
                {
                    "Living Room": {
                        "delivered_thermal_power_W": 1800.0,
                        "max_heating_power_W": 2158.8,
                        "max_cooling_power_W": 1236.0,
                        "electrical_power_W": 425.4,
                        "cop": 4.231,
                    }
                },
            ],
        },
        room_power_meta={
            "Living Room": {
                "max_power": 9000.0,
                "current_rated_max_power": 2500.0,
                "current_max_power": 2500.0,
                "max_cooling_power": 1400.0,
            }
        },
        now=now,
    )
    room = payload["rooms"]["living_room"]
    assert room["max_power"] == pytest.approx(9000.0)
    first = room["forecast"][0]
    second = room["forecast"][2]
    assert first["heating_power"] == pytest.approx(2100.0)
    assert first["heating_capacity"] == pytest.approx(2809.8)
    assert first["delivered_thermal_power_W"] == pytest.approx(2100.0)
    assert first["max_heating_power_W"] == pytest.approx(2809.8)
    assert first["max_cooling_power_W"] == pytest.approx(1648.7)
    assert first["electrical_power_W"] == pytest.approx(659.6)
    assert first["cop"] == pytest.approx(3.184)
    assert second["heating_power"] == pytest.approx(1800.0)
    assert second["heating_capacity"] == pytest.approx(2158.8)
    assert second["max_heating_power_W"] < first["max_heating_power_W"]
    assert second["cop"] == pytest.approx(4.231)


def _runtime(tmp_path: Path) -> HeatingRuntime:
    curve = curve_to_mapping(living_room_metered_curve())
    return HeatingRuntime(
        tmp_path,
        bus=InMemoryMqttBus(),
        options={
            "instance_id": "haos",
            "system_enabled": False,
            "mpc_mode": "nmpc",
            "update_interval": 900,
            "nmpc_period": 900,
            "nmpc_horizon_h": 1.0,
            "nmpc_fast_substeps": 1,
            "price_entity": "sensor.energy_price",
            "outdoor_temp_entity": "sensor.outdoor_temperature",
            "rooms": [
                {
                    "name": "Living Room",
                    "setpoint": 21.0,
                    "temp_tags": ["living_temp"],
                }
            ],
            "heat_sources": [
                {
                    "name": "pump",
                    "type": "heat_pump",
                    "room": "Living Room",
                    "max_power": 9000.0,
                    "hvac_mode": "heat_cool",
                    "output_tag": "pump_heat",
                    "metered_curve": curve,
                }
            ],
        },
    )


def test_nmpc_trace_uses_the_metered_curve(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    stamp = 1_700_000_000.0

    async def _run() -> None:
        await runtime._handle_tag_message(
            "heatingassistant/haos/tag/living_temp/in",
            MqttTagPayload(value=16.0, ts=stamp).encode(),
            qos=0,
            retain=False,
            now=stamp,
        )
        await runtime._handle_tag_message(
            "heatingassistant/haos/tag/outdoor_temp/in",
            MqttTagPayload(value=-2.0, ts=stamp).encode(),
            qos=0,
            retain=False,
            now=stamp,
        )
        await runtime._handle_tag_message(
            "heatingassistant/haos/tag/energy_price/in",
            MqttTagPayload(value=0.4, ts=stamp).encode(),
            qos=0,
            retain=False,
            now=stamp,
        )
        await runtime.run_control_tick(now=stamp)
        thread = getattr(runtime, "_nmpc_thread", None)
        if thread is not None:
            thread.join(timeout=60)
            assert not thread.is_alive()

    asyncio.run(_run())
    controller = runtime.control_engine._controller
    assert controller is not None
    trace = controller.power_trace
    assert trace
    curve = living_room_metered_curve()
    step = trace[0]["Living Room"]
    outdoor = float(controller.outdoor_forecast[0])
    assert step["max_heating_power_W"] == pytest.approx(
        curve.max_heating_power(outdoor), abs=0.2
    )
    assert step["max_cooling_power_W"] == pytest.approx(
        curve.max_cooling_power(outdoor), abs=0.2
    )
    assert step["max_heating_power_W"] > curve.max_heating_power(outdoor + 5.0)
    assert step["electrical_power_W"] > 0.0
    assert step["cop"] is not None and step["cop"] > 1.0
    payload = runtime.forecasts()
    forecast = payload["rooms"]["living_room"]["forecast"]
    assert forecast[0]["heating_capacity"] == pytest.approx(step["max_heating_power_W"])
    assert forecast[0]["delivered_thermal_power_W"] == pytest.approx(
        step["delivered_thermal_power_W"]
    )
    assert "heating_power" in forecast[0]
