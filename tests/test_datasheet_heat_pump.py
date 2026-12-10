"""Datasheet heat-pump model (capacity curve and load-dependent COP).

Numbers are the Mitsubishi MSZ-LN25VG + MUZ-LN25VGHZ documentation: 6.3 kW
maximum and 3.2 kW nominal heat, 3.2 kW kept to -15 C, 1.0 kW minimum, COP
5.52 at 3.2 kW and 7 C, SCOP 5.2 (average climate).
"""

from __future__ import annotations

import numpy as np
import pytest

from heatingassistant.engine.control_loop import _datasheet_cfg
from heatingassistant.engine.heat_sources.datasheet_hp import DatasheetHeatPumpModel
from heatingassistant.engine.heat_sources.heat_pump import HeatPump
from heatingassistant.engine.parameter_lifecycle import (
    _apply_heat_pump_models,
    _source_snapshot,
)

CURVE = [[-25.0, 2300.0], [-15.0, 3200.0], [7.0, 6300.0]]
DATASHEET = {
    "capacity_curve": CURVE,
    "cop_rated_heat": 3200.0,
    "cop_rating_indoor": 20.0,
    "cop_indoor_temp": 24.0,
    "cop_approach_k_per_kw": 8.137,
    "cop_aux_power": 113.9,
    "min_heat": 1000.0,
    "cycling_degradation": 0.25,
}


def _pump(**overrides) -> HeatPump:
    ds = dict(DATASHEET, **overrides)
    return HeatPump(
        "Living Room Heater", "Living Room", max_power=6300.0, cop_rated=5.52,
        cop_temp_ref=7.0, hvac_mode="heat_cool", cooling_cop=2.9, datasheet=ds,
    )


def _model(indoor: float = 20.0) -> DatasheetHeatPumpModel:
    return DatasheetHeatPumpModel(
        CURVE, cop_rated=5.52, cop_rated_heat=3200.0, indoor_temp=indoor,
    )


def test_cop_anchor_and_shape() -> None:
    m = _model()
    assert m.cop(3200.0, 7.0) == pytest.approx(5.52, rel=1e-9)
    # Falls toward maximum output and toward very low load, peaks in between.
    loads = [300.0, 600.0, 1000.0, 1600.0, 3200.0, 6300.0]
    cops = [m.cop(q, 7.0) for q in loads]
    peak = int(np.argmax(cops))
    assert 0 < peak < len(loads) - 1
    assert cops[0] < cops[2] < cops[peak]
    assert cops[-1] < cops[-2] < cops[peak]
    # Colder outside: lower COP at the same heat.
    assert m.cop(2000.0, -10.0) < m.cop(2000.0, 0.0) < m.cop(2000.0, 7.0)


def test_scop_average_climate_matches_datasheet() -> None:
    """EN 14825 average climate, Pdesignh 3.2 kW at -10 C, indoor 20 C."""
    m = _model()
    tj = np.arange(-10, 16)
    hours = np.array([1, 25, 23, 24, 27, 68, 91, 89, 165, 173, 240, 280, 320, 357,
                      356, 303, 330, 326, 348, 335, 315, 215, 169, 151, 105, 74.0])
    load = 3200.0 * (tj - 16) / (-10 - 16)
    heat = np.minimum(load, [m.q_max(t) for t in tj])
    power = np.array([m.p_el(q, t) for q, t in zip(heat, tj)])
    scop_on = (load * hours).sum() / ((power * hours).sum() + ((load - heat) * hours).sum())
    assert scop_on == pytest.approx(5.2, abs=0.02)


def test_capacity_curve_follows_outdoor_forecast() -> None:
    hp = _pump()
    forecast = [10.0, 7.0, 0.0, -15.0, -20.0, -25.0, -30.0]
    caps = [hp.heating_capacity(t) for t in forecast]
    assert caps[0] == pytest.approx(6300.0)
    assert caps[1] == pytest.approx(6300.0)
    assert caps[2] == pytest.approx(3200.0 + 3100.0 * 15.0 / 22.0)
    assert caps[3] == pytest.approx(3200.0)
    assert caps[4] == pytest.approx(2750.0)
    assert caps[5] == pytest.approx(2300.0)
    assert caps[6] == 0.0  # below the operation limit
    for t in forecast[:-1]:
        assert hp.thermal_power(1.0, t) == pytest.approx(hp.heating_capacity(t), rel=1e-9)


