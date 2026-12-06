"""Heat-pump minimum load (command floor) and the Living Room one-node migration."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from heatingassistant.engine.controller import HouseThermalSDE
from heatingassistant.engine.heat_sources import HeatPump
from heatingassistant.engine.nmpc_ocp import electrical_dPdu, electrical_w
from heatingassistant.engine.parameter_lifecycle import (
    PARAMETER_HISTORY_KEY,
    _source_snapshot,
    restore_estimated_parameters,
    revert_parameters,
)
from heatingassistant.engine.room_fits import (
    LIVING_FIT,
    LIVING_HEAT_PUMP,
    LIVING_HEAT_PUMP_SCALED,
    LIVING_MIGRATION,
    MIGRATIONS_KEY,
    apply_living_room_one_node_fit,
)
from heatingassistant.engine.thermal_model import HouseModel, Room

# --- Mirra's physical pump (include/dtb_hp.h), in Python, as the reference ---------


def _mirra_q_part_w(t_out: float, e: float, q7_kw: float = 2.35) -> float:
    """Mirra heat [W] at electric-power share e (command share m + (1-m) u)."""
    lift0 = (20.0 - 7.0) + 11.0
    p_max = ((2 * 3.87 * q7_kw + lift0) ** 2 - lift0**2) / (4 * 3.87 * 0.629 * 293.15)
    if t_out >= 5.0:
        defrost = 1.0
    elif t_out <= -7.0:
        defrost = 0.8
    else:
        defrost = 0.8 + 0.2 * (t_out + 7.0) / 12.0
    lift = (20.0 - t_out) + 11.0
    c = e * defrost * p_max * 0.629 * 293.15
    return 1000.0 * (-lift + math.sqrt(lift * lift + 4 * 3.87 * c)) / (2 * 3.87)


def _pump(floor: float = 0.5, **kw) -> HeatPump:
    """Mirra's SWD-692 pump (3589 W, COP 8.5 at 15.7 degC)."""
    params = dict(LIVING_HEAT_PUMP_SCALED)
    params.pop("min_load_fraction")
    params.update(kw)
    return HeatPump("Living Room Heater", "Living Room", hvac_mode="heat", min_load_fraction=floor, **params)


# --- the pump model ------------------------------------------------------------------


def test_zero_floor_is_the_old_model_exactly():
    old = _pump(0.0)
    for t in (-10.0, 0.0, 7.0):
        for u in (0.0, 0.3, 1.0):
            full = old.thermal_power(1.0, t)
            assert old.thermal_power(u, t) == full * u
    assert old.elec_offset_heat == 0.0


def test_command_zero_still_delivers_the_floor_share():
    hp = _pump(0.5)
    for t in (-5.0, 3.0, 10.0):
        full = hp.thermal_power(1.0, t)
        assert hp.thermal_power(0.0, t) == pytest.approx(0.5 * full)
        assert hp.thermal_power(0.5, t) == pytest.approx(0.75 * full)
        assert hp.thermal_power(-0.3, t) == pytest.approx(0.5 * full)  # no cooling in heat mode


def test_heat_is_command_times_max_electric_power_times_cop():
    hp = _pump(0.5)
    t = 4.0
    cop = hp.cop(t)
    expected = hp._electric_max * cop * (0.5 + 0.5 * 0.4)
    assert hp.thermal_power(0.4, t) == pytest.approx(expected, rel=1e-3)


def test_cop_and_heat_rise_with_outdoor_temperature_and_power_draw_does_not():
    hp = _pump(0.5)
    temps = [-10.0, -5.0, 0.0, 5.0, 10.0]
    cops = [hp.cop(t) for t in temps]
    assert cops == sorted(cops) and cops[0] > 1.0
    heats = [hp.thermal_power(0.5, t) for t in temps]
    assert heats == sorted(heats)
    elec = electrical_w([hp], np.array([0.5]))
    assert elec == pytest.approx(hp._electric_max * 0.75)  # no outdoor-temperature term


