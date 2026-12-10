"""10 Dec 2026: the Living Room heat pump moves onto its datasheet limits.

Before: the meter-fit pump (rated heat 2340 W, cooling 399 W x 2.9 = 1.16 kW
constant). After: heating limit = datasheet capacity curve (6.3 kW at 7 C),
cooling limit = datasheet cooling envelope (3.5 kW).
"""

from __future__ import annotations

import copy

import pytest

from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.parameter_lifecycle import (
    PARAMETER_HISTORY_KEY,
    estimated_params_snapshot,
    restore_estimated_parameters,
    revert_parameters,
)
from heatingassistant.engine.room_fits import (
    DATASHEET_MIGRATION,
    LIVING_HEAT_PUMP_METER_FIT,
    MIGRATIONS_KEY,
    NO_SCALE_MIGRATION,
    apply_living_datasheet_pump,
)

pytestmark = pytest.mark.unit

LIVING = "Living Room"
PUMP = "Living Room Heater"


def _meter_fit_options() -> dict:
    """The live set after 2026.12.5: meter-fit pump, heat_cool, cooling_cop 2.9."""

    pump = {
        "name": PUMP, "type": "heat_pump", "room": LIVING,
        **LIVING_HEAT_PUMP_METER_FIT,
        "hvac_mode": "heat_cool", "cooling_cop": 2.9,
    }
    active = {
        "rooms": {
            LIVING: {"thermal_mass": 2.0e8, "r_external": 1 / 146.45, "internal_gain": 82.7,
                     "solar_scale": 2.207, "is_estimated": True},
        },
        "sources": {
            PUMP: {
                "room": LIVING, "kind": "HeatPump",
                "heat_pump": {**LIVING_HEAT_PUMP_METER_FIT, "hvac_mode": "heat_cool"},
            },
        },
        "connections": {},
        "source": "meter-fit-2026-12-04",
    }
    return {
        "rooms": [{"name": LIVING, "thermal_mass": 2.0e8, "r_external": 1 / 146.45,
                   "setpoint": 22.0}],
        "heat_sources": [pump],
        "nmpc_period": 900,
        "nmpc_fast_substeps": 1,
        "nmpc_horizon_h": 0.25,
        "estimated_params": {
            "active": active, "history": [], "rooms": active["rooms"],
            "sources": active["sources"], "connections": {},
        },
        PARAMETER_HISTORY_KEY: [copy.deepcopy(active)],
        MIGRATIONS_KEY: [NO_SCALE_MIGRATION],
    }


def _engine_pump(options: dict):
    engine = ControlEngine(options)
    snapshot = estimated_params_snapshot(options)
    if snapshot is not None:
        restore_estimated_parameters(engine.model, engine.heat_sources, snapshot)
    return engine, next(s for s in engine.heat_sources if s.name == PUMP)


def test_meter_fit_limits_before_migration() -> None:
    _, pump = _engine_pump(_meter_fit_options())
    assert not pump.uses_datasheet
    assert pump.heating_capacity(7.0) == pytest.approx(2308, abs=5)
    assert abs(pump.cooling_power(7.0)) == pytest.approx(1158, abs=2)


def test_migration_moves_limits_to_datasheet_and_survives_restore() -> None:
    options = _meter_fit_options()
    assert apply_living_datasheet_pump(options) is True
    assert DATASHEET_MIGRATION in options[MIGRATIONS_KEY]
    cfg = options["heat_sources"][0]
    assert cfg["capacity_curve"] == [[-25.0, 2300.0], [-15.0, 3200.0], [7.0, 6300.0]]
    assert "command_share_full" not in cfg and "command_share_zero" not in cfg
    assert cfg["hvac_mode"] == "heat_cool" and cfg["cooling_cop"] == 2.9
    assert cfg["min_load_fraction"] == 0.0

    engine, pump = _engine_pump(options)
    assert pump.uses_datasheet and not pump.measured_actuation
    assert pump.heating_capacity(7.0) == pytest.approx(6300, rel=1e-3)
    assert pump.heating_capacity(0.0) == pytest.approx(5314, abs=5)
    assert pump.heating_capacity(-15.0) == pytest.approx(3200, rel=1e-3)
    assert abs(pump.cooling_power(7.0)) == pytest.approx(3500, rel=1e-3)
    assert pump.thermal_power(0.0, 5.0) == 0.0
    # Planner bound and plot read the same numbers.
    assert engine.room_heating_capacity(LIVING, 7.0) == pytest.approx(6300, rel=1e-3)
    assert engine.room_cooling_capacity(LIVING, 7.0) == pytest.approx(3500, rel=1e-3)

    # One-shot.
    assert apply_living_datasheet_pump(options) is False


def test_revert_brings_back_the_meter_fit_pump() -> None:
    options = _meter_fit_options()
    apply_living_datasheet_pump(options)
    engine, pump = _engine_pump(options)
    revert_parameters(engine.model, engine.heat_sources, options, 1)
    assert not pump.uses_datasheet
    assert pump.max_power == pytest.approx(2340.4)
    assert pump.heating_capacity(7.0) == pytest.approx(2308, abs=5)


def test_pump_that_already_has_a_curve_is_left_alone() -> None:
    options = _meter_fit_options()
    options["heat_sources"][0]["capacity_curve"] = [[-20.0, 3000.0], [7.0, 5000.0]]
    before = copy.deepcopy(options["estimated_params"])
    assert apply_living_datasheet_pump(options) is True  # marker only
    assert options["heat_sources"][0]["capacity_curve"] == [[-20.0, 3000.0], [7.0, 5000.0]]
    assert options["estimated_params"] == before


def test_no_stored_set_updates_config_only() -> None:
    options = _meter_fit_options()
    options.pop("estimated_params")
    options.pop(PARAMETER_HISTORY_KEY)
    assert apply_living_datasheet_pump(options) is True
    _, pump = _engine_pump(options)
    assert pump.heating_capacity(7.0) == pytest.approx(6300, rel=1e-3)
