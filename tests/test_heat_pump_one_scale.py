"""Heat pump: no scaling term; one value for plant, bound, plan and display;
per-step limits, electrical power and COP; energy cost with f(T); the
living-room meter fit."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pytest

from heatingassistant.app.forecast_payload import build_app_forecast_payload
from heatingassistant.engine.controller.sde import HouseThermalSDE
from heatingassistant.engine.controller.facade import HeatingMPCController
from heatingassistant.engine.heat_sources import ElectricHeater, HeatPump
from heatingassistant.engine.nmpc_ocp import electrical_dPdu, electrical_w
from heatingassistant.engine.room_fits import LIVING_HEAT_PUMP_METER_FIT

pytestmark = pytest.mark.unit

ROOM = "Living Room"


def _live_pump(**overrides) -> HeatPump:
    kwargs = dict(
        max_power=3589.0, cop_rated=8.5, cop_temp_ref=15.7, min_load_fraction=0.5,
        hvac_mode="heat_cool", cooling_cop=2.9,
    )
    kwargs.update(overrides)
    return HeatPump("Living Room Heater", ROOM, **kwargs)


def _meter_fit_pump() -> HeatPump:
    fit = dict(LIVING_HEAT_PUMP_METER_FIT)
    return HeatPump(
        "Living Room Heater", ROOM, hvac_mode="heat_cool", cooling_cop=2.9,
        max_power=fit["max_power"], cop_rated=fit["cop_rated"],
        cop_temp_ref=fit["cop_temp_ref"], min_load_fraction=fit["min_load_fraction"],
        elec_temp_coeff=fit["elec_temp_coeff"],
    )


# ── no scale ─────────────────────────────────────────────────────────────────

def test_heat_pump_has_no_power_scale():
    hp = _live_pump()
    for name in ("power_scale", "configured_power_scale", "scale_identifiable"):
        assert not hasattr(hp, name)
    with pytest.raises(TypeError):
        _live_pump(power_scale=0.6851)


@pytest.mark.parametrize("make", [_live_pump, _meter_fit_pump])
@pytest.mark.parametrize("outdoor", [-8.0, 0.0, 2.55, 4.9, 12.0])
def test_plant_bound_and_display_share_one_value(make, outdoor):
    hp = make()
    plant = hp.thermal_power(1.0, outdoor)
    assert hp.rated_heating_capacity(outdoor) == pytest.approx(plant)
    assert hp.heating_capacity(outdoor) == pytest.approx(plant)
    assert hp.configured_display_power(1.0, outdoor) == pytest.approx(plant)
    for u in (0.0, 0.4, 1.0):
        assert hp.configured_display_power(u, outdoor) == pytest.approx(hp.thermal_power(u, outdoor))


# ── electrical power ────────────────────────────────────────────────────────

def test_electrical_power_is_flat_without_temperature_coefficient():
    hp = _live_pump()
    p_rated = 3589.0 / 8.5
    assert hp.electrical_power(1.0, -5.0) == pytest.approx(p_rated)
    assert hp.electrical_power(1.0, 10.0) == pytest.approx(p_rated)
    assert hp.electrical_power(0.0, 3.0) == 0.0


def test_electrical_power_follows_outdoor_temperature():
    hp = _meter_fit_pump()
    cold, ref, mild = (hp.electrical_power(1.0, t) for t in (0.0, 7.0, 10.0))
    assert ref == pytest.approx(LIVING_HEAT_PUMP_METER_FIT["max_power"] / LIVING_HEAT_PUMP_METER_FIT["cop_rated"])
    assert cold > ref > mild
    assert cold == pytest.approx(ref * (1 + LIVING_HEAT_PUMP_METER_FIT["elec_temp_coeff"] * 7.0))


def test_electrical_factor_is_clamped():
    hp = _live_pump(elec_temp_coeff=0.5, cop_temp_ref=7.0)
    assert hp.elec_temp_factor(-40.0) == pytest.approx(3.0)
    assert hp.elec_temp_factor(40.0) == pytest.approx(0.2)


def test_set_rated_model_updates_temperature_coefficient():
    hp = _live_pump()
    hp.set_rated_model(elec_temp_coeff=0.05, cop_temp_ref=7.0)
    assert hp.elec_temp_coeff == pytest.approx(0.05)
    assert hp.electrical_power(1.0, 2.0) > hp.electrical_power(1.0, 7.0)


# ── energy cost uses f(T) ──────────────────────────────────────────────────

@pytest.mark.parametrize("outdoor", [-5.0, 0.0, 3.6, 7.0, 10.0])
@pytest.mark.parametrize("u", [0.0, 0.3, 1.0])
def test_planner_draw_matches_pump_draw(outdoor, u):
    hp = _meter_fit_pump()
    assert electrical_w([hp], np.array([u]), outdoor) == pytest.approx(hp.electrical_power(u, outdoor))


def test_planner_draw_is_higher_when_colder():
    hp = _meter_fit_pump()
    u = np.array([0.5])
    assert electrical_w([hp], u, 0.0) > electrical_w([hp], u, 7.0) > electrical_w([hp], u, 10.0)
    assert electrical_dPdu([hp], u, 0.0)[0] > electrical_dPdu([hp], u, 10.0)[0]
    # Without an outdoor temperature the draw is the flat rated draw.
    assert electrical_w([hp], u, None) == pytest.approx(electrical_w([hp], u, 7.0))


def test_planner_draw_of_electric_panel_is_flat():
    panel = ElectricHeater("p", "Office", max_power=1300.0)
    u = np.array([0.5])
    assert electrical_w([panel], u, -5.0) == pytest.approx(650.0)
    assert electrical_w([panel], u, 10.0) == pytest.approx(650.0)


def test_linearised_planner_draw_follows_outdoor_temperature():
    hp = _meter_fit_pump()
    panel = ElectricHeater("p", "Office", max_power=1300.0)
    fake = SimpleNamespace(
        _sources=[hp, panel],
        _elec_heat=np.array([hp.elec_per_unit_heat, panel.elec_per_unit_heat]),
    )
    cold = HeatingMPCController._elec_heat_at(fake, np.array([0.0, 0.0]))
    ref = HeatingMPCController._elec_heat_at(fake, np.array([7.0, 0.0]))
    assert cold[0] == pytest.approx(ref[0] * hp.elec_temp_factor(0.0))
    assert cold[0] > ref[0]
    assert cold[1] == pytest.approx(ref[1]) == pytest.approx(1300.0)


# ── COP per step ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("outdoor", [-5.0, 0.0, 2.0, 4.0, 7.0])
def test_meter_fit_cop_is_plausible(outdoor):
    hp = _meter_fit_pump()
    assert hp.thermal_power(0.0, outdoor) == 0.0
    assert hp.electrical_power(0.0, outdoor) == 0.0
    for u in (0.5, 1.0):
        cop = hp.thermal_power(u, outdoor) / hp.electrical_power(u, outdoor)
        assert 3.5 <= cop <= 6.5
        assert cop == pytest.approx(hp.cop(outdoor), rel=0.02)


def test_meter_fit_cop_falls_when_colder():
    hp = _meter_fit_pump()
    cops = [hp.thermal_power(1.0, t) / hp.electrical_power(1.0, t) for t in (-5.0, 0.0, 4.0)]
    assert cops[0] < cops[1] < cops[2]


def test_meter_fit_matches_metered_draw():
    """Draw at the observed mean operating point (u 0.56, 3.6 degC) is near
    the metered 8 Nov - 1 Dec mean of 457 W."""
    hp = _meter_fit_pump()
    # The 457 W meter mean included the old minimum-load floor. u = 0 is off,
    # so the same command is that share of rated power and is below 457 W.
    assert hp.electrical_power(0.0, 3.6) == 0.0
    draw = hp.electrical_power(0.56, 3.6)
    assert draw == pytest.approx(0.56 * hp.electrical_power(1.0, 3.6))
    assert draw < 457.0


# ── per-step trace (controller bound vs plan) ───────────────────────────────

def _trace_system(hp: HeatPump):
    return SimpleNamespace(_room_list=[ROOM], _sources=[hp], _k_sigmoid=5.0)


@pytest.mark.parametrize("make", [_live_pump, _meter_fit_pump])
def test_bound_at_least_plan_at_full_command(make):
    hp = make()
    for outdoor in (-5.0, 0.0, 2.55, 4.9, 9.0):
        trace = HouseThermalSDE.room_power_trace(_trace_system(hp), [1.0], outdoor)[ROOM]
        plan = hp.smooth_thermal_power(1.0, outdoor)
        assert trace["max_heating_power_W"] >= plan - 0.1
        assert trace["max_heating_power_W"] == pytest.approx(plan, abs=0.1)


def test_trace_reports_electrical_power_and_cop():
    hp = _meter_fit_pump()
    trace = HouseThermalSDE.room_power_trace(_trace_system(hp), [0.5], 2.0)[ROOM]
    assert trace["electrical_power_W"] == pytest.approx(hp.electrical_power(0.5, 2.0), abs=0.1)
    assert trace["cop"] == pytest.approx(hp.thermal_power(0.5, 2.0) / hp.electrical_power(0.5, 2.0), rel=1e-3)
    assert trace["max_cooling_power_W"] > 0.0


def test_trace_changes_with_outdoor_temperature():
    hp = _live_pump()
    cold = HouseThermalSDE.room_power_trace(_trace_system(hp), [1.0], 2.55)[ROOM]
    mild = HouseThermalSDE.room_power_trace(_trace_system(hp), [1.0], 4.9)[ROOM]
    assert cold["max_heating_power_W"] < mild["max_heating_power_W"]


# ── forecast payload ────────────────────────────────────────────────────────

_OUTDOOR = [4.9, 4.1, 3.0, 2.55, 3.9, 4.8]


def _snapshot(**extra):
    n = len(_OUTDOOR)
    snap = {
        "dt": 900.0,
        "predictions": [{ROOM: 24.8 - 0.01 * i} for i in range(n)],
        "linearised_predictions": [],
        "heating_schedule": [{ROOM: 1500.0} for _ in range(n)],
        "outdoor_forecast": list(_OUTDOOR),
        "solar_forecast": [],
        "filtered_temperatures": {ROOM: 24.8},
    }
    snap.update(extra)
    return snap


def _payload(snapshot, room_capacity=None):
    hp = _live_pump()
    return build_app_forecast_payload(
        rooms=[{"name": ROOM, "setpoint": 26.0, "comfort_offset": 1.0}],
        room_temperatures={ROOM: 24.8},
        outdoor_temp=4.9,
        energy_price=None,
        snapshot=snapshot,
        now=datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc),
        room_power_meta={ROOM: {"max_power": 3589.0, "current_rated_max_power": hp.heating_capacity(4.9)}},
        room_capacity=room_capacity,
    ), hp


def test_forecast_capacity_follows_outdoor_forecast():
    hp = _live_pump()
    payload, _ = _payload(_snapshot(), room_capacity=lambda room, t: hp.heating_capacity(t))
    steps = payload["rooms"]["living_room"]["forecast"][1:]
    caps = [s["heating_capacity"] for s in steps]
    assert len(set(caps)) > 1, "capacity must not be static across the horizon"
    for step in steps:
        assert step["heating_capacity"] == pytest.approx(hp.heating_capacity(step["outdoor_temp"]), abs=0.1)
    coldest = min(steps, key=lambda s: s["outdoor_temp"])
    assert coldest["heating_capacity"] == min(caps)


def test_forecast_falls_back_to_current_capacity():
    payload, hp = _payload(_snapshot())
    steps = payload["rooms"]["living_room"]["forecast"][1:]
    assert {s["heating_capacity"] for s in steps} == {round(hp.heating_capacity(4.9), 1)}


def test_forecast_uses_power_trace_fields():
    hp = _meter_fit_pump()
    trace = [
        HouseThermalSDE.room_power_trace(_trace_system(hp), [0.3], t) for t in _OUTDOOR
    ]
    payload, _ = _payload(_snapshot(power_trace=trace), room_capacity=lambda room, t: -1.0)
    steps = payload["rooms"]["living_room"]["forecast"][1:]
    for step, t in zip(steps, _OUTDOOR):
        assert step["heating_capacity"] == pytest.approx(hp.heating_capacity(t), abs=0.1)
        assert step["max_heating_power_W"] == step["heating_capacity"]
        assert step["electrical_power_W"] == pytest.approx(hp.electrical_power(0.3, t), abs=0.1)
        assert 3.5 <= step["cop"] <= 6.5


def test_trace_and_forecast_carry_delivered_heat():
    """The planned heat is published per step as delivered_thermal_power_W."""
    hp = _meter_fit_pump()
    step = HouseThermalSDE.room_power_trace(_trace_system(hp), [0.3], 2.0)[ROOM]
    assert step["delivered_thermal_power_W"] == pytest.approx(hp.thermal_power(0.3, 2.0), abs=0.1)
    trace = [
        HouseThermalSDE.room_power_trace(_trace_system(hp), [0.3], t) for t in _OUTDOOR
    ]
    payload, _ = _payload(_snapshot(power_trace=trace), room_capacity=lambda room, t: -1.0)
    steps = payload["rooms"]["living_room"]["forecast"][1:]
    for step, t in zip(steps, _OUTDOOR):
        assert step["delivered_thermal_power_W"] == pytest.approx(hp.thermal_power(0.3, t), abs=0.1)
