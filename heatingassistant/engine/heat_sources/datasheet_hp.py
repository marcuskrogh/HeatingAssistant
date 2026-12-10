"""Datasheet heat-pump model: capacity limit and load-dependent COP.

Used by :class:`~.heat_pump.HeatPump` when a ``capacity_curve`` is configured.
Nothing in this model is fitted to the room or to the energy meter; every
number comes from the unit's documentation or a stated assumption.

Capacity limit
--------------
``Q_max(T_out)`` is piecewise linear through the datasheet points
``capacity_curve = [[T_out, Q_max_W], ...]`` and held flat outside them.
For the Mitsubishi MSZ-LN25VG + MUZ-LN25VGHZ (Hero, Hyper Heating):
2300 W at -25 C (declared capacity at the operation limit temperature),
3200 W at -15 C (nominal capacity kept down to -15 C) and 6300 W at +7 C
(maximum heating capacity). The planner evaluates it at the forecast outdoor
temperature of every step, so the heating limit over the horizon follows the
forecast.

COP against outdoor temperature and load
----------------------------------------
Steady modulation (``Q >= min_heat``), heat ``Q`` in kW::

    T_c = T_in + 273.15                    (condensing side, K)
    T_e = T_out + 273.15 - a * Q           (evaporating side, K; a = approach_k_per_kw)
    P_el(Q) = Q * (T_c - T_e) / (eta * T_c) + P_aux

``eta`` is a constant second-law efficiency, ``a`` lumps the heat-exchanger
approach and compressor losses that grow with output (so the COP falls toward
maximum output), and ``P_aux`` is a fixed loss (fans, controls, inverter) that
makes the COP fall at low output. ``eta`` is solved so that the COP equals
``cop_rated`` at ``cop_rated_heat`` with ``cop_temp_ref`` outdoors and
``cop_rating_indoor`` indoors (5.52 at 3.2 kW, 7 C, 20 C for this unit).

Below the minimum modulating output the unit cycles. EN 14825 cycling
degradation for air-to-air units, with part-load ratio ``CR = Q / Q_min`` and
``Cd = cycling_degradation`` (EN 14825 default 0.25)::

    COP(Q) = COP(Q_min) * (1 - Cd * (1 - CR)),   0 < Q < Q_min
    P_el(Q) = CR * P_el(Q_min) / (1 - Cd * (1 - CR))

The COP is ``Q / P_el(Q)``.

Command
-------
The command is the share of the maximum electrical power,
``P_el = u * P_el_max(T_out)`` with ``P_el_max(T_out) = P_el(Q_max(T_out))``,
so heat = command x maximum electrical power x COP(T_out, load).
The electrical draw is affine in the command at each outdoor temperature; the
heat is the inverse of ``P_el(Q)`` (closed form), monotone in the command.
"""

from __future__ import annotations

import math
from typing import Sequence

_K = 273.15

# DATASHEET: Hero sheet cooling maximum, and the shared −10 °C outdoor limit.
_COOL_CAP_W = 3500.0
_COOL_MIN_OUTDOOR_C = -10.0
# ESTIMATED: rated-frequency Q (kW) from OBH768F p. 25–26, scaled by
# 3500/3000 so 21 °C (3.00 kW) lands on the 3.5 kW datasheet cap.
_COOL_SCALE = _COOL_CAP_W / 3.00
# DATASHEET: OBH768F p. 7 rating, 2.5 kW at 485 W. A different operating
# point from the rated-frequency curve below (EER 5.15 = 2500/485).
_RATED_COOLING_EER = 2500.0 / 485.0
# DATASHEET endpoints: OBH768F p. 25–26 rated-frequency EER, about 7.5 at
# 21 °C and about 4.0 at 46 °C. ESTIMATED: linear between those endpoints.
# There is no maximum-frequency EER table.
_EER_POINTS = (
    (21.0, 7.5),
    (46.0, 4.0),
)
_COOL_RATED_POINTS = (
    (21.0, 3.00 * _COOL_SCALE),
    (25.0, 2.88 * _COOL_SCALE),
    (27.0, 2.78 * _COOL_SCALE),
    (30.0, 2.68 * _COOL_SCALE),
    (35.0, 2.52 * _COOL_SCALE),
    (40.0, 2.33 * _COOL_SCALE),
    (46.0, 2.16 * _COOL_SCALE),
)


