"""Schema-3 control log: tick telemetry, plan forecasts, and schema-2 reads."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from heatingassistant.app.control_log import ControlLogStore, export_schema, parse_export_query
from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine import const
from heatingassistant.mqtt.bridge import InMemoryMqttBus
from tests.test_app_http import app_server

pytestmark = pytest.mark.unit

_STAMP = datetime(2026, 12, 17, 12, tzinfo=timezone.utc).timestamp()


def _runtime(tmp_path: Path, **extra: object) -> HeatingRuntime:
    options = {
        "instance_id": "house",
        "system_enabled": True,
        "weather_entity": "weather.home",
        "rooms": [
            {
                "name": "Living Room",
                "setpoint": 21.0,
                "temp_tags": ["living_temp"],
            }
        ],
        "heat_sources": [
            {
                "name": "Living HP",
                "type": "heat_pump",
                "room": "Living Room",
                "max_power": 2500.0,
                "heater_entity": "climate.living_hp",
                "output_tag": "living_hp_heat",
            }
        ],
        "bindings": [
            {"tag": "living_temp", "entity_id": "sensor.living", "direction": "in"},
        ],
    }
    options.update(extra)
    return HeatingRuntime(tmp_path, bus=InMemoryMqttBus(), options=options)


def test_schema_constant_is_three() -> None:
    assert const.CONTROL_LOG_SCHEMA == 3
    schema = export_schema(
        rooms=[("living_room", "Living Room")],
        sources=[("living_hp", "Living HP")],
    )
    assert schema["schema"] == 3
    tick_names = {column["name"] for column in schema["kinds"]["tick"]["columns"]}
    assert {"d_wind_mps", "control_source", "hp_target_readback", "fan_mode"} <= tick_names
    plan_names = {column["name"] for column in schema["kinds"]["plan"]["columns"]}
    assert {"duration_s", "timed_out", "forecasts"} <= plan_names
    headers = schema["kinds"]["tick"]["csv_headers"]
    assert "d_wind_mps" in headers
    assert "control_source" in headers
    assert "living_hp_fan_mode" in headers
    assert "living_hp_hp_target_readback_degC" in headers


def test_energy_entity_is_auto_bound(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    bound = {
        (item["entity_id"], item["direction"], item["tag"])
        for item in runtime.binding_dicts()
    }
    assert ("sensor.heat_pump_energi", "in", "heat_pump_energy") in bound

    custom = _runtime(tmp_path / "custom", heat_pump_energy_entity="sensor.hp_kwh")
    custom_bound = {item["entity_id"] for item in custom.binding_dicts()}
    assert "sensor.hp_kwh" in custom_bound
    assert "sensor.heat_pump_energi" not in custom_bound


def test_tick_logs_energy_readback_wind_and_control_source(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    runtime.tag_values["heat_pump_energy"] = 42.5
    runtime.tag_values["living_hp_heat"] = 0.4
    runtime.actuator_outputs["living_hp_heat"] = 0.4
    runtime.tag_attributes["living_hp_heat_state"] = {
        "current_temperature": 28.0,
        "temperature": 24.5,
        "fan_mode": "auto",
        "hvac_action": "heating",
    }
    runtime.tag_attributes["weather_forecast"] = {
        "wind_speed": 18.0,
        "wind_speed_unit": "km/h",
        "temperature": 3.0,
    }
    record = runtime._build_tick_record(_STAMP, 900.0)
    source = record["sources"]["living_hp"]
    assert record["schema"] == 3
    assert record["d_wind_mps"] == pytest.approx(5.0)
    assert record["control_source"] == "builtin_nmpc"
    assert source["energy_kwh"] == pytest.approx(42.5)
    assert source["hp_target_readback"] == pytest.approx(24.5)
    assert source["fan_mode"] == "auto"
    runtime.control_log.append(record)
    stored = list(runtime.control_log.iter_records("tick", _STAMP - 1, _STAMP + 1))
    assert stored[0]["sources"]["living_hp"]["energy_kwh"] == pytest.approx(42.5)
    assert stored[0]["d_wind_mps"] == pytest.approx(5.0)


def test_tick_control_source_step_test(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    runtime.step_tests.held_output_tags = lambda: {"living_hp_heat"}  # type: ignore[method-assign]
    record = runtime._build_tick_record(_STAMP, None)
    assert record["control_source"] == "step_test"


def test_climate_bridge_publishes_fan_mode() -> None:
    import importlib
    import sys
    from types import SimpleNamespace
    from unittest.mock import MagicMock, patch

    fake_ha = MagicMock()
    fake_ha.const.SERVICE_TURN_OFF = "turn_off"
    fake_ha.const.SERVICE_TURN_ON = "turn_on"
    fake_ha.const.STATE_UNAVAILABLE = "unavailable"
    fake_ha.const.STATE_UNKNOWN = "unknown"
    modules = {
        "homeassistant": fake_ha,
        "homeassistant.components": fake_ha.components,
        "homeassistant.components.mqtt": fake_ha.components.mqtt,
        "homeassistant.config_entries": fake_ha.config_entries,
        "homeassistant.const": fake_ha.const,
        "homeassistant.core": fake_ha.core,
        "homeassistant.helpers": fake_ha.helpers,
        "homeassistant.helpers.event": fake_ha.helpers.event,
    }
    patcher = patch.dict(sys.modules, modules)
    patcher.start()
    for name in list(sys.modules):
        if name.startswith("custom_components.heating_assistant"):
            del sys.modules[name]
    try:
        module = importlib.import_module("custom_components.heating_assistant.bridge_manager")
        state = SimpleNamespace(
            attributes={
                "current_temperature": 21.0,
                "temperature": 22.0,
                "fan_mode": "quiet",
                "hvac_modes": ["heat"],
            }
        )
        forwarded = module.climate_attributes_for_publish(state)
        assert forwarded["fan_mode"] == "quiet"
        assert forwarded["temperature"] == 22.0
    finally:
        patcher.stop()
        for name in list(sys.modules):
            if name.startswith("custom_components.heating_assistant"):
                del sys.modules[name]


def test_tick_control_source_watch_only_and_missing_wind(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path, system_enabled=False)
    record = runtime._build_tick_record(_STAMP, None)
    assert record["control_source"] == "watch_only"
    assert record["d_wind_mps"] is None
    source = record["sources"]["living_hp"]
    assert source["energy_kwh"] is None
    assert source["p_el_metered_W"] is None
    assert source["fan_mode"] is None
    assert source["hp_target_readback"] is None


def test_plan_snapshots_forecasts_duration_and_timeout(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    runtime._last_nmpc_duration_s = 12.5
    runtime._nmpc_plan_wind = [4.0, 4.5, float("nan")]
    runtime._write_control_log_plan(
        {
            "accepted": True,
            "fun": 1.25,
            "nit": 7,
            "timed_out": False,
            "u_star": [[0.2]],
            "t_ref": [[21.0]],
            "outdoor_forecast": [3.0, 2.5, None],
            "price_forecast": [1.1, 1.2],
            "solar_forecast": [{"Living Room": 10.0}, {"Living Room": 0.0}],
            "t_min": [[19.0], [19.0]],
            "t_max": [[23.0], [23.0]],
        },
        applied=True,
        watchdog_before=False,
        watchdog_after=False,
        now=_STAMP,
        epoch=_STAMP,
    )
    rows = list(runtime.control_log.iter_records("plan", _STAMP - 1, _STAMP + 1))
    assert len(rows) == 1
    plan = rows[0]
    assert plan["schema"] == 3
    assert plan["duration_s"] == pytest.approx(12.5)
    assert plan["timed_out"] is False
    forecasts = plan["forecasts"]
    assert forecasts["d_outdoor"] == [3.0, 2.5, None]
    assert forecasts["price"] == [1.1, 1.2]
    assert forecasts["d_solar"][0]["Living Room"] == pytest.approx(10.0)
    assert forecasts["lo"] == [[19.0], [19.0]]
    assert forecasts["hi"] == [[23.0], [23.0]]
    assert forecasts["wind"] == [4.0, 4.5, None]

    runtime._last_nmpc_duration_s = 901.0
    runtime._write_control_log_plan(
        {"accepted": False, "status": "timeout", "timed_out": True, "message": "deadline"},
        applied=False,
        watchdog_before=False,
        watchdog_after=False,
        now=_STAMP + 10,
        epoch=_STAMP,
    )
    timeout_row = list(runtime.control_log.iter_records("plan", _STAMP + 9, _STAMP + 11))[0]
    assert timeout_row["timed_out"] is True
    assert timeout_row["duration_s"] == pytest.approx(901.0)
    assert timeout_row["status"] == "timeout"


def test_schema2_files_remain_exportable(tmp_path: Path) -> None:
    store = ControlLogStore(tmp_path, "house")
    store.setup()
    day = datetime.fromtimestamp(_STAMP, tz=timezone.utc).date().isoformat()
    tick_path = store.directory / f"{day}.tick.jsonl"
    plan_path = store.directory / f"{day}.plan.jsonl"
    tick_path.write_text(
        json.dumps(
            {
                "schema": 2,
                "kind": "tick",
                "origin": "control_log",
                "t": _STAMP,
                "d_outdoor": 4.0,
                "rooms": {"living_room": {"y_fused": 20.8, "x_hat": 20.7}},
                "sources": {"living_hp": {"u_applied": 0.3, "energy_kwh": None}},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    plan_path.write_text(
        json.dumps(
            {
                "schema": 2,
                "kind": "plan",
                "t": _STAMP,
                "plan_id": "legacy",
                "status": "accepted",
                "U": [[0.1]],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    ticks = list(store.iter_records("tick", _STAMP - 1, _STAMP + 1))
    plans = list(store.iter_records("plan", _STAMP - 1, _STAMP + 1))
    assert ticks[0]["schema"] == 2
    assert ticks[0]["rooms"]["living_room"]["x_hat"] == 20.7
    assert plans[0]["schema"] == 2
    assert "forecasts" not in plans[0]

    spec = parse_export_query(
        {
            "start": ["2026-12-17T00:00:00Z"],
            "end": ["2026-12-18T00:00:00Z"],
            "kind": ["tick"],
            "format": ["csv"],
        }
    )
    lines = list(
        store.iter_export(
            spec,
            rooms=[("living_room", "Living Room")],
            sources=[("living_hp", "Living HP")],
        )
    )
    header = lines[0].rstrip("\n").split(",")
    assert "d_wind_mps" in header
    assert "20.7" in "".join(lines)

    plan_spec = parse_export_query(
        {
            "start": ["2026-12-17T00:00:00Z"],
            "end": ["2026-12-18T00:00:00Z"],
            "kind": ["plan"],
            "format": ["jsonl"],
        }
    )
    exported = [json.loads(line) for line in store.iter_export(plan_spec)]
    assert exported[0]["plan_id"] == "legacy"
    assert exported[0]["schema"] == 2


def test_export_schema_http_documents_schema3(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    with app_server(runtime) as base_url:
        from urllib.request import urlopen

        with urlopen(f"{base_url}/api/export/schema", timeout=5) as response:
            schema = json.loads(response.read().decode("utf-8"))
    assert schema["schema"] == 3
    plan_cols = {column["name"]: column for column in schema["kinds"]["plan"]["columns"]}
    assert plan_cols["forecasts"]["since"] == "2026.12.17"
    tick_cols = {column["name"]: column for column in schema["kinds"]["tick"]["columns"]}
    assert tick_cols["d_wind_mps"]["since"] == "2026.12.17"
