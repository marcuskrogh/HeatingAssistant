"""Step-test block schedule, reapply, gaps, safety stops, and restart."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from heatingassistant.app.step_test import (
    ActuatorBinding,
    CSV_COLUMNS,
    Sample,
    StepTestController,
    StepTestEngine,
    command_hvac_mode,
    parse_step_test,
    to_watts,
)

START = datetime(2026, 12, 7, 21, 0, tzinfo=timezone(timedelta(hours=1)))
END = datetime(2026, 12, 8, 7, 0, tzinfo=timezone(timedelta(hours=1)))


def _tonight_payload() -> dict:
    return {
        "room": "Living Room",
        "start": "2026-12-07T21:00:00+01:00",
        "end": "2026-12-08T07:00:00+01:00",
        "blocks": [
            {"offset_k": 0, "duration": "03:00:00"},
            {"offset_k": 1, "duration": "02:00:00"},
            {"offset_k": 3, "duration": "03:00:00"},
            {"offset_k": 0, "duration": "02:00:00"},
        ],
    }


def _engine() -> StepTestEngine:
    return StepTestEngine(parse_step_test(_tonight_payload(), now=START))


def _sample(unit: float = 21.0, **kwargs) -> Sample:
    data = dict(
        actuator_available=True,
        unit_temperature_c=unit,
        current_hvac_mode="heat_cool",
        room_temperature_c=20.5,
        room_sensors_c={"living_temp": 20.5},
        outdoor_c=4.0,
        power_w=600.0,
        power_unit="W",
        energy_kwh=2929.9,
    )
    data.update(kwargs)
    return Sample(**data)


def _binding() -> ActuatorBinding:
    return ActuatorBinding(
        room="Living Room",
        output_tag="living_heat",
        heater_entity="climate.living_room_heatpump_heatpumpmv",
        state_tag="living_heat_state",
        configured_hvac_mode="heat_cool",
        temp_sensor_entities=("sensor.living_room_airquality_temppv",),
        power_entity="sensor.living_room_heatpump_powerpv",
        energy_entity="sensor.heat_pump_energi",
    )


def test_tonight_blocks_follow_wall_clock_and_lock_the_baseline() -> None:
    engine = _engine()
    first = engine.advance(START, _sample(21.0))
    assert first.state == "running"
    assert first.block_index == 0
    assert first.should_write is True
    assert first.commanded_setpoint_c == pytest.approx(21.0)
    assert first.baseline_c == pytest.approx(21.0)
    assert first.suspend is True

    # Five minutes later the unit reading has moved. The command must not.
    held = engine.advance(START + timedelta(minutes=5), _sample(22.4))
    assert held.should_write is True
    assert held.commanded_setpoint_c == pytest.approx(21.0)
    assert held.baseline_c == pytest.approx(21.0)
    assert held.block_index == 0

    # Inside the same five-minute slot, do not write again.
    quiet = engine.advance(START + timedelta(minutes=6), _sample(23.0))
    assert quiet.should_write is False
    assert quiet.commanded_setpoint_c == pytest.approx(21.0)

    plus_one = engine.advance(START + timedelta(hours=3), _sample(23.0))
    assert plus_one.block_index == 1
    assert plus_one.should_write is True
    assert plus_one.commanded_setpoint_c == pytest.approx(22.0)

    plus_three = engine.advance(START + timedelta(hours=5), _sample(23.5))
    assert plus_three.block_index == 2
    assert plus_three.commanded_setpoint_c == pytest.approx(24.0)

    back = engine.advance(START + timedelta(hours=8), _sample(24.0))
    assert back.block_index == 3
    assert back.commanded_setpoint_c == pytest.approx(21.0)

    done = engine.advance(END, _sample(22.0))
    assert done.state == "finished"
    assert done.restore is True
    assert done.should_write is False


def test_reapply_grid_is_at_most_five_seconds_of_wait() -> None:
    engine = _engine()
    engine.advance(START, _sample())
    # A three-hour block must not be one sleep. The worker wakes on the grid.
    assert engine.next_delay_s(START + timedelta(minutes=1)) <= 5.0


def test_unavailable_gap_keeps_the_wall_clock_block_and_retries_the_same_target() -> None:
    engine = _engine()
    engine.advance(START, _sample(21.0))
    gap_at = START + timedelta(hours=5, minutes=10)  # +3 K block
    opened = engine.advance(gap_at, _sample(actuator_available=False, unit_temperature_c=None))
    assert opened.state == "paused"
    assert opened.event == "gap_start"
    assert opened.should_write is False
    assert opened.block_index == 2
    assert opened.row["actuator_available"] is False

    still = engine.advance(gap_at + timedelta(minutes=10), _sample(actuator_available=False))
    assert still.state == "paused"
    assert still.block_index == 2
    assert still.event != "abort"

    resumed = engine.advance(
        gap_at + timedelta(minutes=15),
        _sample(unit=25.0),
    )
    assert resumed.state == "running"
    assert resumed.should_write is True
    assert resumed.commanded_setpoint_c == pytest.approx(24.0)
    assert resumed.baseline_c == pytest.approx(21.0)
    assert resumed.event == "resume"


def test_unavailable_longer_than_30_minutes_aborts_and_restores() -> None:
    engine = _engine()
    engine.advance(START, _sample())
    begin = START + timedelta(minutes=20)
    engine.advance(begin, _sample(actuator_available=False))
    held = engine.advance(begin + timedelta(minutes=30), _sample(actuator_available=False))
    assert held.state == "paused"
    aborted = engine.advance(
        begin + timedelta(minutes=30, seconds=1),
        _sample(actuator_available=False),
    )
    assert aborted.state == "aborted"
    assert aborted.abort_reason == "unavailable"
    assert aborted.restore is True
    assert aborted.should_write is False


def test_room_temperature_outside_17_to_26_aborts() -> None:
    engine = _engine()
    engine.advance(START, _sample())
    hot = engine.advance(START + timedelta(minutes=10), _sample(room_temperature_c=26.1))
    assert hot.state == "aborted"
    assert hot.abort_reason == "temperature_high"
    assert hot.restore is True

    cold_engine = _engine()
    cold_engine.advance(START, _sample())
    cold = cold_engine.advance(
        START + timedelta(minutes=10),
        _sample(room_temperature_c=16.9, room_sensors_c={"living_temp": 16.9}),
    )
    assert cold.abort_reason == "temperature_low"

    edge = _engine()
    edge.advance(START, _sample())
    ok = edge.advance(START + timedelta(minutes=10), _sample(room_temperature_c=26.0))
    assert ok.state == "running"


def test_unit_reading_does_not_trip_the_bound_while_a_room_sensor_exists() -> None:
    engine = _engine()
    decision = engine.advance(
        START,
        _sample(unit=25.8, room_temperature_c=22.0, room_sensors_c={"living_temp": 22.0}),
    )
    assert decision.state == "running"
    assert decision.commanded_setpoint_c == pytest.approx(25.8)


def test_restart_resumes_the_same_block_and_baseline() -> None:
    engine = _engine()
    engine.advance(START, _sample(21.25))
    midway = START + timedelta(hours=4)  # 01:00, +1 K block
    written = engine.advance(midway, _sample(23.0))
    assert written.block_index == 1
    assert written.commanded_setpoint_c == pytest.approx(22.3)

    restored = StepTestEngine.from_dict(engine.to_dict())
    assert restored.baseline_c == pytest.approx(21.25)
    assert restored.state == "running"
    again = restored.advance(midway + timedelta(seconds=30), _sample(24.0))
    assert again.block_index == 1
    assert again.should_write is False
    assert again.commanded_setpoint_c == pytest.approx(22.3)

    later = restored.advance(midway + timedelta(minutes=5), _sample(24.0))
    assert later.should_write is True
    assert later.commanded_setpoint_c == pytest.approx(22.3)


def test_stop_and_hard_end_both_restore_without_a_further_setpoint_write() -> None:
    engine = _engine()
    engine.advance(START, _sample())
    stopped = engine.stop(START + timedelta(minutes=5), "stopped")
    assert stopped.state == "aborted"
    assert stopped.abort_reason == "stopped"
    assert stopped.restore is True
    assert stopped.should_write is False

    finished = _engine()
    finished.advance(START, _sample())
    end = finished.advance(END, _sample())
    assert end.state == "finished"
    assert end.restore is True


def test_controller_writes_csv_and_reloads_after_restart(tmp_path: Path) -> None:
    ha_config = tmp_path / "homeassistant"
    ha_config.mkdir()
    controller = StepTestController(tmp_path / "data", ha_config)
    spec = parse_step_test(_tonight_payload(), now=START)
    controller.start(spec, _binding(), START)
    effects = controller.advance(START, {"Living Room": _sample(21.0)})
    assert effects[0].kind == "write"
    assert effects[0].temperature == pytest.approx(21.0)
    assert effects[0].hvac_mode == "heat_cool"
    assert "living_heat" in controller.held_output_tags()

    test = controller.get("Living Room")
    assert test is not None
    with test.csv_path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0].keys()) == list(CSV_COLUMNS)
    assert rows[0]["commanded_setpoint_c"] == "21.0"
    assert rows[0]["baseline_c"] == "21.0"
    assert rows[0]["energy_kwh"] == "2929.9"
    meta = json.loads(test.meta_path.read_text(encoding="utf-8"))
    assert meta["csv_path"].startswith("/config/heating_assistant/experiments/living_room/")
    assert meta["heater_entity"] == "climate.living_room_heatpump_heatpumpmv"

    reloaded = StepTestController(tmp_path / "data", ha_config)
    resumed = reloaded.advance(
        START + timedelta(minutes=5),
        {"Living Room": _sample(22.0)},
    )
    assert resumed[0].temperature == pytest.approx(21.0)
    done = reloaded.advance(END, {"Living Room": _sample(22.0)})
    assert any(effect.kind == "republish_plan" for effect in done)
    assert reloaded.held_output_tags() == set()


def test_to_watts_and_hvac_mode() -> None:
    assert to_watts(0.6, "kW") == pytest.approx(600.0)
    assert to_watts(600, "W") == pytest.approx(600.0)
    assert command_hvac_mode(None, "heat_cool", "heat") == "heat_cool"
    assert command_hvac_mode(None, "off", "heat_cool") == "heat_cool"
    assert command_hvac_mode("heat", "heat_cool", "heat_cool") == "heat"


@pytest.mark.asyncio
async def test_runtime_writes_the_locked_setpoint_and_skips_planner_publish(
    tmp_path: Path,
) -> None:
    from heatingassistant.app.runtime import HeatingRuntime
    from heatingassistant.mqtt.bridge import InMemoryMqttBus
    from tests.test_climate_command_characterisation import _options

    published: list[tuple[str, str]] = []
    bus = InMemoryMqttBus()

    async def capture(topic: str, payload: str | bytes, qos: int = 0, retain: bool = False) -> None:
        del qos, retain
        text = payload.decode() if isinstance(payload, (bytes, bytearray)) else payload
        published.append((topic, text))

    bus.publish = capture  # type: ignore[method-assign]
    runtime = HeatingRuntime(tmp_path, bus=bus, options=_options())
    try:
        state_tag = "living_heat_state"
        runtime.tag_statuses[state_tag] = "GOOD"
        runtime.tag_values[state_tag] = "heat_cool"
        runtime.tag_attributes[state_tag] = {
            "current_temperature": 21.0,
            "min_temp": 16.0,
            "max_temp": 31.0,
            "hvac_modes": ["heat", "heat_cool", "off"],
        }
        runtime.tag_statuses["living_temp"] = "GOOD"
        runtime.tag_values["living_temp"] = 20.4
        runtime.room_temperatures["Living Room"] = 20.4
        end = datetime.now(timezone.utc) + timedelta(minutes=20)
        result = await runtime.apply_service(
            "heating_assistant",
            "start_step_test",
            {
                "room": "Living Room",
                "end": end.isoformat(),
                "blocks": [
                    {"offset_k": 0, "duration": "00:10:00"},
                    {"offset_k": 1, "duration": "00:10:00"},
                ],
                "reapply_s": 300,
            },
        )
        assert result["ok"] is True
        assert result["state"] == "running"
        assert result["commanded_setpoint_c"] == pytest.approx(21.0)
        assert result["csv_path"]
        heat = [body for topic, body in published if topic.endswith("/tag/living_heat/out")]
        assert heat, published
        payload = json.loads(heat[-1])
        assert payload["value"]["temperature"] == pytest.approx(21.0)
        assert payload["value"]["hvac_mode"] == "heat_cool"

        runtime.actuator_outputs["living_heat"] = 1.0
        runtime.actuator_outputs["office_heat"] = 0.4
        published.clear()
        await runtime.publish_actuator_outputs()
        topics = [topic for topic, _body in published]
        assert not any(topic.endswith("/tag/living_heat/out") for topic in topics)
        assert any(topic.endswith("/tag/office_heat/out") for topic in topics)
        assert runtime.forecasts()["rooms"]["living_room"]["watch_only"] is True
    finally:
        runtime._stop_step_test_worker()
