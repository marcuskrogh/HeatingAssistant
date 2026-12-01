"""Metered air-to-air heat pump curve.

Heating power and electrical power are affine in the command and the outdoor
temperature, with the outdoor temperature saturated outside the fitted range.
Cooling was not on the heating-season meter. It reuses the electrical curve
and a positive cooling coefficient of performance.

The command is an activation. ``u = 0`` is the lowest heating command, which
still delivers heat. ``u = 1`` is full heat. ``u < 0`` is cooling.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping, Optional, Sequence


# Legacy living-room fudge: pump minimum stored as room internal gain, and a
# scale on the rated curve. Migration recognises this pair and stops using it.
LEGACY_PUMP_BASE_INTERNAL_GAIN_W = 1550.0
LEGACY_PUMP_POWER_SCALE = 0.15

_COP_MIN = 1.0
_COP_MAX = 8.0
_MIN_HEATING_W = 50.0
_MIN_ELECTRICAL_W = 20.0


@dataclass(frozen=True)
class MeteredHeatPumpCurve:
    """Q and P as functions of activation ``u`` and outdoor temperature [°C].

    Heating, ``u`` in [0, 1]::

        Q = q0 + q_u * u + q_t * T_sat     [W]
        P = p0 + p_u * u + p_t * T_sat     [W]

    ``T_sat`` clamps outdoor temperature to ``[t_min_c, t_max_c]``. ``Q`` and
    ``P`` are then kept positive and the heating coefficient of performance
    stays inside ``[1, 8]``.
    """

    q0_w: float
    q_u_w: float
    q_t_w_per_k: float
    p0_w: float
    p_u_w: float
    p_t_w_per_k: float
    t_min_c: float = -15.0
    t_max_c: float = 12.0
    cooling_cop: float = 2.5

    def __post_init__(self) -> None:
        if self.q_u_w <= 0.0:
            raise ValueError("heating power must increase with command")
        if self.p_u_w < 0.0:
            raise ValueError("electrical power must not fall as the command rises")
        if self.t_max_c <= self.t_min_c:
            raise ValueError("outdoor clamp range is empty")
        if not math.isfinite(self.cooling_cop) or self.cooling_cop <= 0.0:
            raise ValueError("cooling coefficient of performance must be positive")

    def saturate_outdoor(self, outdoor_temp: float) -> float:
        return min(self.t_max_c, max(self.t_min_c, float(outdoor_temp)))

    def _heating_raw(self, u: float, outdoor_temp: float) -> tuple[float, float]:
        command = min(1.0, max(0.0, float(u)))
        temp = self.saturate_outdoor(outdoor_temp)
        heat = self.q0_w + self.q_u_w * command + self.q_t_w_per_k * temp
        electrical = self.p0_w + self.p_u_w * command + self.p_t_w_per_k * temp
        heat = max(_MIN_HEATING_W, heat)
        electrical = max(_MIN_ELECTRICAL_W, electrical)
        if electrical > heat:
            electrical = heat  # COP would have been below 1
        if heat / electrical > _COP_MAX:
            electrical = heat / _COP_MAX
        return heat, electrical

    def heating_power(self, u: float, outdoor_temp: float) -> float:
        """Delivered heating power [W] at activation ``u`` in [0, 1]."""

        return self._heating_raw(u, outdoor_temp)[0]

    def electrical_power(self, u: float, outdoor_temp: float) -> float:
        """Electrical draw [W]. Cooling uses ``|u|`` on the same electrical fit."""

        command = abs(float(u))
        return self._heating_raw(command, outdoor_temp)[1]

    def cooling_power(self, u: float, outdoor_temp: float) -> float:
        """Heat removal [W], negative. ``u`` is the signed activation."""

        command = min(1.0, max(0.0, -float(u)))
        if command == 0.0:
            return 0.0
        electrical = self._heating_raw(command, outdoor_temp)[1]
        cop = min(_COP_MAX, max(_COP_MIN, float(self.cooling_cop)))
        return -cop * electrical

    def thermal_power(self, u: float, outdoor_temp: float) -> float:
        """Signed thermal power [W]. Positive heats the room."""

        if float(u) < 0.0:
            return self.cooling_power(u, outdoor_temp)
        return self.heating_power(u, outdoor_temp)

    def cop(self, u: float, outdoor_temp: float) -> float:
        """Coefficient of performance, always positive while the unit runs."""

        if float(u) < 0.0:
            if -float(u) <= 0.0:
                return min(_COP_MAX, max(_COP_MIN, float(self.cooling_cop)))
            return min(_COP_MAX, max(_COP_MIN, float(self.cooling_cop)))
        heat, electrical = self._heating_raw(u, outdoor_temp)
        return heat / electrical

    def max_heating_power(self, outdoor_temp: float) -> float:
        return self.heating_power(1.0, outdoor_temp)

    def max_cooling_power(self, outdoor_temp: float) -> float:
        """Cooling capacity [W], as a positive heat-removal magnitude."""

        return abs(self.cooling_power(-1.0, outdoor_temp))


def living_room_metered_curve() -> MeteredHeatPumpCurve:
    """Mitsubishi mini-split fit from ``sensor.heat_pump_energi``, 8 Nov–1 Dec 2026.

    Daily means of metered electrical power and of that power times the
    heat pump's outdoor COP. Least squares::

        Q ≈ 2085.31 + 724.44·u − 108.49·T_out    [W]
        P ≈ 519.48 + 140.12·u − 39.03·T_out      [W]

    Marcus's rounded daily description (2312 + 344·u − 101·T) sits within
    about 160 W of this fit. These coefficients are the shipped default.
    """

    return MeteredHeatPumpCurve(
        q0_w=2085.31,
        q_u_w=724.44,
        q_t_w_per_k=-108.49,
        p0_w=519.48,
        p_u_w=140.12,
        p_t_w_per_k=-39.03,
        t_min_c=-15.0,
        t_max_c=12.0,
        cooling_cop=2.5,
    )


def curve_from_mapping(raw: Mapping[str, object]) -> MeteredHeatPumpCurve:
    """Build a curve from a config or parameter-store mapping."""

    def num(key: str, default: float | None = None) -> float:
        if key not in raw or raw[key] is None:
            if default is None:
                raise ValueError(f"metered curve is missing {key}")
            return float(default)
        return float(raw[key])  # type: ignore[arg-type]

    return MeteredHeatPumpCurve(
        q0_w=num("q0_w"),
        q_u_w=num("q_u_w"),
        q_t_w_per_k=num("q_t_w_per_k"),
        p0_w=num("p0_w"),
        p_u_w=num("p_u_w"),
        p_t_w_per_k=num("p_t_w_per_k"),
        t_min_c=num("t_min_c", -15.0),
        t_max_c=num("t_max_c", 12.0),
        cooling_cop=num("cooling_cop", 2.5),
    )


def curve_to_mapping(curve: MeteredHeatPumpCurve) -> dict[str, float]:
    return {
        "q0_w": curve.q0_w,
        "q_u_w": curve.q_u_w,
        "q_t_w_per_k": curve.q_t_w_per_k,
        "p0_w": curve.p0_w,
        "p_u_w": curve.p_u_w,
        "p_t_w_per_k": curve.p_t_w_per_k,
        "t_min_c": curve.t_min_c,
        "t_max_c": curve.t_max_c,
        "cooling_cop": curve.cooling_cop,
    }


def estimate_metered_curve(
    samples: Sequence[tuple[float, float, float, float]],
    *,
    cooling_cop: float = 2.5,
    min_rows: int = 8,
) -> Optional[MeteredHeatPumpCurve]:
    """Least-squares fit of ``Q`` and ``P`` from ``(u, T_out, q_heat_W, p_elec_W)``.

    Returns ``None`` when there are too few finite rows, or when the fit is
    not monotone in the command. The caller keeps the shipped curve.
    """

    import numpy as np

    rows = []
    for sample in samples:
        u, temp, heat, electrical = (float(v) for v in sample)
        if all(math.isfinite(v) for v in (u, temp, heat, electrical)):
            rows.append((min(1.0, max(0.0, u)), temp, heat, electrical))
    if len(rows) < min_rows:
        return None
    design = np.array([[1.0, u, temp] for u, temp, _, _ in rows], dtype=float)
    heat = np.array([row[2] for row in rows], dtype=float)
    electrical = np.array([row[3] for row in rows], dtype=float)
    q_coef, _, _, _ = np.linalg.lstsq(design, heat, rcond=None)
    p_coef, _, _, _ = np.linalg.lstsq(design, electrical, rcond=None)
    if float(q_coef[1]) <= 0.0 or float(p_coef[1]) < 0.0:
        return None
    temps = [row[1] for row in rows]
    t_min = min(-15.0, math.floor(min(temps) - 2.0))
    t_max = max(temps)
    # Shrink the warm end until both curves stay positive at u = 0.
    for _ in range(40):
        q_edge = float(q_coef[0]) + float(q_coef[2]) * t_max
        p_edge = float(p_coef[0]) + float(p_coef[2]) * t_max
        if q_edge >= _MIN_HEATING_W and p_edge >= _MIN_ELECTRICAL_W:
            break
        t_max -= 1.0
    if t_max <= t_min:
        return None
    try:
        return MeteredHeatPumpCurve(
            q0_w=float(q_coef[0]),
            q_u_w=float(q_coef[1]),
            q_t_w_per_k=float(q_coef[2]),
            p0_w=float(p_coef[0]),
            p_u_w=float(p_coef[1]),
            p_t_w_per_k=float(p_coef[2]),
            t_min_c=float(t_min),
            t_max_c=float(t_max),
            cooling_cop=cooling_cop,
        )
    except ValueError:
        return None