def test_max_electrical_power_is_capacity_over_cop_at_max() -> None:
    hp = _pump()
    m = hp._ds
    for t in (7.0, 0.0, -15.0):
        q_max = m.q_max(t)
        assert hp.electrical_power(1.0, t) == pytest.approx(q_max / m.cop(q_max, t))
        assert hp.electrical_power(0.4, t) == pytest.approx(0.4 * hp.electrical_power(1.0, t))
        assert hp.elec_temp_factor(t) * hp.elec_per_unit_heat == pytest.approx(
            hp.electrical_power(1.0, t)
        )
    assert hp.elec_offset_heat == 0.0
    assert hp.command_floor == 0.0


def test_heat_is_command_times_max_power_times_cop() -> None:
    hp = _pump()
    m = hp._ds
    for t in (7.0, -5.0):
        p_max = hp.electrical_max(t)
        for u in (0.05, 0.1, 0.3, 0.6, 1.0):
            q = hp.thermal_power(u, t)
            assert q == pytest.approx(u * p_max * m.cop(q, t), rel=1e-6)
            assert hp.command_for_heat(q, t) == pytest.approx(u, abs=1e-9)
    assert hp.thermal_power(0.0, 0.0) == 0.0


def test_heat_slope_matches_finite_difference() -> None:
    hp = _pump()
    for t in (7.0, 0.0, -10.0):
        for u in (0.03, 0.08, 0.3, 0.7, 0.95):
            eps = 1e-6
            num = (hp.thermal_power(u + eps, t) - hp.thermal_power(u - eps, t)) / (2 * eps)
            assert hp.heat_slope(u, t) == pytest.approx(num, rel=1e-4)
        qs = [hp.thermal_power(u, t) for u in np.linspace(0, 1, 101)]
        assert np.all(np.diff(qs) > 0)


def test_payload_carries_datasheet_reference_beside_reachable_limits() -> None:
    from datetime import datetime, timezone

    from heatingassistant.app.forecast_payload import build_app_forecast_payload
    from heatingassistant.engine.control_loop import ControlEngine

    engine = ControlEngine(
        {
            "rooms": [{"name": "Living Room", "setpoint": 21.0}],
            "heat_sources": [
                dict(
                    DATASHEET,
                    name="Living Room Heater",
                    type="heat_pump",
                    room="Living Room",
                    max_power=6300.0,
                    cop_rated=5.52,
                    hvac_mode="heat_cool",
                    cooling_cop=2.9,
                    command_share_zero=0.129,
                    command_share_full=0.233,
                )
            ],
        }
    )
    payload = build_app_forecast_payload(
        rooms=[{"name": "Living Room", "setpoint": 21.0}],
        room_temperatures={"Living Room": 22.0},
        outdoor_temp=7.0,
        energy_price=None,
        snapshot={"dt": 900.0, "predictions": []},
        now=datetime(2026, 12, 8, 12, tzinfo=timezone.utc),
        room_capacity=engine.room_heating_capacity,
        room_cooling_capacity=engine.room_cooling_capacity,
        room_datasheet_bounds=engine.room_datasheet_bounds,
        outdoor_history=[{"time": "2026-12-08T11:00:00+00:00", "outdoor_temp": 7.0}],
    )
    row = payload["rooms"]["living_room"]["power_bounds_history"][0]
    assert row["datasheet_max_heating_power_W"] == pytest.approx(6300.0)
    assert row["datasheet_max_cooling_power_W"] == pytest.approx(3500.0)
    # MEASURED authority: reachable heat at 7 °C is well below the envelope.
    assert row["max_heating_power_W"] < 2500.0
    assert row["max_heating_power_W"] == engine.room_heating_capacity("Living Room", 7.0)