def test_electric_draw_has_an_offset_at_command_zero():
    hp = _pump(0.5)
    assert hp.elec_offset_heat == pytest.approx(0.5 * hp._electric_max)
    assert hp.elec_per_unit_heat == pytest.approx(0.5 * hp._electric_max)
    assert electrical_w([hp], np.array([0.0])) == pytest.approx(0.5 * hp._electric_max)
    assert electrical_w([hp], np.array([1.0])) == pytest.approx(hp._electric_max)
    assert electrical_dPdu([hp], np.array([0.3]))[0] == pytest.approx(0.5 * hp._electric_max)


def test_floor_applies_when_heating_in_heat_and_cool_mode():
    """A heat-and-cool pump still has the minimum load on the heating side."""
    hp = HeatPump(
        "x", "r", max_power=3589.0, cop_rated=8.5, cop_temp_ref=15.7, hvac_mode="heat_cool", min_load_fraction=0.5
    )
    assert hp.command_floor == 0.5
    full = hp.thermal_power(1.0, 5.0)
    assert hp.thermal_power(0.0, 5.0) == pytest.approx(0.5 * full)
    assert hp.thermal_power(0.5, 5.0) == pytest.approx(0.75 * full)
    # Cooling commands are unchanged: no floor, negative heat.
    assert hp.thermal_power(-0.5, 5.0) < 0.0
    assert hp.thermal_power(-1.0, 5.0) == pytest.approx(-hp._q_cool_const)


def test_display_power_follows_the_floor_and_ignores_the_scale():
    hp = _pump(0.5)
    t = 5.0
    assert hp.display_thermal_power(0.0, t) == pytest.approx(0.5 * hp.rated_heating_capacity(t))
    assert hp.configured_display_power(1.0, t) == pytest.approx(hp.rated_heating_capacity(t))


def test_power_fraction_inverse_delivers_the_requested_share():
    hp = _pump(0.5)
    for share in (0.5, 0.75, 1.0):
        u = hp.control_for_power_fraction(share, 5.0)
        assert hp.thermal_power(u, 5.0) == pytest.approx(share * hp.thermal_power(1.0, 5.0))
    assert hp.control_for_power_fraction(0.2, 5.0) == 0.0  # below the floor: lowest command


def test_heat_curve_is_close_to_mirras_pump_over_the_operating_range():
    """Against Mirra's physical pump, exact part-load solution, on the recorded range.

    Mirra's COP also rises at part load; a map linear in the command holds that only
    approximately: within 15 % from -3 to 12 degC at commands 0 to 1, and the heat
    averaged over typical commands within 5 %.
    """
    hp = _pump(0.5)
    ratios = []
    for t in range(-3, 13, 3):
        for u in (0.0, 0.25, 0.5, 0.75, 1.0):
            e = 0.5 + 0.5 * u
            mirra = _mirra_q_part_w(float(t), e)
            got = hp.thermal_power(u, float(t))
            assert got == pytest.approx(mirra, rel=0.15)
            ratios.append(got / mirra)
    assert float(np.mean(ratios)) == pytest.approx(1.0, abs=0.05)
    # full-load electric power matches Mirra's pump (0.42 kW)
    assert hp._electric_max == pytest.approx(422.0, rel=0.01)


# --- the planner and the Kalman filter ------------------------------------------------


def _one_room_sde(floor: float):
    room = Room(name="lr", thermal_mass=200e6, r_external=1 / 42.11, temperature=22.0, setpoint=22.0, internal_gain=-944.4)
    model = HouseModel([room])
    hp = HeatPump(
        "hp", "lr", max_power=3589.0, cop_rated=8.5, cop_temp_ref=15.7, hvac_mode="heat", min_load_fraction=floor
    )
    return HouseThermalSDE(model, [hp], dt=900.0), hp


