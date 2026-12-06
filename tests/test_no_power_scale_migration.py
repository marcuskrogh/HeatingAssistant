"""4 Dec 2026: heaters have no scale. One-shot migration of the live set."""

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
    ERIK_FIT,
    ERIK_MIGRATION,
    ERIK_ROOM,
    LIVING_HEAT_PUMP_METER_FIT,
    LIVING_METER_FIT_ROOM,
    LIVING_MIGRATION,
    MIGRATIONS_KEY,
    NO_SCALE_MIGRATION,
    OFFICE_MIGRATION,
    OFFICE_ROOM,
    apply_no_power_scale,
    drop_power_scale,
)

pytestmark = pytest.mark.unit

LIVING = "Living Room"
CONN = "Erik's Room:Living Room"


def _live_options() -> dict:
    """The live Farum set read on 4 Dec 2026 (version 2026.12.4)."""

    rooms = [
        {"name": LIVING, "thermal_mass": 2.0e8, "r_external": 1 / 42.11, "setpoint": 22.0,
         "input_rate_of_movement_penalty": 200.0, "tracking_weight": 0.0},
        {"name": OFFICE_ROOM, "thermal_mass": 8.0e6, "r_external": 1 / 32.5, "setpoint": 21.0},
        {"name": ERIK_ROOM, "thermal_mass": 1.169e6, "r_external": 1 / 7.1546, "setpoint": 20.0,
         "connections": [{"room": LIVING, "r_value": 1 / 121.06}]},
    ]
    pump = {
        "name": "Living Room Heater", "type": "heat_pump", "room": LIVING,
        "max_power": 3589.0, "cop_rated": 8.5, "cop_temp_ref": 15.7,
        "min_load_fraction": 0.5, "power_scale": 0.6851,
        "hvac_mode": "heat_cool", "cooling_cop": 2.9,
    }
    heat_sources = [
        pump,
        {"name": "Office Heater", "type": "electric_heater", "room": OFFICE_ROOM,
         "max_power": 1300.0, "power_scale": 1.0},
        {"name": "Erik's Room Heater", "type": "electric_heater", "room": ERIK_ROOM,
         "max_power": 1300.0, "power_scale": 0.806},
    ]
    active = {
        "rooms": {
            LIVING: {"thermal_mass": 2.0e8, "r_external": 1 / 42.11, "internal_gain": -944.4,
                     "solar_scale": 2.207, "is_estimated": True},
            OFFICE_ROOM: {"thermal_mass": 8.0e6, "r_external": 1 / 32.5, "internal_gain": 511.0,
                          "solar_scale": 0.0, "is_estimated": True},
            ERIK_ROOM: {"thermal_mass": 1.169e6, "r_external": 1 / 7.1546, "internal_gain": 0.0,
                        "solar_scale": 0.0, "is_estimated": True},
        },
        "sources": {
            "Living Room Heater": {
                "power_scale": 0.6851, "room": LIVING,
                "heat_pump": {"max_power": 3589.0, "cop_rated": 8.5, "cop_temp_ref": 15.7,
                              "min_load_fraction": 0.5, "hvac_mode": "heat_cool"},
            },
        },
        "connections": {CONN: 1 / 121.06},
        "source": "mirra-swd-692",
    }
    return {
        "rooms": rooms,
        "heat_sources": heat_sources,
        "nmpc_period": 900,
        "nmpc_fast_substeps": 1,
        "nmpc_horizon_h": 0.25,
        "estimated_params": {
            "active": active, "history": [], "rooms": active["rooms"],
            "sources": active["sources"], "connections": dict(active["connections"]),
        },
        PARAMETER_HISTORY_KEY: [copy.deepcopy(active)],
        MIGRATIONS_KEY: [OFFICE_MIGRATION, ERIK_MIGRATION, LIVING_MIGRATION],
    }


def _by_name(items: list, name: str) -> dict:
    return next(i for i in items if i["name"] == name)