def test_cooling_envelope_follows_outdoor_temperature() -> None:
    """Datasheet mode uses the estimated cooling envelope, not heating/COP."""

    hp = _pump()
    assert hp.cooling_power(-10.1) == pytest.approx(0.0)
    assert hp.cooling_power(-10.0) == pytest.approx(-3500.0)
    assert hp.cooling_power(21.0) == pytest.approx(-3500.0)
    # ESTIMATED: 3.5 kW * 2.88/3.00 at 25 °C, from the rated-frequency table.
    assert hp.cooling_power(25.0) == pytest.approx(-3500.0 * 2.88 / 3.00)
    assert hp.cooling_power(46.0) == pytest.approx(-3500.0 * 2.16 / 3.00)
    assert hp.cooling_power(50.0) == pytest.approx(hp.cooling_power(46.0))
    assert hp.thermal_power(-1.0, 25.0) == pytest.approx(hp.cooling_power(25.0))
    assert abs(hp.cooling_power(35.0)) <= 3500.0
    bounds = hp.datasheet_bounds(7.0)
    assert bounds["datasheet_max_heating_power_W"] == pytest.approx(6300.0)
    assert bounds["datasheet_max_cooling_power_W"] == pytest.approx(3500.0)
    assert hp.heating_capacity(7.0) == pytest.approx(6300.0)


def test_snapshot_round_trip_and_revert() -> None:
    hp = _pump()
    entry = _source_snapshot([hp])
    assert entry[hp.name]["heat_pump"]["datasheet"]["capacity_curve"] == CURVE
    rated = HeatPump(hp.name, hp.room, max_power=2340.4, cop_rated=5.859)
    _apply_heat_pump_models([rated], entry)
    assert rated.uses_datasheet
    assert rated.heating_capacity(7.0) == pytest.approx(6300.0)
    # A stored set without a datasheet switches it off again.
    plain = _source_snapshot([HeatPump(hp.name, hp.room, max_power=2340.4, cop_rated=5.859)])
    _apply_heat_pump_models([rated], plain)
    assert not rated.uses_datasheet


def test_config_parsing() -> None:
    assert _datasheet_cfg({}) is None
    assert _datasheet_cfg({"capacity_curve": [[7, 6300]]}) is None
    assert _datasheet_cfg({"capacity_curve": [[7, "x"], [0, 1]]}) is None
    cfg = _datasheet_cfg(dict(DATASHEET))
    assert cfg is not None and cfg["capacity_curve"] == CURVE
    assert cfg["cop_aux_power"] == 113.9


def test_unreachable_anchor_falls_back_to_rated_model() -> None:
    hp = HeatPump("x", "r", max_power=6300.0, cop_rated=40.0, datasheet=DATASHEET)
    assert not hp.uses_datasheet


def _engine_plan(temp: float):
    from datetime import datetime, timezone

    from heatingassistant.engine.control_loop import ControlEngine

    engine = ControlEngine({
        "rooms": [{"name": "Living Room", "thermal_mass": 19.96e6,
                   "r_external": 1.0 / 129.14, "setpoint": 25.0, "comfort_offset": 1.0}],
        "heat_sources": [dict(DATASHEET, name="Living Room Heater", type="heat_pump",
                              room="Living Room", max_power=6300.0, cop_rated=5.52,
                              cop_temp_ref=7.0, hvac_mode="heat_cool", cooling_cop=2.9)],
    })
    now = datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)
    n = engine._controller.horizon
    outdoor = list(np.linspace(2.0, -6.0, n))
    engine.compute_actions({"Living Room": temp}, outdoor[0], {"Living Room": 25.0},
                           now=now, outdoor_forecast=outdoor, price_forecast=[1.0] * n)
    engine.mark_nmpc_busy()
    plan = engine.solve_nmpc_blocking()
    assert plan["accepted"] is True
    assert engine.apply_nmpc_result(plan) is True
    watts = [float(step["Living Room"]) for step in engine.forecast_snapshot()["heating_schedule"]]
    return engine, np.asarray(plan["u_star"], dtype=float), watts, outdoor