def test_planner_gain_is_the_slope_and_matches_a_numerical_derivative():
    sde, hp = _one_room_sde(0.5)
    d = sde.disturbance_vector(3.0, {})
    x = np.array([22.0, 0.0])
    p = np.array([])
    u0 = np.array([0.4])
    analytic = sde.dfdu(x, u0, d, p, 0.0)
    eps = 1e-6
    numeric = (sde.f(x, u0 + eps, d, p, 0.0) - sde.f(x, u0 - eps, d, p, 0.0)) / (2 * eps)
    assert analytic[0, 0] == pytest.approx(numeric[0], rel=1e-6)
    g_u = sde._build_G_u(3.0)
    assert g_u[0, 0] == pytest.approx((hp.thermal_power(1.0, 3.0) - hp.thermal_power(0.0, 3.0)) / 200e6)


def test_equilibrium_command_accounts_for_the_heat_at_command_zero():
    sde, hp = _one_room_sde(0.5)
    t_out = 5.0  # inside the command range now the pump is unscaled
    d = sde.disturbance_vector(t_out, {})
    x = np.array([22.0, 0.0])
    p = np.array([])
    u_eq = sde.compute_u_eq(x, d, p, 0.0)
    drift = sde.f(x, u_eq, d, p, 0.0)
    assert 0.0 < u_eq[0] < 1.0  # the floor covers part of the load
    assert drift[0] == pytest.approx(0.0, abs=1e-12)
    # A command that is not needed (warm outdoors) clips at 0, never below.
    d_warm = sde.disturbance_vector(21.0, {})
    assert sde.compute_u_eq(x, d_warm, p, 0.0)[0] == 0.0


def test_zero_floor_planner_is_unchanged():
    sde, hp = _one_room_sde(0.0)
    d = sde.disturbance_vector(3.0, {})
    x = np.array([22.0, 0.0])
    assert sde.dfdu(x, np.array([0.4]), d, np.array([]), 0.0)[0, 0] == pytest.approx(
        hp.thermal_power(1.0, 3.0) / 200e6
    )


# --- the migration ---------------------------------------------------------------------

NOVEMBER_ROOM = {"thermal_mass": 13293529.957768452, "r_external": 0.009081036045610804, "setpoint": 22.0}


def _options(room=None, mode="heat", snapshot="november"):
    options = {
        "rooms": [dict(name="Living Room", **(room or NOVEMBER_ROOM)), {"name": "Office", "thermal_mass": 8e6, "r_external": 0.03}],
        "heat_sources": [
            {"name": "Living Room Heater", "type": "heat_pump", "room": "Living Room", "max_power": 6760.0, "hvac_mode": mode}
        ],
        "input_rate_of_movement_penalty": 10.0,
    }
    options["rooms"][0].update(
        {"input_rate_of_movement_penalty": 200.0, "soft_constraint_weight": 250.0, "soft_constraint_linear_weight": 100.0, "tracking_weight": 0.0}
    )
    if snapshot == "november":
        active = {
            "rooms": {"Living Room": {**NOVEMBER_ROOM, "internal_gain": 1550.0, "solar_scale": 0.179, "is_estimated": True}},
            "sources": {"Living Room Heater": {}},
            "connections": {},
        }
        options["estimated_params"] = {"active": active, "history": [], "rooms": active["rooms"], "sources": active["sources"], "connections": {}}
        options[PARAMETER_HISTORY_KEY] = [dict(active)]
    return options


def test_migration_moves_the_living_room_once_and_keeps_the_weights():
    options = _options()
    assert apply_living_room_one_node_fit(options) is True
    room = options["rooms"][0]
    assert room["thermal_mass"] == 200e6
    assert room["r_external"] == pytest.approx(1 / 146.45)
    assert (room["input_rate_of_movement_penalty"], room["soft_constraint_weight"], room["soft_constraint_linear_weight"], room["tracking_weight"]) == (200.0, 250.0, 100.0, 0.0)
    pump = options["heat_sources"][0]
    assert pump["min_load_fraction"] == 0.7201 and "power_scale" not in pump
    assert pump["elec_temp_coeff"] == 0.08079
    active = options["estimated_params"]["active"]
    living = active["rooms"]["Living Room"]
    assert (living["internal_gain"], living["solar_scale"]) == (82.7, 2.207)
    assert active["sources"]["Living Room Heater"]["heat_pump"]["min_load_fraction"] == 0.7201
    assert "power_scale" not in active["sources"]["Living Room Heater"]
    assert options["rooms"][1]["thermal_mass"] == 8e6  # other rooms untouched
    assert LIVING_MIGRATION in options[MIGRATIONS_KEY]
    before = copy.deepcopy(options)
    assert apply_living_room_one_node_fit(options) is False
    assert options == before


