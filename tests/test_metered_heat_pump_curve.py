"""Metered heat-pump curve, and the scale the living-room pump uses today."""

from __future__ import annotations

import pytest

from heatingassistant.engine.heat_sources.heat_pump import HeatPump
from heatingassistant.engine.heat_sources.metered_curve import (
    MeteredHeatPumpCurve,
    estimate_metered_curve,
    living_room_metered_curve,
)


pytestmark = pytest.mark.unit


def test_unscaled_heat_pump_still_multiplies_by_power_scale():
    """Characterisation of the code path the room model uses today.

    ``smooth_thermal_power`` is what the plant calls. A scale of 0.15 cuts
    the rated curve and does not add the outdoor slope the meter shows.
    """

    rated = HeatPump(
        "Heat pump",
        "Living Room",
        max_power=6760.0,
        cop_rated=5.2,
        hvac_mode="heat_cool",
        power_scale=1.0,
    )
    scaled = HeatPump(
        "Heat pump",
        "Living Room",
        max_power=6760.0,
        cop_rated=5.2,
        hvac_mode="heat_cool",
        power_scale=0.15,
    )
    outdoor = 6.5
    full = rated.smooth_thermal_power(1.0, outdoor)
    assert scaled.smooth_thermal_power(1.0, outdoor) == pytest.approx(0.15 * full)
    cold = rated.smooth_thermal_power(1.0, outdoor - 5.0)
    # Rated COP falls as it gets colder, so delivered heat falls too.
    assert cold < full


def test_living_room_curve_matches_the_meter_fit():
    curve = living_room_metered_curve()
    # At 7 °C the lowest command is about 1.3 kW and full command about 2.1 kW.
    low = curve.heating_power(0.0, 7.0)
    full = curve.heating_power(1.0, 7.0)
    assert low == pytest.approx(2085.31 + 0.0 - 108.49 * 7.0, abs=1.0)
    assert full == pytest.approx(low + 724.44, abs=1.0)
    assert 1200.0 < low < 1600.0
    assert full > low


def test_colder_outdoor_increases_heat_and_command_is_monotone():
    curve = living_room_metered_curve()
    warm = curve.heating_power(0.4, 8.0)
    cold = curve.heating_power(0.4, 0.0)
    assert cold > warm
    assert curve.heating_power(1.0, 0.0) > curve.heating_power(0.0, 0.0)
    # About 100 W more heat per degree colder (the fit slope is −108 W/K).
    assert cold - warm == pytest.approx(108.49 * 8.0, rel=0.05)


def test_outdoor_temperature_saturates_and_cop_stays_positive():
    curve = living_room_metered_curve()
    hot = curve.heating_power(0.0, 40.0)
    capped = curve.heating_power(0.0, curve.t_max_c)
    assert hot == pytest.approx(capped)
    cold = curve.heating_power(1.0, -40.0)
    assert cold == pytest.approx(curve.heating_power(1.0, curve.t_min_c))
    for command, outdoor in ((0.0, 10.0), (1.0, -10.0), (0.3, 0.0)):
        cop = curve.cop(command, outdoor)
        assert 1.0 <= cop <= 8.0
        assert curve.electrical_power(command, outdoor) > 0.0


def test_cooling_is_negative_monotone_and_uses_a_positive_cop():
    curve = living_room_metered_curve()
    idle = curve.cooling_power(0.0, 5.0)
    half = curve.cooling_power(-0.5, 5.0)
    full = curve.cooling_power(-1.0, 5.0)
    assert idle == 0.0
    assert full < half < 0.0
    assert curve.cop(-1.0, 5.0) == pytest.approx(2.5)
    assert curve.max_cooling_power(5.0) == pytest.approx(abs(full))
    assert curve.thermal_power(-1.0, 5.0) == pytest.approx(full)
    assert curve.thermal_power(1.0, 5.0) > 0.0


def test_estimate_recovers_a_monotone_line_and_rejects_a_falling_one():
    samples = []
    for u in (0.0, 0.5, 1.0):
        for temp in (0.0, 5.0, 10.0):
            heat = 2000.0 + 500.0 * u - 80.0 * temp
            electrical = 400.0 + 100.0 * u - 10.0 * temp
            samples.append((u, temp, heat, electrical))
    fitted = estimate_metered_curve(samples)
    assert fitted is not None
    assert fitted.q_u_w == pytest.approx(500.0, rel=0.02)
    assert fitted.q_t_w_per_k == pytest.approx(-80.0, rel=0.05)
    falling = [(u, 5.0, 3000.0 - 500.0 * u, 400.0) for u in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    assert estimate_metered_curve(falling) is None
    assert estimate_metered_curve(samples[:3]) is None


def test_curve_refuses_a_command_slope_that_is_not_positive():
    with pytest.raises(ValueError):
        MeteredHeatPumpCurve(
            q0_w=1000.0,
            q_u_w=-10.0,
            q_t_w_per_k=-1.0,
            p0_w=200.0,
            p_u_w=10.0,
            p_t_w_per_k=0.0,
        )