def test_planner_runs_on_datasheet_pump() -> None:
    """The NMPC plans with the nonlinear heat map inside the forecast capacity."""
    engine, u_cold, w_cold, outdoor = _engine_plan(23.0)
    pump = engine.heat_sources[0]
    assert pump.uses_datasheet
    assert np.all(np.isfinite(u_cold)) and float(np.max(u_cold)) > 0.05
    cap = max(pump.heating_capacity(t) for t in outdoor)
    assert max(w_cold) <= cap + 1.0
    assert max(w_cold) > 500.0
    _, u_warm, _, _ = _engine_plan(26.8)
    assert float(np.mean(u_warm)) < float(np.mean(u_cold))
    sde = engine._controller._control_system
    j = sde._unfiltered_dfdu(pump, 0, 0.3, 2.0)
    assert j == pytest.approx(pump.heat_slope(0.3, 2.0) / sde._C_cap[0])


# -- measured actuation (step test 6-7 Dec 2026 plus the 8 Nov-4 Dec meter) -----

S0, S1, K_T = 0.129, 0.233, 0.096


def _measured_pump() -> HeatPump:
    ds = dict(DATASHEET, command_share_zero=S0, command_share_full=S1)
    return HeatPump(
        "Living Room Heater", "Living Room", max_power=6300.0, cop_rated=5.52,
        cop_temp_ref=7.0, hvac_mode="heat_cool", cooling_cop=2.9,
        elec_temp_coeff=K_T, datasheet=ds,
    )


def test_literal_map_unchanged_without_share_keys() -> None:
    p = _pump()
    assert not p.measured_actuation
    pmax = p.electrical_max(5.0)
    assert p.electrical_power(0.4, 5.0) == pytest.approx(0.4 * pmax)
    assert p.electrical_power(0.0, 5.0) == 0.0
    assert p.target_temperature(0.5, 26.0) == pytest.approx(27.5)  # sigmoid: command 0.5 is +1.5 K
    assert p.target_temperature(0.159, 26.0) == pytest.approx(27.0, abs=0.01)  # sigmoid, not linear


def test_measured_map_floor_full_command_and_cold_weather() -> None:
    p = _measured_pump()
    assert p.measured_actuation
    p7 = p.electrical_max(7.0)
    # s0 is stored (the old 0 K draw) and is not a floor. u = 0 is off.
    assert p.datasheet["command_share_zero"] == pytest.approx(S0)
    assert p.electrical_power(0.0, 7.0) == 0.0
    assert p.thermal_power(0.0, 7.0) == 0.0
    assert p.electrical_power(1.0, 7.0) == pytest.approx(S1 * p7)
    # Step test at 5 C: about 470 W at +3 K. The 0 K point is off, not ~260 W.
    assert p.electrical_power(0.0, 5.0) == 0.0
    assert 440.0 < p.electrical_power(1.0, 5.0) < 500.0
    # Colder outside: more power at the same command (9.6 % per K), never above the rated maximum.
    assert p.electrical_power(0.5, -5.0) > p.electrical_power(0.5, 5.0) > p.electrical_power(0.5, 10.0)
    for t_out in (-25.0, -15.0, -10.0, 0.0, 7.0, 15.0):
        for u in (0.0, 0.5, 1.0):
            assert p.electrical_power(u, t_out) <= p.electrical_max(t_out) + 1e-9


def test_measured_map_heat_is_physical() -> None:
    p = _measured_pump()
    ref = _model(24.0)
    for t_out in (-10.0, 0.0, 5.0, 10.0):
        heats = [p.thermal_power(u, t_out) for u in np.linspace(0.0, 1.0, 11)]
        assert all(b >= a for a, b in zip(heats, heats[1:]))
        assert heats[0] == 0.0
        assert heats[-1] == pytest.approx(p.heating_capacity(t_out), rel=1e-9)
        assert heats[-1] <= ref.q_max(t_out) * (1.0 + 1e-9)  # never above the rated maximum
        # COP at every mapped operating point stays inside the datasheet band for this unit.
        for u in (0.5, 1.0):
            cop = p.thermal_power(u, t_out) / p.electrical_power(u, t_out)
            assert 3.0 < cop < 6.2
    # At 5 C the +3 K command is 2.1 to 2.7 kW. u = 0 is off. At 7 C that heat is below 6.3 kW.
    assert p.thermal_power(0.0, 5.0) == 0.0
    assert 2100.0 < p.thermal_power(1.0, 5.0) < 2700.0
    assert p.heating_capacity(7.0) < 0.5 * ref.q_max(7.0)
    # Cold enough: the actuator reaches the unit's own limit.
    assert p.heating_capacity(-15.0) == pytest.approx(ref.q_max(-15.0), rel=1e-6)


