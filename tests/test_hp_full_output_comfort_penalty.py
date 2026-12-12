"""Full heat-pump output and price-safe comfort penalties (12 Dec 2026)."""

from __future__ import annotations

import copy

import numpy as np
import pytest

from heatingassistant.app.actuation import (
    clamp_to_entity_limits,
    climate_hp_command,
    climate_write_payload,
)
from heatingassistant.engine.control_loop import _build_heat_sources
from heatingassistant.engine.controller.facade import HeatingMPCController
from heatingassistant.engine.heat_sources import ElectricHeater, HeatPump
from heatingassistant.engine.nmpc_ocp import (
    COMFORT_LINEAR_MARGIN,
    COMFORT_QUADRATIC_CROSSOVER_K,
    MeanOcp,
    comfort_energy_per_kelvin,
    price_safe_comfort_weights,
)
from heatingassistant.engine.room_fits import (
    LIVING_HEAT_PUMP_DATASHEET_LIMITS,
    MIGRATIONS_KEY,
    OFFSET_CEILING_MIGRATION,
    apply_living_offset_ceiling,
    measured_share_at_offset,
)
from heatingassistant.engine.thermal_model import HouseModel, Room

pytestmark = pytest.mark.unit

_DATASHEET = {
    k: v
    for k, v in LIVING_HEAT_PUMP_DATASHEET_LIMITS.items()
    if k
    in (
        "capacity_curve",
        "cop_rated_heat",
        "cop_rating_indoor",
        "cop_indoor_temp",
        "cop_approach_k_per_kw",
        "cop_aux_power",
        "min_heat",
        "cycling_degradation",
    )
}


def _living_pump_cfg(**extra):
    cfg = {
        "name": "Living Room Heater",
        "room": "Living Room",
        "type": "heat_pump",
        "max_power": 6300.0,
        "cop_rated": 5.52,
        "cop_temp_ref": 7.0,
        "elec_temp_coeff": 0.096,
        "hvac_mode": "heat_cool",
        "max_temp_offset": 5,
        "heater_entity": "climate.living_room_heatpump_heatpumpmv",
    }
    cfg.update({k: (copy.deepcopy(v)) for k, v in _DATASHEET.items()})
    cfg.update(extra)
    return cfg


def _pump(shares=True, ceiling=5.0):
    ds = dict(_DATASHEET)
    if shares:
        ds["command_share_zero"] = 0.129
        ds["command_share_full"] = measured_share_at_offset(ceiling)
    return HeatPump(
        "Living Room Heater",
        "Living Room",
        max_power=6300.0,
        cop_rated=5.52,
        cop_temp_ref=7.0,
        elec_temp_coeff=0.096,
        hvac_mode="heat_cool",
        max_temp_offset=ceiling,
        delta_sat=ceiling,
        datasheet=ds,
    )


# --- Actuation ---------------------------------------------------------


def test_missing_delta_sat_uses_configured_max_offset_not_hidden_3k():
    sources = _build_heat_sources([_living_pump_cfg()])
    pump = sources[0]
    assert pump.delta_sat == pytest.approx(5.0)


def test_explicit_delta_sat_still_wins():
    sources = _build_heat_sources([_living_pump_cfg(delta_sat=4.0)])
    assert sources[0].delta_sat == pytest.approx(4.0)


def test_full_command_maps_to_the_maximum_offset_and_has_no_flat_top():
    pump = _pump()
    assert pump.measured_actuation
    base = 25.0
    assert pump.target_temperature(1.0, base) == pytest.approx(base + 5.0)
    t75 = pump.target_temperature(0.75, base)
    t95 = pump.target_temperature(0.95, base)
    assert t75 == pytest.approx(base + 3.75)
    assert t75 < t95 < pump.target_temperature(1.0, base)
    # Readback inverts the map.
    assert pump.fraction_from_setpoint_offset(5.0) == pytest.approx(1.0)


def test_heat_at_full_command_follows_the_measured_map_not_the_datasheet_maximum():
    honest = _pump(shares=True)
    literal = _pump(shares=False)
    for t_out in (-5.0, 0.0, 5.0):
        q_honest = honest.heating_capacity(t_out)
        q_literal = literal.heating_capacity(t_out)
        assert q_honest < q_literal
        # Electrical draw at full command: share 0.302 x temperature factor x
        # P_el,max(7 C), never more than the rated maximum.
        assert honest.electrical_power(1.0, t_out) <= literal.electrical_power(1.0, t_out) + 1e-6
    assert honest.heating_capacity(0.0) < 0.8 * literal.heating_capacity(0.0)
    # About 0.86 kW electrical at 0 C, in line with the 0.5-0.9 kW measured at +3 K.
    assert 700.0 < honest.electrical_power(1.0, 0.0) < 1000.0