class DatasheetHeatPumpModel:
    """Capacity curve plus load- and temperature-dependent COP (see module doc)."""

    def __init__(
        self,
        capacity_curve: Sequence[Sequence[float]],
        *,
        cop_rated: float,
        cop_rated_heat: float,
        cop_temp_ref: float = 7.0,
        cop_rating_indoor: float = 20.0,
        indoor_temp: float = 20.0,
        approach_k_per_kw: float = 8.137,
        aux_power: float = 113.9,
        min_heat: float = 1000.0,
        cycling_degradation: float = 0.25,
    ) -> None:
        pts = sorted((float(t), float(q)) for t, q in capacity_curve)
        if not pts or any(q <= 0.0 for _, q in pts):
            raise ValueError("capacity_curve needs positive [T_out, W] points")
        self.capacity_curve = [[t, q] for t, q in pts]
        self.cop_rated = float(cop_rated)
        self.cop_rated_heat = float(cop_rated_heat)
        self.cop_temp_ref = float(cop_temp_ref)
        self.cop_rating_indoor = float(cop_rating_indoor)
        self.indoor_temp = float(indoor_temp)
        self.approach = max(0.0, float(approach_k_per_kw))
        self.aux_power = max(0.0, float(aux_power))
        self.min_heat = max(1.0, float(min_heat))
        self.cd = min(1.0, max(0.0, float(cycling_degradation)))
        q = self.cop_rated_heat / 1000.0
        t_c = self.cop_rating_indoor + _K
        t_e = self.cop_temp_ref + _K - self.approach * q
        need = self.cop_rated_heat / self.cop_rated - self.aux_power
        if need <= 0.0 or t_c <= t_e:
            raise ValueError("rated COP is not reachable with this aux power")
        self.eta = self.cop_rated_heat * (t_c - t_e) / (t_c * need)

    # -- capacity -----------------------------------------------------------
    def q_max(self, outdoor_temp: float) -> float:
        pts = self.capacity_curve
        t = float(outdoor_temp)
        if t <= pts[0][0]:
            return pts[0][1]
        if t >= pts[-1][0]:
            return pts[-1][1]
        for (t0, q0), (t1, q1) in zip(pts, pts[1:]):
            if t <= t1:
                return q0 + (q1 - q0) * (t - t0) / (t1 - t0)
        return pts[-1][1]

    def q_cool_max(self, outdoor_temp: float) -> float:
        """Cooling capacity [W] at full cooling command.

        DATASHEET cap: 3.5 kW (Hero sheet, top of the 0.8–3.5 kW range;
        nominal 2.5 kW). The 0.8 kW minimum is not a bound.

        DATASHEET outdoor limit: cooling is 0 below −10 °C (Hero sheet and
        OBH768F p. 19). The sheet's heating limit (−35 °C) and the manual's
        (−25 °C) do not apply to cooling; both sources agree on −10 °C.

        ESTIMATED shape: OBH768F has no maximum-frequency cooling table.
        The rated-frequency capacity (p. 25–26, indoor 27 °C DB / 19 °C WB)
        is scaled so its highest point (21 °C, 3.00 kW) becomes 3.5 kW.
        From −10 °C to 21 °C the envelope stays at 3.5 kW, because there is
        no colder row. Above 46 °C it stays at the scaled 46 °C point.
        """

        t = float(outdoor_temp)
        if t < _COOL_MIN_OUTDOOR_C:
            return 0.0
        if t <= _COOL_RATED_POINTS[0][0]:
            return _COOL_CAP_W
        if t >= _COOL_RATED_POINTS[-1][0]:
            return _COOL_RATED_POINTS[-1][1]
        for (t0, q0), (t1, q1) in zip(_COOL_RATED_POINTS, _COOL_RATED_POINTS[1:]):
            if t <= t1:
                return q0 + (q1 - q0) * (t - t0) / (t1 - t0)
        return _COOL_RATED_POINTS[-1][1]

    def eer(self, outdoor_temp: float) -> float | None:
        """Rated-frequency cooling EER at this outdoor temperature.

        None below the −10 °C cooling limit. Not the heating COP, and not
        the planner's electrical cost. The p. 7 rating (:data:`rated_eer`,
        5.15 at 2.5 kW / 485 W) is a separate point and is not on this curve.
        """

        t = float(outdoor_temp)
        if t < _COOL_MIN_OUTDOOR_C:
            return None
        if t <= _EER_POINTS[0][0]:
            return _EER_POINTS[0][1]
        if t >= _EER_POINTS[-1][0]:
            return _EER_POINTS[-1][1]
        (t0, e0), (t1, e1) = _EER_POINTS
        return e0 + (e1 - e0) * (t - t0) / (t1 - t0)

    @property
    def rated_eer(self) -> float:
        """OBH768F p. 7: 2.5 kW / 485 W."""

        return _RATED_COOLING_EER

    # -- electrical power from heat -----------------------------------------
    def _p_steady(self, heat: float, outdoor_temp: float) -> float:
        q = heat / 1000.0
        t_c = self.indoor_temp + _K
        t_e = outdoor_temp + _K - self.approach * q
        return heat * max(t_c - t_e, 1.0) / (self.eta * t_c) + self.aux_power

    def p_el(self, heat: float, outdoor_temp: float) -> float:
        heat = max(0.0, float(heat))
        if heat >= self.min_heat:
            return self._p_steady(heat, outdoor_temp)
        p_min = self._p_steady(self.min_heat, outdoor_temp)
        cr = heat / self.min_heat
        return cr * p_min / (1.0 - self.cd * (1.0 - cr))

    def cop(self, heat: float, outdoor_temp: float) -> float:
        heat = max(0.0, float(heat))
        if heat <= 0.0:
            return 0.0
        return heat / self.p_el(heat, outdoor_temp)

    def p_el_max(self, outdoor_temp: float) -> float:
        return self.p_el(self.q_max(outdoor_temp), outdoor_temp)

    # -- heat from electrical power (inverse) -------------------------------
    def heat_from_p(self, power: float, outdoor_temp: float) -> float:
        power = max(0.0, float(power))
        p_min = self._p_steady(self.min_heat, outdoor_temp)
        if power < p_min:
            cr = power * (1.0 - self.cd) / (p_min - self.cd * power)
            return self.min_heat * max(0.0, cr)
        # A q^2 + B q - C = 0 (q in kW) from the steady branch
        t_c = self.indoor_temp + _K
        x = self.eta * (power - self.aux_power) / 1000.0
        a = self.approach
        b = (self.indoor_temp - outdoor_temp) - 0.0
        if a <= 0.0:
            q = x * t_c / max(b, 1.0)
        else:
            q = (-b + math.sqrt(b * b + 4.0 * a * x * t_c)) / (2.0 * a)
        return q * 1000.0

    def dheat_dp(self, power: float, outdoor_temp: float) -> float:
        """Derivative of heat with respect to electrical power (W/W)."""
        power = max(0.0, float(power))
        p_min = self._p_steady(self.min_heat, outdoor_temp)
        if power < p_min:
            den = p_min - self.cd * power
            return self.min_heat * (1.0 - self.cd) * p_min / (den * den)
        heat = self.heat_from_p(power, outdoor_temp)
        q = heat / 1000.0
        t_c = self.indoor_temp + _K
        # P = q*1000*(D + a q)/(eta t_c) + aux  ->  dP/dq[kW] = 1000 (D + 2 a q)/(eta t_c)
        dpdq_w_per_w = (self.indoor_temp - outdoor_temp + 2.0 * self.approach * q) / (self.eta * t_c)
        return 1.0 / max(dpdq_w_per_w, 1e-6)