def test_measured_map_inverse_slope_and_electric_affine() -> None:
    p = _measured_pump()
    for t_out in (-5.0, 5.0):
        for u in (0.05, 0.3, 0.8):
            q = p.thermal_power(u, t_out)
            assert p.command_for_heat(q, t_out) == pytest.approx(u, abs=1e-6)
            h = 1e-5
            num = (p.thermal_power(u + h, t_out) - p.thermal_power(u - h, t_out)) / (2 * h)
            assert p.heat_slope(u, t_out) == pytest.approx(num, rel=1e-4)
        assert p.command_for_heat(10.0, t_out) == pytest.approx(0.0, abs=0.01)
        assert p.command_for_heat(1e6, t_out) == 1.0
    # Planner energy code reads P = f(T) (offset + per_unit u) wherever the rated cap is not hit.
    f = p.elec_temp_factor(2.0)
    for u in (0.0, 0.4, 1.0):
        assert p.electrical_power(u, 2.0) == pytest.approx(
            f * (p.elec_offset_heat + p.elec_per_unit_heat * u), rel=1e-9
        )


def test_measured_actuation_offset_is_linear_and_round_trips() -> None:
    p = _measured_pump()
    assert p.target_temperature(0.0, 26.0) == 26.0
    assert p.target_temperature(1.0, 26.0) == pytest.approx(29.0)  # delta_sat = 3 K
    assert p.target_temperature(1.0 / 3.0, 26.0) == pytest.approx(27.0)  # +1 K
    for u in (0.1, 0.4, 0.9):
        off = p.target_temperature(u, 24.0) - 24.0
        assert p.fraction_from_setpoint_offset(off) == pytest.approx(u, abs=1e-9)
    assert p.target_temperature(-0.5, 26.0) < 26.0  # cooling keeps the sigmoid map


def test_measured_keys_survive_snapshot_revert_and_config() -> None:
    p = _measured_pump()
    snap = _source_snapshot([p])
    assert snap[p.name]["heat_pump"]["datasheet"]["command_share_zero"] == pytest.approx(S0)
    assert snap[p.name]["heat_pump"]["datasheet"]["command_share_full"] == pytest.approx(S1)
    assert snap[p.name]["heat_pump"]["elec_temp_coeff"] == pytest.approx(K_T)
    other = HeatPump(p.name, p.room, max_power=2340.4, cop_rated=5.859)
    _apply_heat_pump_models([other], snap)
    assert other.measured_actuation
    assert other.electrical_power(0.0, 5.0) == pytest.approx(p.electrical_power(0.0, 5.0))
    cfg = _datasheet_cfg(dict(DATASHEET, command_share_zero=S0, command_share_full=S1))
    assert cfg["command_share_zero"] == pytest.approx(S0)
    bad = _pump(command_share_zero=0.5, command_share_full=0.3)  # invalid: leaves the literal map
    assert not bad.measured_actuation


def test_cooling_eer_is_separate_from_the_planner_cost() -> None:
    from heatingassistant.engine.controller import HouseThermalSDE
    from heatingassistant.engine.thermal_model import HouseModel, Room

    p = _pump()
    assert p._ds.rated_eer == pytest.approx(2500.0 / 485.0)
    assert p.eer(-10.1) is None
    assert p.eer(-10.0) == pytest.approx(7.5)
    assert p.eer(21.0) == pytest.approx(7.5)
    assert p.eer(46.0) == pytest.approx(4.0)
    assert p.eer(50.0) == pytest.approx(4.0)
    mid = 7.5 + (4.0 - 7.5) * (25.0 - 21.0) / (46.0 - 21.0)
    assert p.eer(25.0) == pytest.approx(mid)
    # The electrical cost stays the cooling_cop model, not Q / EER.
    assert p.electrical_power(-1.0, 25.0) == pytest.approx(p._electric_max * p.cooling_efficiency)
    assert p.elec_per_unit_cool == pytest.approx(p._electric_max * p.cooling_efficiency)
    room = Room(name="Living Room", thermal_mass=1e6, r_external=0.05, temperature=24.0, setpoint=24.0)
    sde = HouseThermalSDE(HouseModel([room]), [p], dt=900.0)
    cooling = sde.room_power_trace(np.array([-0.4]), 25.0)["Living Room"]
    heating = sde.room_power_trace(np.array([0.4]), 25.0)["Living Room"]
    assert cooling["eer"] == pytest.approx(mid, abs=0.01)
    assert "eer" not in heating