def test_measured_share_extrapolates_the_step_test_line():
    assert measured_share_at_offset(0.0) == pytest.approx(0.129)
    assert measured_share_at_offset(3.0) == pytest.approx(0.233)
    assert measured_share_at_offset(5.0) == pytest.approx(0.129 + 0.104 / 3.0 * 5.0)
    assert measured_share_at_offset(100.0) == pytest.approx(1.0)


def test_setpoint_is_limited_by_the_entity_reported_max_temp_only():
    pump = _pump()
    out = climate_hp_command(pump, 1.0, 27.0, 0.0, ["off", "heat", "heat_cool"], 16.0, 31.0)
    assert out == {"hvac_mode": "heat_cool", "temperature": 31.0}
    # Without a reported limit the offset is not cut (no built-in constant).
    out = climate_hp_command(pump, 1.0, 27.0, 0.0, ["heat_cool"])
    assert out["temperature"] == pytest.approx(32.0)
    # Another device range is honoured as reported.
    out = climate_hp_command(pump, 1.0, 27.0, 0.0, ["heat_cool"], 10.0, 30.0)
    assert out["temperature"] == pytest.approx(30.0)
    assert clamp_to_entity_limits(12.0, 16.0, 31.0) == 16.0
    assert clamp_to_entity_limits(20.0, None, "bad") == 20.0
    assert clamp_to_entity_limits(20.0, 25.0, 18.0) == 20.0


def test_write_payload_passes_entity_limits():
    pump = _pump()
    out = climate_write_payload(
        pump,
        1.0,
        enabled=True,
        internal_temp=26.5,
        outdoor_temp=0.0,
        room_temp=24.0,
        room_setpoint=26.0,
        supported_modes=["heat_cool"],
        min_temp=16.0,
        max_temp=31.0,
    )
    assert out["temperature"] == pytest.approx(31.0)
    # Off at zero command, cooling stays below the reading.
    assert climate_write_payload(
        pump, 0.0, enabled=True, internal_temp=26.0, outdoor_temp=0.0,
        room_temp=24.0, room_setpoint=26.0, max_temp=31.0,
    ) == {"hvac_mode": "off"}
    cool = climate_write_payload(
        pump, -0.5, enabled=True, internal_temp=26.0, outdoor_temp=0.0,
        room_temp=28.0, room_setpoint=26.0, supported_modes=["heat_cool"],
        min_temp=16.0, max_temp=31.0,
    )
    assert 16.0 <= cool["temperature"] < 26.0


# --- Migration ----------------------------------------------------------


def _options():
    pump = _living_pump_cfg()
    active = {
        "rooms": {"Living Room": {"thermal_mass": 2.0e8}},
        "sources": {
            "Living Room Heater": {
                "room": "Living Room",
                "kind": "HeatPump",
                "heat_pump": {
                    "max_power": 6300.0,
                    "cop_rated": 5.52,
                    "cop_temp_ref": 7.0,
                    "datasheet": copy.deepcopy(_DATASHEET),
                },
            }
        },
        "source": "datasheet-pump-2026-12-10",
    }
    return {
        "heat_sources": [pump],
        "estimated_params": {"active": copy.deepcopy(active), "history": [], **copy.deepcopy(active)},
        MIGRATIONS_KEY: ["living_datasheet_pump_2026-12-10"],
    }


def test_offset_ceiling_migration_adds_measured_shares_once_with_revert():
    options = _options()
    assert apply_living_offset_ceiling(options) is True
    pump = options["heat_sources"][0]
    assert pump["command_share_zero"] == pytest.approx(0.129)
    assert pump["command_share_full"] == pytest.approx(measured_share_at_offset(5.0))
    snap = options["estimated_params"]
    ds = snap["active"]["sources"]["Living Room Heater"]["heat_pump"]["datasheet"]
    assert ds["command_share_full"] == pytest.approx(measured_share_at_offset(5.0))
    assert ds["capacity_curve"] == _DATASHEET["capacity_curve"]
    prev = snap["history"][0]["sources"]["Living Room Heater"]["heat_pump"]["datasheet"]
    assert "command_share_full" not in prev
    assert OFFSET_CEILING_MIGRATION in options[MIGRATIONS_KEY]
    before = copy.deepcopy(options)
    assert apply_living_offset_ceiling(options) is False
    assert options == before


