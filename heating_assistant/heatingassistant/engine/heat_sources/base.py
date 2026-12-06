"""Shared heat-source ABC and smooth ceiling helper."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Optional

_T_SUPPLY_K: float = 308.15  # Assumed supply temperature 35 °C in Kelvin

# Dimensionless sharpness for the smooth power ceiling (higher → sharper).
# At x = cap the output is cap · (1 − ln 2 / k); with k = 50 the bias is ≈ 1.4 %.
# The derivative is sigmoid(k · (x/cap − 1)), which the L-BFGS-B solver
# can exploit without any non-differentiable kink.
_SOFT_CEIL_K: float = 50.0


def _soft_ceiling(x: float, cap: float) -> float:
    """Smooth C∞ ceiling: differentiable approximation to min(x, cap).

    Uses a normalised softplus so the sharpness is dimensionless:

        f(x) = cap − (cap / k) · log(1 + exp(k · (1 − x / cap)))
        f′(x) = sigmoid(k · (x / cap − 1))

    The function is always ≤ cap, approaches x for x ≪ cap, and approaches
    cap for x ≫ cap.  Numerically stable for all finite x.
    """
    if cap <= 0.0:
        return 0.0
    t = _SOFT_CEIL_K * (1.0 - x / cap)
    # Numerically stable softplus: avoids exp overflow for large positive t.
    sp = t + math.log1p(math.exp(-t)) if t > 0.0 else math.log1p(math.exp(t))
    return cap - (cap / _SOFT_CEIL_K) * sp


class HeatSource(ABC):
    """Abstract base class for a controllable heat source."""

    def __init__(
        self,
        name: str,
        room: str,
        max_power: float,
        heater_entity: Optional[str] = None,
        emitter_time_constant: float = 0.0,
    ) -> None:
        self.name = name
        self.room = room                     # name of the room this source heats
        self.max_power = max_power           # W (maximum *thermal* output)
        self.heater_entity = heater_entity   # optional HA entity_id
        # Heat comes only from the configured model (rated power, efficiency,
        # COP). There is no scaling term: a model mismatch belongs in the room
        # parameters, not in the heater.
        # Phase 1 B2 (pragmatic emitter filter): first-order time
        # constant [s] for the commanded-fraction → delivered-fraction
        # filter.  Captures TRV / valve / water-loop / metal-mass lag
        # without requiring supply-temperature telemetry.
        #
        # * 0 (default for electric resistive heaters) → no filter,
        #   commanded fraction reaches the thermal node instantly.
        # * 60 s (typical heat pump / fan-coil indoor unit) → fast
        #   filter capturing fan-spin-up and refrigerant-loop response.
        # * 600 s (~10 min, typical hydronic radiator) → slow filter
        #   capturing water-loop and metal-mass dynamics.
        #
        # Values > 0 add one state variable per source to the EKF /
        # OCP, so the controller can anticipate the lag rather than
        # treating commanded power as instantaneous.
        self.emitter_time_constant: float = float(emitter_time_constant)
        self._current_power: float = 0.0    # W

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    @property
    def current_power(self) -> float:
        """Current thermal output power [W]."""
        return self._current_power

    def _recompute_gains(self) -> None:
        """Recompute cached gains after a model parameter changes.

        No-op in the base class; subclasses that precompute thermal-output
        constants at construction override this.
        """

    def _load_factor(self, setpoint_fraction: float) -> float:
        """Share of full-load heat delivered at a heating command.

        Identity for every source without a minimum load (the command is the
        share). A heat pump with ``min_load_fraction`` m overrides this with
        ``m + (1 - m) * u``: command 0 still delivers ``m`` of full load.
        """
        return max(0.0, float(setpoint_fraction))

    @property
    def elec_offset_heat(self) -> float:
        """Electrical power [W] drawn at heating command 0 (zero unless the
        source has a minimum load that cannot be switched off)."""
        return 0.0

    @abstractmethod
    def thermal_power(self, setpoint_fraction: float, outdoor_temp: float = 0.0) -> float:
        """
        Compute thermal output [W] for a given fractional set-point.

        Parameters
        ----------
        setpoint_fraction : float
            Control signal in [0, 1] (0 = off, 1 = full power).
        outdoor_temp : float
            Outdoor air temperature [°C].  Used by heat pumps to adjust COP.

        Returns
        -------
        float : thermal power output [W].
        """

    def electrical_power(self, u: float, outdoor_temp: float = 0.0) -> float:
        """Electrical draw [W] at command ``u``.

        Default for resistive and fuel sources: delivered heat divided by the
        source's ``efficiency`` (1.0 when it has none). Heat pumps override it.
        """
        heat = abs(float(self.thermal_power(max(0.0, float(u)), outdoor_temp)))
        efficiency = float(getattr(self, "efficiency", 1.0) or 1.0)
        return heat / efficiency if efficiency > 0.0 else heat

    def rated_heating_capacity(self, outdoor_temp: float = 0.0) -> float:
        """Heating capacity [W] at ``u = 1``.

        Mirrors :meth:`rated_cooling_power` on the heating side (including the
        outdoor-temperature-dependent COP for heat pumps). It is the same model
        the plant uses, so the plot bound and the plan share one scale.
        """
        return self.max_power

    def display_thermal_power(
        self, setpoint_fraction: float, outdoor_temp: float = 0.0,
    ) -> float:
        """Configured thermal output [W] for sensors and plots.

        Uses the same configured model as the plant.
        """
        fraction = max(0.0, min(1.0, float(setpoint_fraction)))
        return self.rated_heating_capacity(outdoor_temp) * self._load_factor(fraction)

    def configured_display_power(
        self, setpoint_fraction: float, outdoor_temp: float = 0.0,
    ) -> float:
        """Plot watts for one command, same seam as room view.

        Piecewise ``display_smooth_thermal_power`` when the source has it,
        otherwise ``display_thermal_power``. Does not cap the returned watts.
        """
        smooth = getattr(self, "display_smooth_thermal_power", None)
        if callable(smooth):
            return float(smooth(float(setpoint_fraction), float(outdoor_temp)))
        return float(self.display_thermal_power(setpoint_fraction, outdoor_temp))

    def set_power(self, setpoint_fraction: float, outdoor_temp: float = 0.0) -> float:
        """
        Apply a control set-point, update internal state, and return the
        resulting thermal power output [W] shown on sensors and plots.
        """
        setpoint_fraction = max(0.0, min(1.0, setpoint_fraction))
        power = self.display_thermal_power(setpoint_fraction, outdoor_temp)
        self._current_power = power
        return power

    def control_for_power_fraction(
        self, power_fraction: float, outdoor_temp: float = 0.0, k_sigmoid: float = 5.0,
    ) -> float:
        """Return the control input ``u`` that delivers ``power_fraction`` of the
        source's max heat (``>= 0``) / cool (``< 0``) capacity.

        For sources whose input→power map is linear (electric heaters, heat-only
        units) the control input *is* the power fraction, so this is the identity
        (clamped to the actuation range).  Sources with a nonlinear map (a
        cooling-capable heat pump's smooth sigmoid) override this to invert that
        map, so a commanded power fraction lands linearly on delivered power —
        used by identification experiments so a step of ``step_pct`` really
        delivers ``step_pct`` of capacity.
        """
        return max(self.u_min, min(self.u_max, float(power_fraction)))

    @property
    def can_cool(self) -> bool:
        """Returns True if this source can actively remove heat from the room."""
        return False

    @property
    def u_min(self) -> float:
        """Lower bound on the control input."""
        return 0.0

    @property
    def u_max(self) -> float:
        """Upper bound on the control input."""
        return 1.0

    @property
    def elec_per_unit_heat(self) -> float:
        """Electrical power [W] drawn per unit of positive control input (heating).

        For heat pumps the COP cancels out: P_elec = thermal / COP is independent
        of outdoor temperature and equals the rated electrical draw at full load.
        """
        return 0.0

    @property
    def elec_per_unit_cool(self) -> float:
        """Electrical power [W] drawn per unit of |negative| control input (cooling).

        Zero for sources that cannot cool.
        """
        return 0.0

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(name={self.name!r}, room={self.room!r}, "
            f"max_power={self.max_power} W, current={self._current_power:.1f} W)"
        )