def _no_scale_anywhere(options: dict) -> None:
    for src in options["heat_sources"]:
        assert "power_scale" not in src
    snap = options["estimated_params"]
    for block in (snap.get("sources") or {}, snap["active"].get("sources") or {}):
        for entry in block.values():
            assert "power_scale" not in entry


def test_living_room_gets_the_meter_fit_and_keeps_its_mode() -> None:
    options = _live_options()
    assert apply_no_power_scale(options) is True
    room = _by_name(options["rooms"], LIVING)
    assert room["thermal_mass"] == pytest.approx(2.0e8)
    assert 1.0 / room["r_external"] == pytest.approx(146.45)
    assert room["input_rate_of_movement_penalty"] == 200.0
    pump = _by_name(options["heat_sources"], "Living Room Heater")
    for key, value in LIVING_HEAT_PUMP_METER_FIT.items():
        assert pump[key] == pytest.approx(value)
    assert pump["hvac_mode"] == "heat_cool"
    assert pump["cooling_cop"] == 2.9
    active = options["estimated_params"]["active"]
    living = active["rooms"][LIVING]
    assert living["internal_gain"] == pytest.approx(82.7)
    assert living["solar_scale"] == pytest.approx(2.207)
    assert living["estimation_source"] == LIVING_METER_FIT_ROOM["source"]
    hp = active["sources"]["Living Room Heater"]["heat_pump"]
    assert hp["elec_temp_coeff"] == pytest.approx(0.08079)
    assert hp["hvac_mode"] == "heat_cool"
    _no_scale_anywhere(options)
    assert NO_SCALE_MIGRATION in options[MIGRATIONS_KEY]


def test_erik_room_carries_the_dead_band_and_office_is_unchanged() -> None:
    options = _live_options()
    apply_no_power_scale(options)
    erik = _by_name(options["rooms"], ERIK_ROOM)
    assert erik["thermal_mass"] == pytest.approx(1.169e6 / 0.806)
    assert 1.0 / erik["r_external"] == pytest.approx(8.880)
    assert erik["connections"] == [{"room": LIVING, "r_value": pytest.approx(1 / 150.27)}]
    active = options["estimated_params"]["active"]
    assert active["connections"][CONN] == pytest.approx(1 / 150.27)
    assert active["rooms"][ERIK_ROOM]["thermal_mass"] == pytest.approx(ERIK_FIT["thermal_mass"])
    heater = _by_name(options["heat_sources"], "Erik's Room Heater")
    assert heater["max_power"] == 1300.0
    office = _by_name(options["rooms"], OFFICE_ROOM)
    assert (office["thermal_mass"], office["r_external"]) == (8.0e6, 1 / 32.5)
    assert active["rooms"][OFFICE_ROOM]["internal_gain"] == 511.0
    assert _by_name(options["heat_sources"], "Office Heater")["max_power"] == 1300.0


def test_erik_steady_rise_is_preserved() -> None:
    """Full panel over the neighbour: same rise as the scaled 3 Dec set."""
    old = 1300.0 * 0.806 / (7.1546 + 121.06)
    new = 1300.0 / (8.880 + 150.27)
    assert new == pytest.approx(old, rel=0.01)


def test_runs_once() -> None:
    options = _live_options()
    apply_no_power_scale(options)
    before = copy.deepcopy(options)
    assert apply_no_power_scale(options) is False
    assert options == before


