"""Preview must not hold the live control lock, and must fail fast when it is taken.

The live NMPC publish (``_install_nmpc_p_command``) waits at most 10 s for
``_control_lock``. A Tuning preview that keeps that lock for the whole NLP
blocks the publish and logs "NMPC accept P publish timed out waiting for lock".
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
import time

import pytest

from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine.controller.facade import HeatingMPCController
from heatingassistant.mqtt.bridge import InMemoryMqttBus
from heatingassistant.mqtt.topics import MqttTagPayload

pytestmark = pytest.mark.unit

_P_TAG = "preview_lock_probe"


def _runtime_with_room(tmp_path: Path) -> HeatingRuntime:
    options = {
        "instance_id": "haos",
        "update_interval": 900,
        "horizon": 4,
        "tracking_weight": 0.0,
        "energy_weight": 0.01,
        "latitude": 55.7,
        "longitude": 12.6,
        "comfort_offset": 1.0,
        "rooms": [
            {
                "name": "Living Room",
                "setpoint": 22.0,
                "comfort_offset": 1.0,
                "temp_tags": ["living_temp"],
            }
        ],
        "heat_sources": [
            {
                "name": "living_heater",
                "type": "electric_heater",
                "room": "Living Room",
                "max_power": 1500.0,
            }
        ],
    }
    runtime = HeatingRuntime(tmp_path, bus=InMemoryMqttBus(), options=options)
    runtime.update_tag("living_temp", MqttTagPayload(value=21.0, status="GOOD"))
    runtime.update_tag("outdoor_temp", MqttTagPayload(value=5.0, status="GOOD"))
    runtime.options["outdoor_temp_tag"] = "outdoor_temp"
    return runtime


def test_running_preview_blocks_live_p_publish(tmp_path: Path) -> None:
    """A preview solve must leave the control lock free for a live P publish."""

    runtime = _runtime_with_room(tmp_path)
    if runtime.control_engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")

    real_solve = HeatingMPCController.solve_nmpc
    seen: dict[str, float | bool] = {}

    def _solve_and_publish(self, *args, **kwargs):
        runtime.control_engine._last_p_actions = {_P_TAG: 0.4}
        seen["lock_held"] = runtime._control_lock.locked()
        started = time.perf_counter()
        runtime._install_nmpc_p_command()
        seen["publish_wait_s"] = time.perf_counter() - started
        seen["published"] = runtime.actuator_outputs.get(_P_TAG)
        return real_solve(self, *args, **kwargs)

    with patch.object(HeatingMPCController, "solve_nmpc", _solve_and_publish):
        payload = runtime.preview_tuning_forecast(
            {"tracking_weight": 4.0, "horizon": 2, "update_interval": 900},
            plot_forecast_hours=0.5,
        )

    assert "error" not in payload
    assert seen["lock_held"] is False
    assert seen["publish_wait_s"] < 1.0
    assert seen["published"] == pytest.approx(0.4)


def test_preview_fails_fast_when_control_lock_is_held(tmp_path: Path) -> None:
    """A busy controller returns controller_busy immediately, not after 90 s."""

    runtime = _runtime_with_room(tmp_path)
    assert runtime._control_lock.acquire(blocking=False)
    try:
        started = time.perf_counter()
        result = runtime.preview_tuning_forecast({"tracking_weight": 4.0}, 0.5)
        elapsed = time.perf_counter() - started
    finally:
        runtime._control_lock.release()
    assert result == {"error": "controller_busy"}
    assert elapsed < 1.0


def test_schedule_comfort_does_not_hide_matching_live_plan(tmp_path: Path) -> None:
    """Night-mode comfort stamped on the model must not force a second NLP.

    The live loop writes the active schedule offset onto ``room.comfort_offset``.
    A draft of the configured global (here 1.0) still matches the live plan.
    """

    runtime = _runtime_with_room(tmp_path)
    engine = runtime.control_engine
    if engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")

    room = engine.model.rooms["Living Room"]
    room.comfort_offset = 3.0
    engine._last_predictions = [{"Living Room": 21.4}]
    engine._last_heating_schedule = [{"Living Room": 0.0}]
    solves: list[int] = []
    real_solve = HeatingMPCController.solve_nmpc

    def _count(self, *args, **kwargs):
        solves.append(1)
        return real_solve(self, *args, **kwargs)

    with patch.object(HeatingMPCController, "solve_nmpc", _count):
        payload = runtime.preview_tuning_forecast({"comfort_offset": 1.0}, 1.0)

    assert solves == []
    assert "error" not in payload
    assert room.comfort_offset == pytest.approx(3.0)


def test_preview_solve_does_not_mutate_live_room(tmp_path: Path) -> None:
    runtime = _runtime_with_room(tmp_path)
    engine = runtime.control_engine
    if engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")

    room = engine.model.rooms["Living Room"]
    room.temperature = 19.0
    room.comfort_offset = 1.0
    payload = runtime.preview_tuning_forecast(
        {"comfort_offset": 0.5, "horizon": 2, "update_interval": 900},
        plot_forecast_hours=0.5,
    )
    assert "error" not in payload
    forecast = payload["rooms"]["living_room"]["forecast"]
    assert forecast[0]["constraint_upper"] == pytest.approx(22.5)
    assert forecast[0]["constraint_lower"] == pytest.approx(21.5)
    assert room.temperature == pytest.approx(19.0)
    assert room.comfort_offset == pytest.approx(1.0)