# Forecast the user asked about. 25 °C is already off the 3.5 kW plateau,
# which ends at 21 °C, so the envelope there is 3360 W, not 3500 W.
_FORECAST_C = (-15.0, -5.0, 7.0, 25.0, 35.0)
_COOLING_ENVELOPE_W = (0.0, 3500.0, 3500.0, 3360.0, 2940.0)


def _datasheet_sde():
    from heatingassistant.engine.controller import HouseThermalSDE
    from heatingassistant.engine.thermal_model import HouseModel, Room

    pump = _pump()
    room = Room(
        name="Living Room", thermal_mass=20e6, r_external=0.05,
        temperature=22.0, setpoint=22.0,
    )
    sde = HouseThermalSDE(HouseModel([room]), [pump], dt=900.0)
    return sde, pump


def test_cooling_slope_follows_the_envelope_at_each_forecast_step() -> None:
    """The linearised cooling slope is the envelope at that step's outdoor temperature."""
    sde, pump = _datasheet_sde()
    x = np.array(sde.x, dtype=float)
    p = np.array([])
    u = np.array([-0.5])
    eps = 1e-5
    cap = float(sde._C_cap[0])
    old_constant = pump._q_cool_const
    slopes = []
    for outdoor, envelope in zip(_FORECAST_C, _COOLING_ENVELOPE_W):
        assert abs(pump.cooling_power(outdoor)) == pytest.approx(envelope)
        d = sde.disturbance_vector(outdoor, {})
        slope_w = sde._unfiltered_dfdu(pump, 0, -0.5, outdoor) * cap
        slopes.append(slope_w)
        assert slope_w == pytest.approx(envelope)
        assert slope_w != pytest.approx(old_constant) or envelope == pytest.approx(old_constant)
        analytic = sde.dfdu(x, u, d, p, 0.0)
        numeric = (
            sde.f(x, u + eps, d, p, 0.0) - sde.f(x, u - eps, d, p, 0.0)
        ) / (2.0 * eps)
        assert analytic[0, 0] == pytest.approx(float(numeric[0]), rel=1e-6, abs=1e-12)
    assert slopes == pytest.approx(_COOLING_ENVELOPE_W)
    # Below -10 °C a cooling command does not move heat.
    d_cold = sde.disturbance_vector(-15.0, {})
    idle = sde.f(x, np.array([0.0]), d_cold, p, 0.0)
    cooling = sde.f(x, np.array([-1.0]), d_cold, p, 0.0)
    assert cooling[0] == pytest.approx(idle[0], abs=1e-12)


def test_heating_slope_follows_each_forecast_step() -> None:
    """Heating linearisation uses that step's outdoor temperature, not one constant."""
    sde, pump = _datasheet_sde()
    x = np.array(sde.x, dtype=float)
    p = np.array([])
    u = np.array([0.5])
    eps = 1e-5
    cap = float(sde._C_cap[0])
    slopes = []
    for outdoor in _FORECAST_C:
        d = sde.disturbance_vector(outdoor, {})
        slope_w = sde._unfiltered_dfdu(pump, 0, 0.5, outdoor) * cap
        slopes.append(slope_w)
        assert slope_w == pytest.approx(pump.heat_slope(0.5, outdoor))
        analytic = sde.dfdu(x, u, d, p, 0.0)
        numeric = (
            sde.f(x, u + eps, d, p, 0.0) - sde.f(x, u - eps, d, p, 0.0)
        ) / (2.0 * eps)
        assert analytic[0, 0] == pytest.approx(float(numeric[0]), rel=1e-5, abs=1e-12)
    assert max(slopes) - min(slopes) > 1000.0