def test_offset_ceiling_migration_keeps_existing_shares():
    options = _options()
    options["heat_sources"][0]["command_share_zero"] = 0.1
    options["heat_sources"][0]["command_share_full"] = 0.4
    assert apply_living_offset_ceiling(options) is True
    assert options["heat_sources"][0]["command_share_full"] == 0.4


# --- Comfort penalties --------------------------------------------------


def _one_room(capacity=2.0e8, r_external=0.00683):
    room = Room("living_room", capacity, r_external, temperature=24.0, setpoint=26.0, comfort_offset=1.0)
    model = HouseModel([room])
    pump = HeatPump(
        "hp",
        "living_room",
        max_power=6300.0,
        cop_rated=5.52,
        cop_temp_ref=7.0,
        elec_temp_coeff=0.096,
        hvac_mode="heat",
        max_temp_offset=5.0,
        delta_sat=5.0,
        datasheet={**_DATASHEET, "command_share_zero": 0.129, "command_share_full": measured_share_at_offset(5.0)},
    )
    return model, [pump]


def _ocp(model, sources, *, price, rho=250.0, rho_lin=100.0, w=250.0, t_min=25.0, horizon_h=1.0, x_offset=0.0):
    ctrl = HeatingMPCController(
        model,
        sources,
        mpc_mode="nmpc",
        horizon=4,
        dt=900.0,
        nmpc_period=900.0,
        nmpc_fast_substeps=1,
        nmpc_horizon_h=horizon_h,
        tracking_weight=0.0,
        energy_weight=0.0,
        energy_price_weight=w,
        input_rate_of_movement_penalty=0.0,
        soft_constraint_weight=rho,
        soft_constraint_linear_weight=rho_lin,
        terminal_weight=1.0,
    )
    sde = ctrl._control_system
    timing = ctrl.timing
    d_fast = [sde.disturbance_vector(0.0, {"living_room": 0.0}) for _ in range(timing.n_fast)]
    x0 = np.array(ctrl._ekf.x_hat, dtype=float)
    x0[0] += x_offset
    ocp = MeanOcp(
        sde,
        sources,
        timing,
        x0,
        np.zeros(len(sources)),
        d_fast,
        t_min=np.array([t_min]),
        t_max=np.array([t_min + 2.0]),
        rho=ctrl._band_weights,
        rho_lin=ctrl._band_linear_weights,
        s_rom=ctrl._input_rate_weights,
        energy_price_weight=w,
        price_slow=np.full(timing.n_slow, price),
    )
    return ocp, sde


def test_linear_and_quadratic_terms_are_both_in_the_cost():
    model, sources = _one_room(capacity=5.0e6)
    ocp, _ = _ocp(model, sources, price=0.0, w=0.0, rho=10.0, rho_lin=7.0)
    # No price: configured linear stays, quadratic lifted to rho_lin / crossover.
    assert ocp.rho_lin[0] == pytest.approx(7.0)
    assert ocp.rho[0] == pytest.approx(max(10.0, 7.0 / COMFORT_QUADRATIC_CROSSOVER_K))
    u = np.zeros(ocp.n * ocp.nu)
    total, _, air = ocp.roll(u)
    viol = np.maximum(0.0, 25.0 - np.asarray(air)[:, 0])
    assert np.all(viol > 0.0)
    expected = float(np.sum(ocp.rho[0] * viol**2 + ocp.rho_lin[0] * viol))
    assert total == pytest.approx(expected, rel=1e-9)


def test_small_violation_costs_more_than_the_energy_that_removes_it():
    model, sources = _one_room()
    price = 4.0  # DKK/kWh, above any price seen on the Living Room horizon
    ocp, sde = _ocp(model, sources, price=price)
    e_k = comfort_energy_per_kelvin(sde, sources, [0.0])[0]
    # Marginal energy cost of 1 K of correction at one step.
    energy_cost_per_k = 250.0 * price * e_k
    small = 0.05  # K
    violation_cost = ocp.rho_lin[0] * small + ocp.rho[0] * small**2
    assert violation_cost > energy_cost_per_k * small
    assert ocp.rho_lin[0] == pytest.approx(COMFORT_LINEAR_MARGIN * energy_cost_per_k)
    # Quadratic dominates above the crossover.
    big = 2.0
    assert ocp.rho[0] * big**2 > ocp.rho_lin[0] * big