def test_one_revert_entry_restores_the_previous_set() -> None:
    options = _live_options()
    apply_no_power_scale(options)
    hist = options[PARAMETER_HISTORY_KEY]
    assert hist[0]["source"] == "no-power-scale-2026-12-04"
    prev = hist[1]
    assert prev["rooms"][LIVING]["internal_gain"] == -944.4
    assert prev["rooms"][ERIK_ROOM]["thermal_mass"] == 1.169e6
    assert prev["connections"][CONN] == pytest.approx(1 / 121.06)
    assert prev["sources"]["Living Room Heater"]["heat_pump"]["max_power"] == 3589.0
    assert options["estimated_params"]["history"][0]["rooms"][LIVING]["internal_gain"] == -944.4

    engine = ControlEngine(options)
    restore_estimated_parameters(engine.model, engine.heat_sources, estimated_params_snapshot(options))
    model = engine.model
    pump = next(s for s in engine.heat_sources if s.name == "Living Room Heater")
    assert pump.max_power == pytest.approx(2340.4)
    assert pump.elec_temp_coeff == pytest.approx(0.08079)
    assert model.rooms[LIVING].internal_gain == pytest.approx(82.7)
    assert model.rooms[ERIK_ROOM].connections[0].r_value == pytest.approx(1 / 150.27)

    revert_parameters(model, engine.heat_sources, options, 1)
    assert (pump.max_power, pump.cop_rated, pump.cop_temp_ref, pump.min_load_fraction) == (3589.0, 8.5, 15.7, 0.5)
    assert pump.elec_temp_coeff == 0.0
    assert pump.hvac_mode == "heat_cool"
    assert float(model.rooms[LIVING].r_external) == pytest.approx(1 / 42.11)
    assert model.rooms[LIVING].internal_gain == pytest.approx(-944.4)
    assert float(model.rooms[ERIK_ROOM].thermal_mass) == pytest.approx(1.169e6)
    assert model.rooms[ERIK_ROOM].connections[0].r_value == pytest.approx(1 / 121.06)


def test_other_sets_are_left_alone_but_scales_are_dropped() -> None:
    options = _live_options()
    _by_name(options["rooms"], LIVING)["r_external"] = 0.01  # re-identified by hand
    _by_name(options["rooms"], ERIK_ROOM)["thermal_mass"] = 2.0e6
    assert apply_no_power_scale(options) is True
    assert _by_name(options["rooms"], LIVING)["r_external"] == 0.01
    assert _by_name(options["heat_sources"], "Living Room Heater")["max_power"] == 3589.0
    assert _by_name(options["rooms"], ERIK_ROOM)["thermal_mass"] == 2.0e6
    assert len(options[PARAMETER_HISTORY_KEY]) == 1  # no revert entry
    _no_scale_anywhere(options)
    assert NO_SCALE_MIGRATION in options[MIGRATIONS_KEY]


def test_a_stored_scale_is_dropped_after_the_marker() -> None:
    options = _live_options()
    apply_no_power_scale(options)
    options["heat_sources"][1]["power_scale"] = 0.5  # e.g. an old backup restored
    assert apply_no_power_scale(options) is True
    _no_scale_anywhere(options)
    assert drop_power_scale(options) is False


def test_new_install_gets_the_unscaled_sets_directly() -> None:
    from heatingassistant.engine.room_fits import apply_living_room_one_node_fit, apply_office_erik_fits

    options = {
        "rooms": [
            {"name": LIVING, "thermal_mass": 2.5e6, "r_external": 0.05},
            {"name": OFFICE_ROOM, "thermal_mass": 2.5e6, "r_external": 0.05},
            {"name": ERIK_ROOM, "thermal_mass": 2.5e6, "r_external": 0.05},
        ],
        "heat_sources": [
            {"name": "hp", "type": "heat_pump", "room": LIVING, "max_power": 6000.0, "hvac_mode": "heat_cool"},
            {"name": "o", "type": "electric_heater", "room": OFFICE_ROOM, "max_power": 2000.0},
            {"name": "e", "type": "electric_heater", "room": ERIK_ROOM, "max_power": 800.0},
        ],
    }
    apply_office_erik_fits(options)
    apply_living_room_one_node_fit(options)
    apply_no_power_scale(options)
    assert _by_name(options["rooms"], LIVING)["r_external"] == pytest.approx(1 / 146.45)
    assert _by_name(options["heat_sources"], "hp")["max_power"] == pytest.approx(2340.4)
    assert _by_name(options["heat_sources"], "hp")["hvac_mode"] == "heat_cool"
    assert _by_name(options["rooms"], ERIK_ROOM)["thermal_mass"] == pytest.approx(1.169e6 / 0.806)
    _no_scale_anywhere(options)
    assert NO_SCALE_MIGRATION in options[MIGRATIONS_KEY]
