"""Air-source heat pump with outdoor-temperature-dependent COP."""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, Mapping, Optional

from .base import HeatSource, _T_SUPPLY_K, _soft_ceiling
from .datasheet_hp import DatasheetHeatPumpModel

_LOGGER = logging.getLogger(__name__)

# Clamp on the electrical outdoor factor f(T), so a linear fit cannot go
# negative in mild weather or run away in a cold snap.
_ELEC_FACTOR_MIN = 0.2
_ELEC_FACTOR_MAX = 3.0


def _finite_or_zero(value: object) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


def _cop_at_temp(cop_rated: float, cop_temp_ref: float, outdoor_temp: float) -> float:
    """
    Estimate COP at a given outdoor temperature using a linear correction
    derived from the Carnot COP relationship.

    The correction factor is based on the ratio of ideal (Carnot) COPs:
        COP_real(T) ≈ COP_rated * (T_supply - T_outdoor_ref)
                                  / (T_supply - T_outdoor)

    We assume a fixed supply temperature of 35 °C (typical for underfloor or
    low-temperature radiators) and correct relative to the rated point.
    """
    T_supply = 35.0 + 273.15   # K
    T_ref = cop_temp_ref + 273.15
    T_out = outdoor_temp + 273.15

    # Carnot COPs
    cop_carnot_ref = T_supply / max(T_supply - T_ref, 1.0)
    cop_carnot_now = T_supply / max(T_supply - T_out, 1.0)

    if cop_carnot_ref <= 0:
        return cop_rated

    # Scale rated COP by the ratio of Carnot efficiencies
    # (Assume constant second-law efficiency)
    return cop_rated * (cop_carnot_now / cop_carnot_ref)