def test_gradient_with_linear_term_matches_finite_difference():
    model, sources = _one_room(capacity=5.0e6)
    ocp, _ = _ocp(model, sources, price=2.0, horizon_h=1.0)
    u = np.linspace(0.1, 0.4, ocp.n * ocp.nu)
    analytic = ocp.jac(u)
    numeric = np.zeros_like(analytic)
    step = 1e-6
    for index in range(u.size):
        up = u.copy()
        down = u.copy()
        up[index] += step
        down[index] -= step
        numeric[index] = (ocp.cost(up) - ocp.cost(down)) / (2.0 * step)
    np.testing.assert_allclose(analytic, numeric, rtol=1e-4, atol=1e-3)


def test_price_safe_weights_keep_larger_configured_values():
    rho, rho_lin = price_safe_comfort_weights(
        np.array([1.0e6]), np.array([5.0e5]), np.array([0.1]), 250.0, 3.0
    )
    assert rho_lin[0] == 5.0e5
    assert rho[0] == 1.0e6
    rho, rho_lin = price_safe_comfort_weights(np.array([1.0]), np.array([1.0]), np.array([2.0]), 250.0, 3.0)
    assert rho_lin[0] == pytest.approx(1.5 * 250.0 * 3.0 * 2.0)
    assert rho[0] == pytest.approx(rho_lin[0] / 0.5)


def test_energy_per_kelvin_uses_room_capacity_and_lowest_cop():
    model, sources = _one_room(capacity=3.6e6)
    ocp, sde = _ocp(model, sources, price=1.0)
    e = comfort_energy_per_kelvin(sde, sources, [-5.0, 5.0])[0]
    cop = min(sources[0].heating_capacity(t) / sources[0].electrical_power(1.0, t) for t in (-5.0, 5.0))
    assert e == pytest.approx(1.0 / cop)


def test_plan_does_not_coast_just_outside_the_band_to_save_money():
    # Room starts 0.2 K below the band at a high price.  With only the old
    # quadratic penalty (250) the plan leaves that violation (0.2 K costs 10
    # per step, full power about 215); with the price-safe linear term it heats.
    model, sources = _one_room(capacity=5.0e6, r_external=0.05)
    ocp, _ = _ocp(model, sources, price=4.0, x_offset=0.8, horizon_h=1.0)
    old, _ = _ocp(model, sources, price=4.0, x_offset=0.8, horizon_h=1.0)
    old.rho = old.rho_configured.copy()
    old.rho_lin = np.zeros_like(old.rho_lin)
    from heatingassistant.engine.nmpc_ocp import solve_mean_ocp

    new_plan = solve_mean_ocp(ocp, np.zeros(ocp.n * ocp.nu), timeout_s=30.0)["u_star"]
    old_plan = solve_mean_ocp(old, np.zeros(old.n * old.nu), timeout_s=30.0)["u_star"]
    def violations(problem, plan):
        _, _, air = problem.roll(np.asarray(plan).reshape(-1))
        return np.maximum(0.0, 25.0 - np.asarray(air)[:, 0])

    v_new = violations(ocp, new_plan)
    v_old = violations(old, old_plan)
    # Price-only trade-off: the old plan stays slightly outside the band.
    assert float(np.max(v_old[1:])) > 0.02
    # The new plan leaves the band violated only where it cannot help it
    # (the first step) and is back inside from the second step on.
    assert float(np.max(v_new[1:])) < 0.005


def test_inside_the_band_price_drives_the_plan():
    model, sources = _one_room(capacity=5.0e6, r_external=0.05)
    # Room well inside the band (start 25.0 + 1.0 offset = 26 C for band 25-27).
    ocp, _ = _ocp(model, sources, price=4.0, x_offset=2.0, horizon_h=1.0)
    from heatingassistant.engine.nmpc_ocp import solve_mean_ocp

    plan = solve_mean_ocp(ocp, np.zeros(ocp.n * ocp.nu), timeout_s=30.0)["u_star"]
    assert float(np.max(plan)) < 0.05
