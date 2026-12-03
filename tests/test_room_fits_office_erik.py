"""Office and Erik's Room fitted one-node models (Mirra pull requests 108, 109)."""

from __future__ import annotations

import copy

import numpy as np
import pytest

from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.parameter_lifecycle import (
    estimated_params_snapshot,
    restore_estimated_parameters,
    revert_parameters,
)
from heatingassistant.engine.room_fits import (
    ERIK_MIGRATION,
    ERIK_PENALTIES,
    ERIK_ROOM,
    MIGRATIONS_KEY,
    OFFICE_MIGRATION,
    OFFICE_ROOM,
    apply_office_erik_fits,
)


def _options() -> dict:
    def room(name: str) -> dict:
        return {"name": name, "thermal_mass": 2_500_000.0, "r_external": 0.05, "setpoint": 22.0}

    living = {"name": "Living Room", "thermal_mass": 13_293_529.96, "r_external": 0.00908}
    return {
        "rooms": [living, room(OFFICE_ROOM), room(ERIK_ROOM)],
        "heat_sources": [
            {"name": "Living Room Heater", "type": "heat_pump", "room": "Living Room",
             "max_power": 6765.0, "hvac_mode": "heat"},
            {"name": "Office Heater", "type": "electric_heater", "room": OFFICE_ROOM,
             "max_power": 2000.0},
            {"name": "Erik Heater", "type": "generic_thermostat", "room": ERIK_ROOM,
             "max_power": 800.0},
        ],
        "nmpc_period": 900,
        "nmpc_fast_substeps": 1,
        "nmpc_horizon_h": 0.25,
        "estimated_params": {
            "active": {
                "rooms": {"Living Room": {"thermal_mass": 13_293_529.96, "r_external": 0.00908,
                                          "internal_gain": 1550.0, "solar_scale": 0.18,
                                          "is_estimated": True}},
                "sources": {},
            },
            "history": [],
        },
    }


def _by_name(items: list, name: str) -> dict:
    return next(i for i in items if i["name"] == name)


def test_placeholder_rooms_get_the_fits_and_heater_nameplate() -> None:
    options = _options()
    assert apply_office_erik_fits(options) is True
    office = _by_name(options["rooms"], OFFICE_ROOM)
    erik = _by_name(options["rooms"], ERIK_ROOM)
    assert office["thermal_mass"] == pytest.approx(8.0e6)
    assert 1.0 / office["r_external"] == pytest.approx(32.5)
    assert erik["thermal_mass"] == pytest.approx(1.169e6)
    assert 1.0 / erik["r_external"] == pytest.approx(7.1546, rel=1e-3)
    assert erik["connections"] == [{"room": "Living Room", "r_value": pytest.approx(1 / 121.06)}]
    heaters = options["heat_sources"]
    assert _by_name(heaters, "Office Heater")["max_power"] == 1300.0
    assert _by_name(heaters, "Office Heater")["power_scale"] == 1.0
    assert _by_name(heaters, "Erik Heater")["power_scale"] == pytest.approx(0.806)
    # The heat pump is never touched.
    assert "power_scale" not in _by_name(heaters, "Living Room Heater")
    assert _by_name(heaters, "Living Room Heater")["max_power"] == 6765.0
    active = options["estimated_params"]["active"]["rooms"]
    assert active[OFFICE_ROOM]["internal_gain"] == pytest.approx(511.0)
    assert active[OFFICE_ROOM]["solar_scale"] == 0.0
    assert active[ERIK_ROOM]["internal_gain"] == 0.0
    assert active["Living Room"]["thermal_mass"] == pytest.approx(13_293_529.96)
    assert set(options[MIGRATIONS_KEY]) == {OFFICE_MIGRATION, ERIK_MIGRATION}


def test_erik_penalties_are_defaults_and_office_inherits() -> None:
    options = _options()
    apply_office_erik_fits(options)
    erik = _by_name(options["rooms"], ERIK_ROOM)
    for key, value in ERIK_PENALTIES.items():
        assert erik[key] == value
    assert erik["input_rate_of_movement_penalty"] == 200.0
    office = _by_name(options["rooms"], OFFICE_ROOM)
    assert "input_rate_of_movement_penalty" not in office


def test_runs_once_so_a_later_inherit_choice_is_kept() -> None:
    options = _options()
    apply_office_erik_fits(options)
    erik = _by_name(options["rooms"], ERIK_ROOM)
    erik["input_rate_of_movement_penalty"] = None  # Marcus clears it to inherit
    erik["thermal_mass"] = 2_500_000.0
    erik["r_external"] = 0.05
    before = copy.deepcopy(options)
    assert apply_office_erik_fits(options) is False
    assert options == before


def test_changed_or_identified_room_is_left_alone() -> None:
    options = _options()
    _by_name(options["rooms"], OFFICE_ROOM)["thermal_mass"] = 6.0e6
    options["estimated_params"]["active"]["rooms"][ERIK_ROOM] = {
        "thermal_mass": 1.0e6, "r_external": 0.1, "is_estimated": True,
    }
    apply_office_erik_fits(options)
    assert _by_name(options["rooms"], OFFICE_ROOM)["thermal_mass"] == 6.0e6
    assert _by_name(options["rooms"], ERIK_ROOM)["thermal_mass"] == 2_500_000.0
    assert "connections" not in _by_name(options["rooms"], ERIK_ROOM)
    assert set(options[MIGRATIONS_KEY]) == {OFFICE_MIGRATION, ERIK_MIGRATION}


def test_missing_room_is_not_marked_done() -> None:
    options = _options()
    options["rooms"] = [r for r in options["rooms"] if r["name"] != ERIK_ROOM]
    apply_office_erik_fits(options)
    assert options[MIGRATIONS_KEY] == [OFFICE_MIGRATION]


def test_planner_uses_the_fits_and_history_reverts() -> None:
    options = _options()
    apply_office_erik_fits(options)
    engine = ControlEngine(options)
    restore_estimated_parameters(
        engine.model, engine.heat_sources, estimated_params_snapshot(options)
    )
    model = engine.model
    capacity = np.asarray(model._C, dtype=float)
    assert capacity.tolist() == pytest.approx([13_293_529.96, 8.0e6, 1.169e6], rel=1e-6)
    assert model.rooms[OFFICE_ROOM].internal_gain == pytest.approx(511.0)
    assert model.rooms[ERIK_ROOM].connections[0].connected_room == "Living Room"
    gains = {s.name: s._gain for s in engine.heat_sources if hasattr(s, "_gain")}
    assert gains["Office Heater"] == pytest.approx(1300.0)
    assert gains["Erik Heater"] == pytest.approx(1300.0 * 0.806)
    # Time constants: office 69 h, Erik's room about 2 h (one-node, with neighbour).
    office_tau = model.time_constant(OFFICE_ROOM) / 3600.0
    assert office_tau == pytest.approx(69.0, rel=0.02)
    erik_tau = model.time_constant(ERIK_ROOM) / 3600.0
    assert 1.5 < erik_tau < 3.0
    # Plausibility: full heater raises Erik's room by roughly 8 K over its neighbour.
    erik_ua = 7.1546 + 121.06
    assert 1300.0 * 0.806 / erik_ua == pytest.approx(8.2, abs=0.3)
    # The earlier set (placeholders) is the first history entry; revert restores it.
    revert_parameters(engine.model, engine.heat_sources, options, 0)
    assert float(engine.model.rooms[OFFICE_ROOM].thermal_mass) == pytest.approx(2_500_000.0)
    assert float(engine.model.rooms[ERIK_ROOM].thermal_mass) == pytest.approx(2_500_000.0)