def test_migration_history_entry_restores_the_november_room_and_pump():
    options = _options()
    apply_living_room_one_node_fit(options)
    hist = options[PARAMETER_HISTORY_KEY]
    assert hist[0]["rooms"]["Living Room"]["thermal_mass"] == 200e6
    old = hist[1]
    assert old["rooms"]["Living Room"]["internal_gain"] == 1550.0
    assert "power_scale" not in old["sources"]["Living Room Heater"]
    assert old["sources"]["Living Room Heater"]["heat_pump"]["min_load_fraction"] == 0.0
    # Revert through the real path: the pump goes back too.
    room = Room(name="Living Room", thermal_mass=200e6, r_external=1 / 42.11, temperature=22.0, setpoint=22.0)
    model = HouseModel([room])
    pump = HeatPump("Living Room Heater", "Living Room", max_power=3589.0, cop_rated=8.5, cop_temp_ref=15.7, hvac_mode="heat", min_load_fraction=0.5)
    revert_parameters(model, [pump], options, 1)
    assert pump.min_load_fraction == 0.0
    assert pump.max_power == 6760.0
    assert model.rooms["Living Room"].thermal_mass == pytest.approx(NOVEMBER_ROOM["thermal_mass"])
    assert model.rooms["Living Room"].internal_gain == 1550.0


def test_restore_applies_the_stored_pump_model_by_name():
    options = _options()
    apply_living_room_one_node_fit(options)
    room = Room(name="Living Room", thermal_mass=1e6, r_external=0.05, temperature=22.0, setpoint=22.0)
    pump = HeatPump("Living Room Heater", "Living Room", max_power=6760.0, hvac_mode="heat")
    restore_estimated_parameters(HouseModel([room]), [pump], options["estimated_params"])
    assert (pump.max_power, pump.cop_rated, pump.cop_temp_ref, pump.min_load_fraction) == (2340.4, 5.859, 7.0, 0.7201)
    assert pump.elec_temp_coeff == pytest.approx(0.08079)
    assert pump.thermal_power(0.0, 5.0) == pytest.approx(0.7201 * pump.thermal_power(1.0, 5.0))
    snap = _source_snapshot([pump])["Living Room Heater"]
    assert snap["heat_pump"]["min_load_fraction"] == 0.7201
    assert snap["heat_pump"]["elec_temp_coeff"] == pytest.approx(0.08079)
    assert "power_scale" not in snap


def test_migration_skips_a_room_someone_else_changed():
    options = _options(room={"thermal_mass": 4.2e6, "r_external": 0.02, "setpoint": 22.0}, snapshot=None)
    assert apply_living_room_one_node_fit(options) is True  # marked done, nothing written
    assert options["rooms"][0]["thermal_mass"] == 4.2e6
    assert "min_load_fraction" not in options["heat_sources"][0]
    assert LIVING_MIGRATION in options[MIGRATIONS_KEY]


def test_migration_waits_for_cool_only_and_runs_from_the_placeholder():
    cool = _options(mode="cool")
    assert apply_living_room_one_node_fit(cool) is False and MIGRATIONS_KEY not in cool
    placeholder = _options(room={"thermal_mass": 2.5e6, "r_external": 0.05}, snapshot=None)
    assert apply_living_room_one_node_fit(placeholder) is True
    assert placeholder["rooms"][0]["thermal_mass"] == 200e6
    assert placeholder["estimated_params"]["history"][0]["rooms"]["Living Room"]["thermal_mass"] == 2.5e6


