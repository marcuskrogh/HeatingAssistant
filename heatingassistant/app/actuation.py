"""Convert MPC control fractions into Home Assistant heater write payloads.

The thin MQTT bridge is intentionally dumb: it applies domain-specific HA
services from the App's ``tag/out`` value.  Climate heat pumps need
``set_hvac_mode`` + ``set_temperature`` derived from the HeatPump logit
setpoint map (ported from the pre-SWD-262 coordinator actuation path).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from heatingassistant.engine import const
from heatingassistant.engine.heat_sources import HeatPump, HeatSource


def resolve_hp_hvac_mode(
    configured_mode: str,
    supported_modes: Sequence[str] | None,
) -> str:
    """Pick an HA climate mode string the entity advertises."""

    modes = [str(m).lower() for m in (supported_modes or [])]
    configured = str(configured_mode or const.DEFAULT_SOURCE_HVAC_MODE).lower()
    if configured == "heat_cool":
        if "heat_cool" in modes:
            return "heat_cool"
        if "auto" in modes:
            return "auto"
        return "heat_cool"
    if configured == "cool":
        if "cool" in modes:
            return "cool"
        if "dry" in modes:
            return "dry"
        return "fan_only"
    return "heat"


# Minimum time between hvac_mode changes. This is a time hold against rapid
# off/on, not a power dead band and not a hysteresis band.
HVAC_MODE_HOLD_S = 900.0


def climate_hp_command(
    source: HeatPump,
    fraction: float,
    internal_temp: float,
    outdoor_temp: float = 0.0,
    supported_modes: Sequence[str] | None = None,
    min_temp: float | None = None,
    max_temp: float | None = None,
) -> dict[str, Any]:
    """Return ``{hvac_mode, temperature}`` for an enabled heat-pump climate.

    A command of zero writes ``hvac_mode: off``. There is no power dead band.
    The target is limited to the climate entity's own reported ``min_temp`` /
    ``max_temp`` when it reports them (no built-in device constant), so a large
    offset is never rejected by Home Assistant as out of range.
    """

    if abs(float(fraction)) < 1e-9:
        return {"hvac_mode": "off"}
    hvac_mode = resolve_hp_hvac_mode(source.hvac_mode, supported_modes)
    target = float(source.target_temperature(fraction, internal_temp, outdoor_temp))
    return {
        "hvac_mode": hvac_mode,
        "temperature": clamp_to_entity_limits(target, min_temp, max_temp),
    }


def _finite_limit(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def clamp_to_entity_limits(target: float, min_temp: Any = None, max_temp: Any = None) -> float:
    """Limit ``target`` to the entity's reported range; unknown limits are ignored."""

    lo = _finite_limit(min_temp)
    hi = _finite_limit(max_temp)
    if lo is not None and hi is not None and lo > hi:
        return float(target)
    if hi is not None and target > hi:
        target = hi
    if lo is not None and target < lo:
        target = lo
    return float(target)


def hold_hvac_mode(
    payload: Mapping[str, Any],
    *,
    previous_mode: str | None,
    since: float,
    now: float,
    hold_s: float = HVAC_MODE_HOLD_S,
) -> tuple[dict[str, Any], str | None, float]:
    """Keep the last ``hvac_mode`` until ``hold_s`` seconds have passed.

    Returns ``(payload, mode, since)``. A change of setpoint at the same mode
    passes through. This does not create a band of commands that do nothing.
    """

    body = dict(payload)
    mode = body.get("hvac_mode")
    if not isinstance(mode, str):
        return body, previous_mode, since
    if previous_mode is None or mode == previous_mode or mode == "off" or now - since >= hold_s:
        return body, mode, since if mode == previous_mode else now
    if previous_mode == "off":
        return {"hvac_mode": "off"}, previous_mode, since
    body["hvac_mode"] = previous_mode
    return body, previous_mode, since


# Default ``max_temp_offset`` is 5 °C, so this fraction is a 0.5 °C offset
# (0.5 / 5). A whole-degree panel rounds anything under half a degree to its
# own reading (Tuya ``scale_value_back`` is ``round(value * 10**scale)``).
# The Office panel heated while the target equalled that reading, so a
# smaller fraction uses the u = 0 idle command. u at or above this stays a
# pure offset. The entity step is not consulted: this function does not
# receive it, and the Office panel's step is 1 °C.
CLIMATE_THERMOSTAT_IDLE_BELOW_U = 0.1


def climate_thermostat_command(
    source: HeatSource,
    fraction: float,
    internal_temp: float,
    room_temp: float,
    room_setpoint: float,
) -> dict[str, Any]:
    """Return ``{hvac_mode, temperature}`` for a non-HP climate heater.

    A fraction at or above ``CLIMATE_THERMOSTAT_IDLE_BELOW_U`` is a pure
    offset from the heater's own sensor, with no setpoint floor. A smaller
    positive fraction returns exactly the u = 0 idle command: the sensor
    minus ``DEFAULT_IDLE_OFFSET``, plus overshoot when the room is above
    its setpoint. That target is below the sensor, so the panel does not heat.
    """

    if fraction >= CLIMATE_THERMOSTAT_IDLE_BELOW_U:
        target = source.target_temperature(fraction, internal_temp)
        return {"hvac_mode": "heat", "temperature": float(target)}
    idle_offset = float(const.DEFAULT_IDLE_OFFSET)
    overshoot = max(0.0, room_temp - room_setpoint)
    target = internal_temp - (idle_offset + overshoot)
    return {"hvac_mode": "heat", "temperature": float(target)}


def climate_write_payload(
    source: HeatSource,
    fraction: float,
    *,
    enabled: bool,
    internal_temp: float | None,
    outdoor_temp: float,
    room_temp: float | None,
    room_setpoint: float | None,
    supported_modes: Sequence[str] | None = None,
    min_temp: float | None = None,
    max_temp: float | None = None,
) -> dict[str, Any]:
    """Build the climate MQTT ``value`` object for the thin bridge."""

    if not enabled:
        return {"hvac_mode": "off"}

    base = internal_temp
    if base is None:
        base = room_temp if room_temp is not None else 21.0

    if isinstance(source, HeatPump):
        return climate_hp_command(
            source,
            float(fraction),
            float(base),
            outdoor_temp,
            supported_modes,
            min_temp=min_temp,
            max_temp=max_temp,
        )

    rt = float(room_temp) if room_temp is not None else float(base)
    sp = float(room_setpoint) if room_setpoint is not None else float(base)
    return climate_thermostat_command(
        source,
        float(fraction),
        float(base),
        rt,
        sp,
    )


def number_write_payload(fraction: float, *, enabled: bool) -> float:
    """Map control fraction to a 0–100 ``number.set_value`` payload."""

    if not enabled:
        return 0.0
    return float(round(max(0.0, min(1.0, float(fraction))) * 100.0))


def switch_write_payload(fraction: float, *, enabled: bool) -> bool:
    """Map control fraction to on/off for a switch heater."""

    if not enabled:
        return False
    return float(fraction) > 0.5


def coerce_climate_attrs(attributes: Mapping[str, Any] | None) -> dict[str, Any]:
    """Extract climate feedback fields from a tag/in attribute blob."""

    attrs = dict(attributes or {})
    out: dict[str, Any] = {}
    for key in (
        "current_temperature",
        "temperature",
        "hvac_modes",
        "hvac_action",
        "min_temp",
        "max_temp",
    ):
        if key in attrs and attrs[key] is not None:
            out[key] = attrs[key]
    return out
