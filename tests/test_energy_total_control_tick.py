"""Daily Energy: the cumulative energy total must grow on every control tick.

Since SWD-598 the default nonlinear planner no longer goes through
``run_control_cycle``, which was the only caller of ``_accumulate_energy``.
The ``*_energy_total`` sensors then stayed frozen, so the Overview "Daily
Energy" KPI (today's total minus the total at midnight) read 0.0 kWh.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import numpy as np
import pytest

from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.mqtt.bridge import InMemoryMqttBus

pytestmark = pytest.mark.unit

ENERGY_ENTITY = "sensor.heating_assistant_living_room_energy_total"


def _runtime(tmp_path: Path, mpc_mode: str) -> HeatingRuntime:
    runtime = HeatingRuntime(
        tmp_path,
        bus=InMemoryMqttBus(),
        options={
            "instance_id": "haos",
            "system_enabled": False,
            "mpc_mode": mpc_mode,
            "update_interval": 900,
            "nmpc_period": 900,
            "rooms": [
                {"name": "Living Room", "setpoint": 21.0, "temp_tags": ["living_temp"]}
            ],
            "heat_sources": [
                {
                    "name": "heater",
                    "type": "electric_heater",
                    "room": "Living Room",
                    "max_power": 1500.0,
                    "output_tag": "heater_heat",
                }
            ],
        },
    )
    controller = runtime.control_engine._controller
    if controller is not None:

        def _solve():
            return {
                "accepted": True,
                "u_star": np.full((controller.timing.n_slow, 1), 0.55),
                "t_ref": np.full((controller.timing.n_fast, 1), 21.0),
                "fun": 0.0,
                "message": "ok",
            }

        runtime.control_engine.solve_nmpc_blocking = _solve  # type: ignore[method-assign]

    async def _publish() -> None:
        return None

    runtime.publish_actuator_outputs = _publish  # type: ignore[method-assign]
    return runtime


async def _tick(runtime: HeatingRuntime, now: float) -> None:
    await runtime.run_control_tick(now=now)
    thread = getattr(runtime, "_nmpc_thread", None)
    if thread is not None:
        thread.join(timeout=3)
        assert not thread.is_alive()


def _energy_kwh(runtime: HeatingRuntime) -> float:
    return float(runtime.hass_states()[ENERGY_ENTITY]["state"])


def test_nmpc_ticks_accumulate_energy_total(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path, "nmpc")
    assert runtime.control_engine._controller is not None

    async def _run() -> tuple[list[float], list[float]]:
        totals: list[float] = []
        held_w: list[float] = []
        # The first tick only arms the energy clock.
        await _tick(runtime, 1_000.0)
        totals.append(_energy_kwh(runtime))
        # A held command of 825 W (0.55 of 1500 W) for the next sample of 900 s.
        runtime.actuator_outputs["heater_heat"] = 0.55
        for now in (1_900.0, 2_800.0):
            held_w.append(runtime._room_power("Living Room"))
            await _tick(runtime, now)
            totals.append(_energy_kwh(runtime))
        return totals, held_w

    totals, held_w = asyncio.run(_run())
    assert held_w[0] == pytest.approx(825.0)
    assert totals[0] == pytest.approx(0.0)
    assert totals[1] == pytest.approx(held_w[0] * 900.0 / 3600.0 / 1000.0)
    assert totals[2] == pytest.approx(
        (held_w[0] + held_w[1]) * 900.0 / 3600.0 / 1000.0
    )


def test_linear_ticks_accumulate_energy_once_per_tick(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path, "linear")
    calls: list[float] = []
    original = runtime._accumulate_energy

    def _spy(now: float) -> None:
        calls.append(now)
        original(now)

    runtime._accumulate_energy = _spy  # type: ignore[method-assign]

    async def _run() -> None:
        await _tick(runtime, 1_000.0)
        await _tick(runtime, 1_900.0)

    asyncio.run(_run())
    # run_control_cycle already integrates; the tick must not integrate again.
    assert len(calls) == 2