def test_live_farum_set_migrates_from_heat_cool():
    """Exact values the Home Assistant agent read on the live install of 2026.12.3.

    Room config is the stock Large-room preset (9 MJ/K, 0.05 K/W), not the
    November capacity, because ``apply_living_room_fit`` never wrote the
    snapshot back onto the room list. The snapshot still has the November
    gains. The pump is heat-and-cool, 6760 W, COP 5.2 at 7 degC, with no
    ``min_load_fraction`` key. A new install now gets the meter fit.
    """

    options = {
        "rooms": [
            {
                "name": "Living Room",
                "thermal_mass": 9_000_000.0,
                "r_external": 0.05,
                "setpoint": 22.0,
                "input_rate_of_movement_penalty": 200.0,
                "soft_constraint_weight": 250.0,
                "soft_constraint_linear_weight": 100.0,
                "tracking_weight": 0.0,
            }
        ],
        "heat_sources": [
            {
                "name": "Living Room Heater",
                "type": "heat_pump",
                "room": "Living Room",
                "max_power": 6760.0,
                "cop_rated": 5.2,
                "cop_temp_ref": 7.0,
                "hvac_mode": "heat_cool",
            }
        ],
    }
    active = {
        "rooms": {
            "Living Room": {
                "thermal_mass": 13_293_529.957768452,
                "r_external": 0.009081036045610804,
                "internal_gain": 1550.0,
                "solar_scale": 0.179,
                "is_estimated": True,
            }
        },
        "sources": {"Living Room Heater": {}},
        "connections": {},
        "source": "holdout-2026-11-08-12",
    }
    options["estimated_params"] = {
        "active": active,
        "history": [{"rooms": {"Living Room": {"thermal_mass": 2.8e8, "r_external": 0.0035}}, "source": "26 Sep"}],
        "rooms": active["rooms"],
        "sources": active["sources"],
        "connections": {},
    }
    options[PARAMETER_HISTORY_KEY] = [{"rooms": {"Living Room": {"thermal_mass": 2.8e8}}, "source": "26 Sep"}]

    assert apply_living_room_one_node_fit(options) is True
    room = options["rooms"][0]
    assert room["thermal_mass"] == 200e6
    assert room["r_external"] == pytest.approx(1 / 146.45)
    assert (room["input_rate_of_movement_penalty"], room["tracking_weight"]) == (200.0, 0.0)
    pump = options["heat_sources"][0]
    assert pump["hvac_mode"] == "heat_cool"  # mode is left alone
    assert pump["min_load_fraction"] == LIVING_HEAT_PUMP["min_load_fraction"]
    assert "power_scale" not in pump
    assert pump["max_power"] == LIVING_HEAT_PUMP["max_power"]
    living = options["estimated_params"]["active"]["rooms"]["Living Room"]
    assert (living["internal_gain"], living["solar_scale"]) == (LIVING_FIT["internal_gain"], 2.207)
    assert LIVING_MIGRATION in options[MIGRATIONS_KEY]

    hist = options[PARAMETER_HISTORY_KEY]
    old = hist[1]
    assert old["rooms"]["Living Room"]["internal_gain"] == 1550.0
    assert old["rooms"]["Living Room"]["thermal_mass"] == pytest.approx(13_293_529.957768452)
    prev_pump = old["sources"]["Living Room Heater"]
    assert "power_scale" not in prev_pump
    assert prev_pump["heat_pump"]["max_power"] == 6760.0
    assert prev_pump["heat_pump"]["cop_rated"] == 5.2
    assert prev_pump["heat_pump"]["cop_temp_ref"] == 7.0
    assert prev_pump["heat_pump"]["min_load_fraction"] == 0.0
    assert prev_pump["heat_pump"]["hvac_mode"] == "heat_cool"

    model = HouseModel(
        [Room(name="Living Room", thermal_mass=200e6, r_external=1 / 42.11, temperature=22.0, setpoint=22.0)]
    )
    hp = HeatPump(
        "Living Room Heater",
        "Living Room",
        max_power=3589.0,
        cop_rated=8.5,
        cop_temp_ref=15.7,
        hvac_mode="heat",
        min_load_fraction=0.5,
    )
    revert_parameters(model, [hp], options, 1)
    assert hp.hvac_mode == "heat_cool"
    assert hp.max_power == 6760.0
    assert hp.cop_rated == 5.2
    assert hp.cop_temp_ref == 7.0
    assert hp.min_load_fraction == 0.0
    assert model.rooms["Living Room"].thermal_mass == pytest.approx(13_293_529.957768452)
    assert model.rooms["Living Room"].internal_gain == 1550.0

    # A later start with the marker already present must not run again,
    # even if the room were still on the Large-room preset (a wrong mark
    # on another install).
    again = {
        "rooms": [{"name": "Living Room", "thermal_mass": 9_000_000.0, "r_external": 0.05}],
        "heat_sources": [
            {"name": "Living Room Heater", "type": "heat_pump", "room": "Living Room", "max_power": 6760.0, "hvac_mode": "heat_cool"}
        ],
        MIGRATIONS_KEY: [LIVING_MIGRATION],
    }
    assert apply_living_room_one_node_fit(again) is False
    assert again["rooms"][0]["thermal_mass"] == 9_000_000.0
    assert "min_load_fraction" not in again["heat_sources"][0]