class HeatPump(HeatSource):
    """
    Air-source heat pump with temperature-dependent COP.

    The COP decreases as outdoor temperature drops (less efficient when it is
    colder outside).  This model uses a Carnot-based linear approximation.

    The heat pump shuts off (COP = 0) below ``min_outdoor_temp`` to prevent
    defrost damage.

    Cooling mode
    ------------
    When operating in cooling mode (dry / fan-only / cool), the heat pump
    removes heat from the room.  The cooling capacity must NOT be derived
    from the heating thermal output ``max_power`` — that value already
    incorporates the heating COP and would overstate cooling capability.
    Instead the cooling capacity is computed from the rated electrical
    input multiplied by the *cooling* coefficient of performance (EER):

        electric_max = max_power / cop_rated         [rated electrical input]
        cooling_capacity_max = electric_max * cooling_cop

    The optional ``cooling_efficiency`` parameter (default 1.0) lets
    integrators throttle the cooling capacity below the rated maximum
    (e.g. for dehumidify / dry mode which is gentler than full cooling).

    One scale
    ---------
    The plant, the capacity bound, the plan and the display all use the same
    heat. There is no scaling term: if the room model and the delivered heat
    do not match, the room model is re-identified; the heater is never scaled.

    Electrical power and outdoor temperature
    ----------------------------------------
    ``elec_temp_coeff`` (1/K, default 0) lets the electrical draw follow the
    outdoor temperature, as the metered unit does (its own thermostat runs
    harder when it is colder)::

        P(u, T) = P_rated * (m + (1 - m) u) * f(T)
        f(T)    = clamp(1 + elec_temp_coeff * (cop_temp_ref - T), 0.2, 3)
        Q(u, T) = (m + (1 - m) u) * f(T) * softmin(P_rated * COP(T), max_power)

    with ``P_rated = max_power / cop_rated``. With the default 0 this is the
    previous model.
    """

    #: Parameter estimation never fits a power scale for a heat pump.

    def __init__(
        self,
        name: str,
        room: str,
        max_power: float,
        cop_rated: float = 3.5,
        cop_temp_ref: float = 7.0,
        min_outdoor_temp: float = -20.0,
        min_power: float = 0.0,
        max_temp_offset: float = 5.0,
        delta_sat: float = 3.0,
        hvac_mode: str = "heat_cool",
        heater_entity: Optional[str] = None,
        cooling_cop: float = 2.5,
        cooling_efficiency: float = 1.0,
        heating_efficiency: float = 1.0,
        emitter_time_constant: float = 0.0,
        min_load_fraction: float = 0.0,
        elec_temp_coeff: float = 0.0,
        datasheet: Optional[Mapping[str, Any]] = None,
    ) -> None:
        # Phase 1 B2 default τ_em = 0 at the class level — the
        # commanded fraction reaches the thermal node instantly.
        # Typology-based defaults (heat-pump-internal-unit ≈ 60 s,
        # hydronic-radiator ≈ 600 s) are applied in
        # ``coordinator.build_heat_sources`` when the user hasn't
        # explicitly set ``emitter_time_constant`` per-source, so
        # direct test constructions stay backward-compatible.
        super().__init__(
            name, room, max_power, heater_entity,
            emitter_time_constant=emitter_time_constant,
        )
        self.cop_rated = cop_rated
        self.cop_temp_ref = cop_temp_ref
        self.min_outdoor_temp = min_outdoor_temp
        # Deprecated, inert: the min-power output deadband was removed (it forced
        # sub-threshold outputs to zero, which interfered with the MPC).  The
        # attribute is retained so existing configs / sensors keep loading.
        self.min_power = min_power
        self.max_temp_offset = max_temp_offset
        self.delta_sat = delta_sat
        self.hvac_mode = hvac_mode
        self.cooling_cop = cooling_cop
        self.cooling_efficiency = cooling_efficiency
        self.heating_efficiency = heating_efficiency
        # Minimum load m: in heat mode the unit cannot switch off, so command 0
        # still delivers m of full-load heat and draws m of full electrical
        # power. Clamped to [0, 0.95] so the command keeps some authority.
        self.min_load_fraction = max(0.0, min(0.95, float(min_load_fraction)))
        self.elec_temp_coeff = _finite_or_zero(elec_temp_coeff)
        # Datasheet mode (capacity curve + load-dependent COP); None = rated model.
        self._ds: Optional[DatasheetHeatPumpModel] = None
        self.datasheet: Dict[str, Any] = {}
        self._set_datasheet(datasheet)

        # Precomputed constants (cop_rated is fixed at construction time)
        self._electric_max: float = max_power / cop_rated if cop_rated > 0 else 0.0
        # Precomputed Carnot-ratio scale factor: cop(T_out) = _cop_scale * T_supply / denom
        _T_ref_K = cop_temp_ref + 273.15
        self._cop_scale: float = cop_rated * max(_T_SUPPLY_K - _T_ref_K, 1.0) / _T_SUPPLY_K
        # Thermal-output caches (cooling const, base heat output at COP=1 and
        # the rated-output ceiling), re-derived by ``set_rated_model``.
        self._recompute_gains()

    def set_rated_model(
        self,
        *,
        max_power: Optional[float] = None,
        cop_rated: Optional[float] = None,
        cop_temp_ref: Optional[float] = None,
        min_load_fraction: Optional[float] = None,
        hvac_mode: Optional[str] = None,
        elec_temp_coeff: Optional[float] = None,
        datasheet: Optional[Mapping[str, Any]] = None,
    ) -> None:
        """Change the rated heat model and re-derive every cached constant.

        Used when a stored parameter set (a fit or its revert) carries the heat
        pump's own model.
        """
        if max_power is not None:
            self.max_power = float(max_power)
        if cop_rated is not None:
            self.cop_rated = float(cop_rated)
        if cop_temp_ref is not None:
            self.cop_temp_ref = float(cop_temp_ref)
        if min_load_fraction is not None:
            self.min_load_fraction = max(0.0, min(0.95, float(min_load_fraction)))
        if elec_temp_coeff is not None:
            self.elec_temp_coeff = _finite_or_zero(elec_temp_coeff)
        if hvac_mode is not None:
            mode = str(hvac_mode)
            if mode in ("heat", "heat_cool", "cool"):
                self.hvac_mode = mode
        if datasheet is not None:
            # An empty mapping switches datasheet mode off (revert to rated model).
            self._set_datasheet(datasheet)
        elif self._ds is not None and (cop_rated is not None or cop_temp_ref is not None):
            # The COP anchor moved: rebuild the datasheet model around it.
            self._set_datasheet(dict(self.datasheet))
        self._electric_max = (
            self.max_power / self.cop_rated if self.cop_rated > 0 else 0.0
        )
        _t_ref_k = self.cop_temp_ref + 273.15
        self._cop_scale = (
            self.cop_rated * max(_T_SUPPLY_K - _t_ref_k, 1.0) / _T_SUPPLY_K
        )
        self._recompute_gains()

    def _set_datasheet(self, datasheet: Optional[Mapping[str, Any]]) -> None:
        """Build the datasheet model from config keys (see ``datasheet_hp``).

        Keys: ``capacity_curve`` ([[T_out, W], ...], required), ``cop_rated_heat``
        (W, heat at which ``cop_rated`` is rated), ``cop_rating_indoor``,
        ``cop_indoor_temp``, ``cop_approach_k_per_kw``, ``cop_aux_power``,
        ``min_heat``, ``cycling_degradation``. ``cop_rated`` and
        ``cop_temp_ref`` are the source's own keys.

        Measured actuation (optional): ``command_share_zero`` and
        ``command_share_full`` are the shares of the maximum electrical power
        at the COP reference temperature (``cop_temp_ref``) that the unit draws
        at command 0 and at command 1. Without them the command is the share
        itself (0 to 1). With them the command is a share of the
        setpoint-offset range (offset = ``delta_sat`` x command, linear) and
        the electrical draw is::

            P_el = min(P_el_max(T_out),
                       (1 + elec_temp_coeff (cop_temp_ref - T_out))
                       (s0 + (s1 - s0) u) P_el_max(cop_temp_ref))

        so the unit keeps drawing ``s0`` at command 0 (it cannot be told to
        draw less while it heats) and draws more when it is colder outside
        (``elec_temp_coeff``, measured 0.096 per K), never more than its
        rated maximum at that outdoor temperature.
        """
        self._share0, self._share1 = 0.0, 1.0
        if not datasheet or not datasheet.get("capacity_curve"):
            self._ds = None
            self.datasheet = {}
            return
        d = dict(datasheet)
        try:
            self._ds = self._build_datasheet(d)
        except (TypeError, ValueError, KeyError, IndexError) as err:
            _LOGGER.warning("%s: datasheet model ignored (%s); using the rated model", self.name, err)
            self._ds = None
            self.datasheet = {}
            return
        self._set_command_shares(d.get("command_share_zero"), d.get("command_share_full"))
        self.datasheet = {
            "capacity_curve": [list(pt) for pt in self._ds.capacity_curve],
            "cop_rated_heat": self._ds.cop_rated_heat,
            "cop_rating_indoor": self._ds.cop_rating_indoor,
            "cop_indoor_temp": self._ds.indoor_temp,
            "cop_approach_k_per_kw": self._ds.approach,
            "cop_aux_power": self._ds.aux_power,
            "min_heat": self._ds.min_heat,
            "cycling_degradation": self._ds.cd,
        }
        if self.measured_actuation:
            self.datasheet["command_share_zero"] = self._share0
            self.datasheet["command_share_full"] = self._share1
        # The unit runs down to the first datasheet point.
        self.min_outdoor_temp = min(self.min_outdoor_temp, self._ds.capacity_curve[0][0])

    def _build_datasheet(self, d: Mapping[str, Any]) -> DatasheetHeatPumpModel:
        return DatasheetHeatPumpModel(
            d["capacity_curve"],
            cop_rated=float(self.cop_rated),
            cop_rated_heat=float(d.get("cop_rated_heat", self.max_power)),
            cop_temp_ref=float(self.cop_temp_ref),
            cop_rating_indoor=float(d.get("cop_rating_indoor", 20.0)),
            indoor_temp=float(d.get("cop_indoor_temp", 20.0)),
            approach_k_per_kw=float(d.get("cop_approach_k_per_kw", 8.137)),
            aux_power=float(d.get("cop_aux_power", 113.9)),
            min_heat=float(d.get("min_heat", 1000.0)),
            cycling_degradation=float(d.get("cycling_degradation", 0.25)),
        )

    def _set_command_shares(self, zero: Any, full: Any) -> None:
        """Measured actuation map (see ``_set_datasheet``); invalid values leave the literal map."""
        try:
            s0 = 0.0 if zero is None else float(zero)
            s1 = 1.0 if full is None else float(full)
        except (TypeError, ValueError):
            return
        if math.isfinite(s0) and math.isfinite(s1) and 0.0 <= s0 < s1 <= 1.0:
            self._share0, self._share1 = s0, s1

    @property
    def uses_datasheet(self) -> bool:
        return self._ds is not None

    @property
    def measured_actuation(self) -> bool:
        """True when the command is a share of the setpoint-offset range (linear in offset)."""
        return self._ds is not None and (self._share0 > 0.0 or self._share1 < 1.0)

    def command_share(self, u: float) -> float:
        """Share of the reference maximum electrical power drawn at heating command ``u`` in [0, 1]."""
        u = min(1.0, max(0.0, float(u)))
        return self._share0 + (self._share1 - self._share0) * u

    def _temp_factor(self, outdoor_temp: float) -> float:
        """Electrical-draw multiplier of the measured actuation (1 at ``cop_temp_ref``, more when colder)."""
        return max(0.2, 1.0 + self.elec_temp_coeff * (self.cop_temp_ref - float(outdoor_temp)))

    def _p_command(self, u: float, outdoor_temp: float) -> float:
        """Electrical draw [W] at heating command ``u`` (datasheet mode)."""
        ds = self._ds
        if not self.measured_actuation:
            return min(1.0, max(0.0, float(u))) * ds.p_el_max(outdoor_temp)
        p = self._temp_factor(outdoor_temp) * self.command_share(u) * ds.p_el_max(self.cop_temp_ref)
        return min(p, ds.p_el_max(outdoor_temp))

    def _p_command_capped(self, u: float, outdoor_temp: float) -> bool:
        if not self.measured_actuation:
            return False
        p = self._temp_factor(outdoor_temp) * self.command_share(u) * self._ds.p_el_max(self.cop_temp_ref)
        return p >= self._ds.p_el_max(outdoor_temp)

    def _command_from_power(self, power: float, outdoor_temp: float) -> float:
        """Heating command in [0, 1] that draws ``power`` W (inverse of :meth:`_p_command`)."""
        ds = self._ds
        if not self.measured_actuation:
            pmax = ds.p_el_max(outdoor_temp)
            return min(1.0, max(0.0, power / pmax)) if pmax > 0.0 else 0.0
        share = power / (self._temp_factor(outdoor_temp) * ds.p_el_max(self.cop_temp_ref))
        return min(1.0, max(0.0, (share - self._share0) / (self._share1 - self._share0)))

    def electrical_max(self, outdoor_temp: float) -> float:
        """Electrical draw [W] at full heating command at this outdoor temperature."""
        if self._ds is not None:
            return self._ds.p_el_max(outdoor_temp)
        return self._electric_max * self.elec_temp_factor(outdoor_temp)

    def heat_slope(self, u: float, outdoor_temp: float) -> float:
        """dQ/du [W] of heating at command ``u`` (>= 0) and outdoor temperature."""
        if outdoor_temp < self.min_outdoor_temp:
            return 0.0
        if self._ds is not None:
            if self._p_command_capped(u, outdoor_temp):
                return 0.0
            p = self._p_command(u, outdoor_temp)
            dp_du = (
                (self._share1 - self._share0) * self._temp_factor(outdoor_temp)
                * self._ds.p_el_max(self.cop_temp_ref)
                if self.measured_actuation
                else self._ds.p_el_max(outdoor_temp)
            )
            return self.heating_efficiency * dp_du * self._ds.dheat_dp(p, outdoor_temp)
        return self.thermal_power(1.0, outdoor_temp) - self.thermal_power(0.0, outdoor_temp)

    def command_for_heat(self, heat: float, outdoor_temp: float) -> float:
        """Heating command [0, 1] that delivers ``heat`` W (inverse of the plant)."""
        heat = max(0.0, float(heat))
        if self._ds is not None:
            p_max = self._ds.p_el_max(outdoor_temp)
            if p_max <= 0.0:
                return 0.0
            q_cap = min(
                self._ds.q_max(outdoor_temp),
                self._ds.heat_from_p(self._p_command(1.0, outdoor_temp), outdoor_temp),
            )
            q = min(heat / max(self.heating_efficiency, 1e-9), q_cap)
            return self._command_from_power(self._ds.p_el(q, outdoor_temp), outdoor_temp)
        cap = self.heating_capacity(outdoor_temp)
        if cap <= 0.0:
            return 0.0
        m = self.command_floor
        share = min(1.0, heat / cap)
        return max(0.0, (share - m) / (1.0 - m)) if m > 0.0 else share

    def _recompute_gains(self) -> None:
        """Re-derive cached thermal-output constants."""
        self._q_cool_const: float = (
            self._electric_max * self.cooling_cop * self.cooling_efficiency
        )
        # Base thermal output at COP=1 (used in thermal_power / smooth_thermal_power)
        self._q_heat_base: float = self._electric_max * self.heating_efficiency
        # Ceiling: rated thermal output at the reference temperature.
        self._q_heat_max: float = self.max_power * self.heating_efficiency
        # Same values; kept as names older callers read.
        self._q_heat_base_rated: float = self._q_heat_base
        self._q_heat_max_rated: float = self._q_heat_max

    def elec_temp_factor(self, outdoor_temp: float) -> float:
        """Electrical-draw multiplier ``f(T)`` at this outdoor temperature."""
        if self._ds is not None:
            if self.measured_actuation:
                return self._temp_factor(outdoor_temp)
            ref = self._ds.p_el_max(self.cop_temp_ref)
            return self._ds.p_el_max(outdoor_temp) / ref if ref > 0.0 else 1.0
        if self.elec_temp_coeff == 0.0:
            return 1.0
        f = 1.0 + self.elec_temp_coeff * (self.cop_temp_ref - float(outdoor_temp))
        return max(_ELEC_FACTOR_MIN, min(_ELEC_FACTOR_MAX, f))

    def heating_capacity(self, outdoor_temp: float) -> float:
        """Heat [W] at full heating command (u = 1) at this outdoor temperature.

        This is the one heat limit: the plant, the controller bound, the plan
        and the plots all use it.
        """
        if outdoor_temp < self.min_outdoor_temp:
            return 0.0
        if self._ds is not None:
            q = self._ds.q_max(outdoor_temp)
            if self.measured_actuation:
                # The offset actuation reaches the rated maximum only when it is cold enough.
                q = min(q, self._ds.heat_from_p(self._p_command(1.0, outdoor_temp), outdoor_temp))
            return q * self.heating_efficiency
        q = _soft_ceiling(self._q_heat_base * self.cop(outdoor_temp), self._q_heat_max)
        return q * self.elec_temp_factor(outdoor_temp)

    def electrical_power(self, u: float, outdoor_temp: float = 0.0) -> float:
        """Electrical draw [W] at command ``u`` and outdoor temperature.

        Heating: ``P_rated * (m + (1 - m) u) * f(T)``. Cooling (``u < 0``):
        ``P_rated * cooling_efficiency * |u|``.
        """
        u = float(u)
        if outdoor_temp < self.min_outdoor_temp and u >= 0.0:
            return 0.0
        if u < 0.0:
            return self._electric_max * self.cooling_efficiency * min(1.0, -u)
        if self._ds is not None:
            return self._p_command(u, outdoor_temp)
        return (
            self._electric_max * self.heating_efficiency
            * self._load_factor(u) * self.elec_temp_factor(outdoor_temp)
        )

    @property
    def can_cool(self) -> bool:
        """Returns True when the configured hvac_mode includes cooling."""
        return self.hvac_mode in ("cool", "heat_cool") and self.cooling_cop > 0

    @property
    def command_floor(self) -> float:
        """Minimum load m applied whenever this pump is heating.

        Used in ``heat`` and ``heat_cool`` modes, so a living-room unit that
        cannot switch off is modelled correctly without forcing the climate
        entity into heat-only mode. In ``cool`` mode there is no heating, so
        the floor is 0. Cooling commands (u < 0) are unchanged.
        """
        if self._ds is not None:
            # Datasheet mode: the cycling branch already models low load.
            return 0.0
        return self.min_load_fraction if self.hvac_mode in ("heat", "heat_cool") else 0.0

    def _load_factor(self, setpoint_fraction: float) -> float:
        """Share of full-load heat at heating command ``u``: ``m + (1 - m) u``."""
        m = self.command_floor
        u = max(0.0, float(setpoint_fraction))
        return m + (1.0 - m) * u if m > 0.0 else u

    @property
    def elec_per_unit_heat(self) -> float:
        # COP cancels: P_elec = configured thermal / COP at full command.
        # Slope of the electrical draw over the command; the draw at command 0
        # is ``elec_offset_heat``.
        if self._ds is not None:
            # P_el = (s0 + (s1 - s0) u) * P_el_max(T); elec_temp_factor carries the T dependence.
            return (self._share1 - self._share0) * self._ds.p_el_max(self.cop_temp_ref)
        electric_max = self.max_power / self.cop_rated if self.cop_rated > 0 else 0.0
        return electric_max * self.heating_efficiency * (1.0 - self.command_floor)

    @property
    def elec_offset_heat(self) -> float:
        if self._ds is not None:
            return self._share0 * self._ds.p_el_max(self.cop_temp_ref)
        electric_max = self.max_power / self.cop_rated if self.cop_rated > 0 else 0.0
        return electric_max * self.heating_efficiency * self.command_floor

    @property
    def elec_per_unit_cool(self) -> float:
        if not self.can_cool:
            return 0.0
        electric_max = self.max_power / self.cop_rated if self.cop_rated > 0 else 0.0
        return electric_max * self.cooling_efficiency

    @property
    def u_min(self) -> float:
        return 0.0 if self.hvac_mode == "heat" else -1.0

    @property
    def u_max(self) -> float:
        return 0.0 if self.hvac_mode == "cool" else 1.0

    def cop(self, outdoor_temp: float) -> float:
        """Return the estimated COP at the given outdoor temperature."""
        if outdoor_temp < self.min_outdoor_temp:
            return 0.0
        if self._ds is not None:
            # COP at full output (the planner's heat per electrical watt at u = 1).
            return self._ds.cop(self._ds.q_max(outdoor_temp), outdoor_temp)
        return max(1.0, self._cop_scale * _T_SUPPLY_K / max(_T_SUPPLY_K - outdoor_temp - 273.15, 1.0))

    def thermal_power(self, setpoint_fraction: float, outdoor_temp: float = 0.0) -> float:
        """
        Model thermal power [W].

        Heating (``u ≥ 0``) is COP-limited heating capacity times the
        fraction. Cooling (``u < 0``) is rated cooling capacity times the
        fraction — not heating capacity with a negative sign, which would
        overstate heat removal by about ``cop_rated / cooling_cop``.

        The MPC/EKF plant, the bound and the plots share this value.
        """
        return self.smooth_thermal_power(float(setpoint_fraction), outdoor_temp)

    def datasheet_bounds(self, outdoor_temp: float) -> dict[str, float] | None:
        """Datasheet envelope [W], separate from the reachable command limits.

        Absent when this pump is not in datasheet mode. Heating is 0 below
        the operating-limit temperature (OBH768F −25 °C; the Hero sheet says
        −35 °C). Cooling uses :meth:`DatasheetHeatPump.q_cool_max`.
        """

        if self._ds is None:
            return None
        outdoor = float(outdoor_temp)
        heating = 0.0 if outdoor < self.min_outdoor_temp else self._ds.q_max(outdoor)
        return {
            "datasheet_max_heating_power_W": heating * self.heating_efficiency,
            "datasheet_max_cooling_power_W": abs(self.cooling_power(outdoor)),
        }

    def rated_heating_capacity(self, outdoor_temp: float = 0.0) -> float:
        """Heating capacity at ``u = 1``; the same value the plant uses."""
        return self.heating_capacity(outdoor_temp)

    def cooling_power(self, outdoor_temp: float = 0.0) -> float:
        """
        Compute the cooling (heat removal) power for the current cooling cycle.

        Cooling capacity is derived from the rated electrical input multiplied
        by the cooling coefficient of performance (EER), then scaled by
        ``cooling_efficiency``.  This avoids the common
        bug of inheriting the heating thermal max as the cooling capacity,
        which would overstate the heat-removal rate by a factor of
        ``cop_rated / cooling_cop`` (typically ≈ 1.4×).

        Parameters
        ----------
        outdoor_temp : float
            Outdoor temperature [°C].  Reserved for future temperature-
            dependent cooling COP corrections; unused by the current linear
            model.

        Returns
        -------
        float
            Negative thermal power (heat removal) [W].
        """
        if self._ds is not None:
            if not self.can_cool:
                return 0.0
            # ESTIMATED cooling envelope on the datasheet cap. Not the heating
            # curve, and not a minimum-modulation floor.
            return -self._ds.q_cool_max(outdoor_temp) * self.cooling_efficiency
        if self.cop_rated <= 0:
            return 0.0
        return -self._q_cool_const

    @property
    def rated_cooling_power(self) -> float:
        """Rated cooling capacity [W]: electric_max × cooling_cop × cooling_efficiency.

        Same value as :meth:`cooling_power` (magnitude); a heat pump is not
        scaled.
        """
        if not self.can_cool or self.cop_rated <= 0:
            return 0.0
        if self._ds is not None:
            return self._ds.q_cool_max(self.cop_temp_ref) * self.cooling_efficiency
        return self._electric_max * self.cooling_cop * self.cooling_efficiency

    def display_thermal_power(
        self, setpoint_fraction: float, outdoor_temp: float = 0.0,
    ) -> float:
        """Thermal output for sensors/plots; equal to the plant value."""
        if self.can_cool:
            return self.display_smooth_thermal_power(
                float(setpoint_fraction), outdoor_temp,
            )
        return super().display_thermal_power(setpoint_fraction, outdoor_temp)

    def display_smooth_thermal_power(
        self, u: float, outdoor_temp: float, k_base: float = 5.0,
    ) -> float:
        """Piecewise-linear display power [W] at control input *u*.

        Identical to :meth:`smooth_thermal_power`: plots, plan and plant share
        one scale.
        """
        return self.smooth_thermal_power(float(u), outdoor_temp, k_base)

    def target_temperature(
        self,
        fraction: float,
        base_temp: float,
        outdoor_temp: float = 0.0,
    ) -> float:
        """
        Compute the climate-entity setpoint from the control fraction.

        The HP's physical power output vs. setpoint offset is sigmoidal, not
        linear: it reaches near-maximum output at a relatively small offset
        (~``delta_sat`` °C) and has a dead band near zero.  A naive linear
        mapping ``fraction × max_temp_offset`` would over-drive the HP at
        intermediate fractions and starve it at low fractions.

        Instead, the required offset is derived by inverting the HP's
        approximate physical sigmoid::

            P(Δ) ≈ P_max · σ(k · (2Δ/δ_sat − 1))

        giving a smooth (C∞), monotone mapping::

            Δ = (δ_sat / 2) · (1 + logit(f) / k)

        where ``f = |fraction| / u_range`` is the normalised fraction,
        ``δ_sat = delta_sat`` is the saturation offset (°C), and ``k = 5``
        matches the sigmoid steepness used in the MPC model.  The result is
        clamped to ``[0, delta_sat]`` to handle numerical edge cases.

        Parameters
        ----------
        fraction : float
            MPC control signal clamped to ``[u_min, u_max]``.
            Positive → heating, negative → cooling, zero → idle.
        base_temp : float
            Current temperature reading from the HP's own sensor [°C].
            The offset is added to this to form the physical setpoint.
        outdoor_temp : float
            Accepted for API compatibility; not used in this formula.
        """
        fraction = max(self.u_min, min(self.u_max, fraction))
        if abs(fraction) < 1e-9:
            return base_temp
        u_range = self.u_max if fraction > 0.0 else abs(self.u_min)
        if fraction > 0.0 and self.measured_actuation:
            # Measured Living Room actuation: electrical share is linear in the offset.
            return base_temp + self.delta_sat * min(1.0, fraction / max(u_range, 1e-9))
        f = max(1e-4, min(1.0 - 1e-4, abs(fraction) / max(u_range, 1e-9)))
        logit_f = math.log(f / (1.0 - f))
        half_sat = self.delta_sat / 2.0
        offset = half_sat * (1.0 + logit_f / 5.0)
        offset = max(0.0, min(offset, self.delta_sat))
        return base_temp + math.copysign(offset, fraction)

    def fraction_from_setpoint_offset(self, offset: float) -> float:
        """Invert :meth:`target_temperature` for climate readback.

        ``offset`` is the signed gap between the commanded setpoint and the
        comfort setpoint base the integration used when writing the command
        (``target − base``).  Returns the control fraction in
        ``[u_min, u_max]``.
        """
        if abs(offset) < 1e-9:
            return 0.0
        sign = 1.0 if offset > 0.0 else -1.0
        u_range = self.u_max if sign > 0.0 else abs(self.u_min)
        if u_range <= 0.0:
            return 0.0
        half_sat = self.delta_sat / 2.0
        if half_sat <= 0.0:
            return 0.0
        if sign > 0.0 and self.measured_actuation:
            return min(1.0, abs(offset) / self.delta_sat) * u_range
        offset_mag = min(abs(offset), self.delta_sat)
        # Inverse of offset = half_sat · (1 + logit(f) / 5).
        logit_f = 5.0 * (offset_mag / half_sat - 1.0)
        f = 1.0 / (1.0 + math.exp(-logit_f))
        return sign * f * u_range

    def smooth_thermal_power(
        self, u: float, outdoor_temp: float, k_base: float = 5.0,
    ) -> float:
        """
        Model piecewise-linear power [W].

        Used by the MPC/EKF plant; plots use the same value.

        * φ(u) = Q_heat · u  for u ≥ 0  (heating)
        * φ(u) = Q_cool · u  for u < 0  (cooling; Q_cool > 0 ⇒ negative power)

        with φ(0) = 0, φ(+1) = +Q_heat, and φ(−1) = −Q_cool where::

            Q_heat = thermal_power(1, T_out)   # COP-limited heating capacity [W]
            Q_cool = |cooling_power(T_out)|    # rated cooling capacity [W]

        ``k_base`` is retained for API compatibility but no longer shapes the
        curve (the previous logistic sigmoid under-predicted delivery when the
        linearised MPC turned the compressor down).

        Parameters
        ----------
        u : float
            MPC control input in [−1, 1]; positive → heating, negative → cooling.
        outdoor_temp : float
            Current outdoor temperature [°C] for COP calculation.
        k_base : float, optional
            Unused; kept for backward compatibility.  Default is 5.0.

        Returns
        -------
        float
            Thermal power [W].  Positive values represent heat addition;
            negative values represent heat removal (cooling).
        """
        if outdoor_temp < self.min_outdoor_temp:
            return 0.0
        if self._ds is not None:
            if u >= 0.0:
                p = self._p_command(u, outdoor_temp)
                return self.heating_efficiency * self._ds.heat_from_p(p, outdoor_temp)
            q_cool = abs(self.cooling_power(outdoor_temp))
            return q_cool * u if self.can_cool else 0.0
        q_heat = self.heating_capacity(outdoor_temp)
        q_cool = self._q_cool_const

        if not self.can_cool or q_heat <= 0.0 or q_cool <= 0.0:
            # Degenerate / heat-only: heat is q_heat times the load share
            # (``u`` itself when there is no minimum load).
            return q_heat * self._load_factor(u)

        # Piecewise-linear power curve: heating delivers +q_heat·u for u ≥ 0 and
        # cooling delivers q_cool·u (negative) for u < 0, with φ(0) = 0.
        #
        # This mirrors the linear heat-only model so that the *local* slope the
        # MPC linearises around equals the *global* slope over the control
        # range.  The previous logistic curve was steep near u = 0 and flat near
        # the operating point, so its local tangent badly under-predicted the
        # heat lost when the compressor was turned down — the linearised MPC
        # then believed it could coast for free and rode the comfort boundary.
        # ``k_base`` is retained for API compatibility but no longer shapes the
        # curve.
        return q_heat * self._load_factor(u) if u >= 0.0 else q_cool * u

    def control_for_power_fraction(
        self, power_fraction: float, outdoor_temp: float = 0.0, k_sigmoid: float = 5.0,
    ) -> float:
        """Invert :meth:`smooth_thermal_power` so a commanded power fraction lands
        linearly on delivered power.

        ``power_fraction`` is the signed fraction of capacity: ``+pf`` →
        ``pf · Q_heat`` (heating), ``-pf`` → ``pf · Q_cool`` (cooling).  Returns
        the control input ``u`` (clamped to ``[u_min, u_max]``) that produces that
        thermal power under the same power curve the controller uses.

        The power curve is now piecewise-linear (``φ(u) = q_heat·u`` for ``u ≥ 0``
        and ``q_cool·u`` for ``u < 0``), so the control input that delivers a
        signed fraction of capacity is simply that fraction — identical to the
        linear heat-only identity.
        """
        pf = float(power_fraction)
        if self._ds is not None and pf >= 0.0:
            # Nonlinear heat map: the command that delivers pf of capacity.
            return self.command_for_heat(pf * self.heating_capacity(outdoor_temp), outdoor_temp)
        m = self.command_floor
        if m > 0.0 and pf >= 0.0:
            # Delivered share is m + (1 - m) u, so a share pf needs this u.
            pf = (pf - m) / (1.0 - m)
        return max(self.u_min, min(self.u_max, pf))


# ---------------------------------------------------------------------------
# Ground-source heat pump
# ---------------------------------------------------------------------------