# --- end to end through both planners ---------------------------------------------------


def _migrated_pump() -> HeatPump:
    from heatingassistant.engine.control_loop import _build_heat_sources

    options = _options()
    apply_living_room_one_node_fit(options)
    (pump,) = _build_heat_sources(options["heat_sources"])
    assert isinstance(pump, HeatPump) and pump.min_load_fraction == 0.7201
    return pump


def _living_room(temperature: float) -> Room:
    return Room(
        name="Living Room",
        thermal_mass=200e6,
        r_external=1 / 146.45,
        temperature=temperature,
        setpoint=22.0,
        internal_gain=82.7,
        solar_scale=2.207,
        comfort_offset=2.0,
    )


def test_linear_planner_heats_more_when_cold_than_when_warm():
    from datetime import datetime, timezone

    from heatingassistant.engine.controller import HeatingMPCController

    pump = _migrated_pump()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    def command(temperature: float, outdoor: float) -> float:
        ctrl = HeatingMPCController(
            HouseModel([_living_room(temperature)]), [pump], horizon=8, dt=900.0, mpc_mode="linear"
        )
        return float(ctrl.compute(outdoor_temp=outdoor, solar_gains={"Living Room": 0.0}, now=now)[pump.name])

    cold, warm = command(18.0, -2.0), command(25.0, 15.0)
    assert 0.0 <= warm < cold <= 1.0


def test_nonlinear_planner_solves_with_a_minimum_load_pump():
    from datetime import datetime, timezone

    from heatingassistant.engine.controller import HeatingMPCController

    pump = _migrated_pump()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    plans = {}
    for label, temperature, outdoor in (("cold", 18.0, -2.0), ("warm", 25.0, 15.0)):
        ctrl = HeatingMPCController(
            HouseModel([_living_room(temperature)]),
            [pump],
            horizon=4,
            dt=900.0,
            mpc_mode="nmpc",
            nmpc_fast_substeps=1,
            nmpc_horizon_h=1.0,
        )
        plans[label] = ctrl.solve_nmpc(outdoor_temp=outdoor, now=now, timeout_s=20.0, maxiter=60)
    cold = np.asarray(plans["cold"]["u_star"], dtype=float)
    warm = np.asarray(plans["warm"]["u_star"], dtype=float)
    assert np.all(cold >= -1e-9) and np.all(cold <= 1.0 + 1e-9)
    assert float(cold.max()) > float(warm.max()) or float(warm.max()) <= 1e-6
