"""Build Ingress forecast payloads from the last App control cycle."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

from heatingassistant.engine import const
from heatingassistant.engine.naming import room_slug
from heatingassistant.engine.schedule_control import (
    ControlTrajectory,
    step_setpoint_offset,
)


def build_app_forecast_payload(
    *,
    rooms: list[Mapping[str, Any]],
    room_temperatures: Mapping[str, float | None],
    outdoor_temp: float | None,
    energy_price: float | None,
    snapshot: Mapping[str, Any],
    plot_forecast_hours: float | None = None,
    now: datetime | None = None,
    room_power_meta: Mapping[str, Mapping[str, float]] | None = None,
    control_trajectory: ControlTrajectory | None = None,
    room_capacity: Callable[[str, float], float | None] | None = None,
    room_cooling_capacity: Callable[[str, float], float | None] | None = None,
    outdoor_history: list[Mapping[str, Any]] | None = None,
    room_datasheet_bounds: Callable[[str, float], Mapping[str, float] | None] | None = None,
) -> dict[str, Any]:
    """Assemble dashboard forecast arrays from cached MPC trajectories.

    Timestamps use ``now + k·dt`` with ``dt`` from the control snapshot
    (``update_interval``). A bridge sample at ``now`` mirrors the classic
    coordinator payload shape expected by Ingress charts.

    When ``control_trajectory`` is provided, per-step setpoint / comfort
    corridors follow the schedule projection (SWD-286). Otherwise the room's
    static setpoint ± comfort_offset is held flat across the horizon.

    Room keys use :func:`room_slug` so they match synthetic entity / UI slugs.

    Each step's ``heating_capacity`` is the heat limit at that step's outdoor
    temperature: from the plan's ``power_trace`` when present, else from
    ``room_capacity(room, outdoor)``, else the current capacity. Steps also
    carry ``delivered_thermal_power_W``, ``max_heating_power_W``,
    ``max_cooling_power_W``, ``electrical_power_W`` and ``cop`` when the plan
    has a power trace.

    Power-bound contract (display). ``max_heating_power_W`` and
    ``max_cooling_power_W`` are the *reachable* limits: the heat the
    controller can command at ``u = 1`` and the cooling magnitude at
    ``u = -1``. They come from ``room_capacity`` and ``room_cooling_capacity``,
    the same functions as the forecast. On the meter-fit model those
    functions already are the commandable limits.

    When ``outdoor_history`` is given, each room gets
    ``power_bounds_history``, oldest first, one point per stored outdoor
    sample inside the plot window::

        {"time": "...", "max_heating_power_W": 3010.5, "max_cooling_power_W": 1158.4}

    Cooling is ``0`` when the room cannot cool. The key is omitted when
    ``outdoor_history`` is omitted, so older callers keep today's payload.
    An empty list is an empty array; the plot then keeps the flat history.

    Optional datasheet references, added later without renaming or removing
    the reachable fields, on each history point and on each forecast step
    that has an outdoor temperature:

        "datasheet_max_heating_power_W", "datasheet_max_cooling_power_W"

    They appear only when ``room_datasheet_bounds(room, outdoor)`` returns
    them. Absent means there is no separate datasheet envelope to draw.
    The current source parameters are used for the whole history window.
    """

    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    dt = float(snapshot.get("dt") or 900.0)
    predictions = list(snapshot.get("predictions") or [])
    linearised = list(snapshot.get("linearised_predictions") or [])
    heating_schedule = list(snapshot.get("heating_schedule") or [])
    power_trace = list(snapshot.get("power_trace") or [])
    outdoor_forecast = list(snapshot.get("outdoor_forecast") or [])
    solar_forecast = list(snapshot.get("solar_forecast") or [])
    filtered_temps = snapshot.get("filtered_temperatures") or {}
    if not isinstance(filtered_temps, Mapping):
        filtered_temps = {}
    power_meta = room_power_meta or {}

    n_pred = len(predictions)
    if plot_forecast_hours is not None and dt > 0:
        target_steps = max(0, int(round(float(plot_forecast_hours) * 3600.0 / dt)))
    else:
        target_steps = n_pred
    main_n = min(target_steps, n_pred) if n_pred else 0
    extra = max(0, target_steps - n_pred) if n_pred > 0 else 0

    rooms_payload: dict[str, Any] = {}
    for room in rooms:
        name = room.get("name")
        if not isinstance(name, str) or not name:
            continue
        slug = room_slug(name)
        base_setpoint = _as_float(room.get("setpoint"), 21.0)
        base_comfort = _as_float(room.get("comfort_offset"), 2.0)
        room_enabled = bool(room.get("enabled", True))
        current_temp = room_temperatures.get(name)
        if current_temp is None:
            current_temp = _as_float(room.get("temperature"), base_setpoint)
        # Bridge from EKF estimated output when available (classic forecast
        # sensor behaviour); fall back to measured room temperature.
        estimated = filtered_temps.get(name)
        if estimated is None:
            bridge_temp = float(current_temp)
        else:
            try:
                bridge_temp = float(estimated)
            except (TypeError, ValueError):
                bridge_temp = float(current_temp)
        meta = dict(power_meta.get(name) or {})

        bridge_capacity = _capacity_at(
            power_meta, name, outdoor_temp if outdoor_temp is not None else None,
            room_capacity,
        )
        now_sp, now_off, now_on = step_setpoint_offset(
            control_trajectory,
            name,
            0,
            fallback_setpoint=base_setpoint,
            fallback_offset=base_comfort,
            fallback_enabled=room_enabled,
        )
        now_on = now_on and room_enabled
        forecast: list[dict[str, Any]] = [
            {
                "time": now.isoformat(),
                "temperature": round(bridge_temp, 2),
                "linearised_temperature": round(bridge_temp, 2),
                "heating_power": _step_heating(heating_schedule, 0, name),
                "solar_gain": _step_solar(solar_forecast, 0, name),
                "outdoor_temp": None if outdoor_temp is None else round(float(outdoor_temp), 2),
                "setpoint": round(now_sp, 2) if now_on else None,
                "constraint_upper": round(now_sp + now_off, 2) if now_on else None,
                "constraint_lower": round(now_sp - now_off, 2) if now_on else None,
                "enabled": now_on,
            }
        ]
        if bridge_capacity is not None:
            forecast[0]["heating_capacity"] = bridge_capacity

        trajectory: list[float] = []
        sp_arr = (
            control_trajectory.setpoints.get(name) if control_trajectory else None
        )
        for i in range(main_n):
            step_time = now + timedelta(seconds=dt * (i + 1))
            # Wall-clock alignment: forecast point at now+(i+1)·dt uses
            # trajectory step i+1 (k=0 is "now"). Clamp to the last known
            # step when the plot horizon exceeds the trajectory length.
            traj_idx = i + 1
            if sp_arr is not None and len(sp_arr) > 0:
                traj_idx = min(traj_idx, len(sp_arr) - 1)
            step_sp, step_off, step_on = step_setpoint_offset(
                control_trajectory,
                name,
                traj_idx if control_trajectory is not None else i,
                fallback_setpoint=base_setpoint,
                fallback_offset=base_comfort,
                fallback_enabled=room_enabled,
            )
            step_on = step_on and room_enabled
            entry: dict[str, Any] = {
                "time": step_time.isoformat(),
                "setpoint": round(step_sp, 2) if step_on else None,
                "constraint_upper": round(step_sp + step_off, 2) if step_on else None,
                "constraint_lower": round(step_sp - step_off, 2) if step_on else None,
                "enabled": step_on,
            }
            pred = predictions[i] if isinstance(predictions[i], Mapping) else {}
            temp = pred.get(name)
            if temp is not None:
                temp_r = round(float(temp), 2)
                trajectory.append(temp_r)
                entry["temperature"] = temp_r
            power = _step_heating(heating_schedule, i, name)
            if power is not None:
                entry["heating_power"] = power
            # solar_forecast is N+1 (index 0 = now); future step i uses i+1.
            solar = _step_solar(solar_forecast, i + 1, name)
            if solar is None:
                solar = _step_solar(solar_forecast, i, name)
            if solar is not None:
                entry["solar_gain"] = solar
            step_outdoor: float | None = None
            if i < len(outdoor_forecast):
                step_outdoor = float(outdoor_forecast[i])
                entry["outdoor_temp"] = round(step_outdoor, 2)
            trace = _step_trace(power_trace, i, name)
            capacity = trace.get("max_heating_power_W")
            if capacity is None:
                capacity = _capacity_at(power_meta, name, step_outdoor, room_capacity)
            if capacity is not None:
                entry["heating_capacity"] = capacity
            entry.update(trace)
            if i < len(linearised) and isinstance(linearised[i], Mapping):
                lin = linearised[i].get(name)
                if lin is not None:
                    entry["linearised_temperature"] = round(float(lin), 2)
            forecast.append(entry)

        # Hold final actuation flat when the plot horizon exceeds the MPC horizon.
        if extra > 0 and main_n > 0:
            last_power = _step_heating(heating_schedule, main_n - 1, name)
            last_solar = _step_solar(solar_forecast, main_n, name)
            if last_solar is None:
                last_solar = _step_solar(solar_forecast, main_n - 1, name)
            last_outdoor = (
                float(outdoor_forecast[min(main_n - 1, len(outdoor_forecast) - 1)])
                if outdoor_forecast
                else outdoor_temp
            )
            last_temp = trajectory[-1] if trajectory else bridge_temp
            last_lin = None
            if main_n - 1 < len(linearised) and isinstance(linearised[main_n - 1], Mapping):
                raw_lin = linearised[main_n - 1].get(name)
                if raw_lin is not None:
                    last_lin = round(float(raw_lin), 2)
            last_trace = _step_trace(power_trace, main_n - 1, name)
            last_capacity = last_trace.get("max_heating_power_W")
            if last_capacity is None:
                last_capacity = _capacity_at(power_meta, name, last_outdoor, room_capacity)
            last_sp, last_off, last_on = step_setpoint_offset(
                control_trajectory,
                name,
                max(0, (len(sp_arr) - 1) if sp_arr is not None else main_n - 1),
                fallback_setpoint=base_setpoint,
                fallback_offset=base_comfort,
                fallback_enabled=room_enabled,
            )
            last_on = last_on and room_enabled
            for k in range(extra):
                step_time = now + timedelta(seconds=dt * (main_n + k + 1))
                entry = {
                    "time": step_time.isoformat(),
                    "temperature": last_temp,
                    "setpoint": round(last_sp, 2) if last_on else None,
                    "constraint_upper": round(last_sp + last_off, 2) if last_on else None,
                    "constraint_lower": round(last_sp - last_off, 2) if last_on else None,
                    "enabled": last_on,
                    "extended": True,
                }
                if last_lin is not None:
                    entry["linearised_temperature"] = last_lin
                if last_power is not None:
                    entry["heating_power"] = last_power
                if last_solar is not None:
                    entry["solar_gain"] = last_solar
                if last_outdoor is not None:
                    entry["outdoor_temp"] = round(float(last_outdoor), 2)
                if last_capacity is not None:
                    entry["heating_capacity"] = last_capacity
                entry.update(last_trace)
                forecast.append(entry)
                trajectory.append(last_temp)

        if room_datasheet_bounds is not None:
            for entry in forecast:
                outdoor_value = entry.get("outdoor_temp")
                if outdoor_value is None:
                    continue
                _merge_datasheet_bounds(
                    entry, name, float(outdoor_value), room_datasheet_bounds
                )

        room_block: dict[str, Any] = {
            "trajectory": trajectory,
            "forecast": forecast,
            "setpoint": round(now_sp, 2),
            "comfort_offset": now_off,
            "horizon_steps": n_pred,
            "plot_horizon_steps": target_steps,
            "step_seconds": dt,
            "horizon_minutes": round(n_pred * dt / 60.0, 1) if n_pred else 0.0,
        }
        for key in (
            "max_power",
            "current_rated_max_power",
            "current_max_power",
            "max_cooling_power",
        ):
            if key in meta:
                room_block[key] = meta[key]
        if room.get(const.CONF_ROOM_WATCH_ONLY) is True:
            room_block["watch_only"] = True
        if outdoor_history is not None:
            room_block["power_bounds_history"] = _power_bounds_history(
                name,
                outdoor_history,
                room_capacity,
                room_cooling_capacity,
                room_datasheet_bounds,
            )
        if room_datasheet_bounds is not None:
            for entry in forecast:
                outdoor_value = entry.get("outdoor_temp")
                if outdoor_value is None:
                    continue
                _merge_datasheet_bounds(entry, name, float(outdoor_value), room_datasheet_bounds)
        rooms_payload[slug] = room_block

    outdoor_data: list[dict[str, Any]] = [
        {
            "time": now.isoformat(),
            "outdoor_temp": None if outdoor_temp is None else round(float(outdoor_temp), 2),
        }
    ]
    for i in range(max(main_n + extra, 0)):
        step_time = now + timedelta(seconds=dt * (i + 1))
        if i < len(outdoor_forecast):
            value = outdoor_forecast[i]
        elif outdoor_forecast:
            value = outdoor_forecast[-1]
        else:
            value = outdoor_temp
        outdoor_data.append(
            {
                "time": step_time.isoformat(),
                "outdoor_temp": None if value is None else round(float(value), 2),
            }
        )

    price_data: list[dict[str, Any]] = []
    price_series = list(snapshot.get("price_forecast") or [])
    if price_series:
        for i, price in enumerate(price_series):
            price_data.append(
                {
                    "time": (now + timedelta(seconds=dt * i)).isoformat(),
                    "price": round(float(price), 5),
                }
            )
    elif energy_price is not None:
        # Persist the latest scalar price across the horizon when no day-ahead
        # attribute series was available (SWD-277/278).
        steps = max(main_n + extra, n_pred, 1)
        for i in range(steps):
            price_data.append(
                {
                    "time": (now + timedelta(seconds=dt * i)).isoformat(),
                    "price": round(float(energy_price), 5),
                }
            )

    return {
        "rooms": rooms_payload,
        "outdoor_forecast": outdoor_data,
        "price_forecast": price_data,
        "step_seconds": dt,
        "plot_forecast_hours": plot_forecast_hours,
        "mode": snapshot.get("mode"),
    }


def _as_float(value: Any, default: float) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _optional_round_temp(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _step_named_temp(
    schedule: list[Any], index: int, room_name: str
) -> float | None:
    if index >= len(schedule) or not isinstance(schedule[index], Mapping):
        return None
    return _optional_round_temp(schedule[index].get(room_name))


def _step_heating(
    schedule: list[Any], index: int, room_name: str
) -> float | None:
    if index >= len(schedule) or not isinstance(schedule[index], Mapping):
        return None
    value = schedule[index].get(room_name)
    if value is None:
        return None
    return round(float(value), 1)


def _step_solar(schedule: list[Any], index: int, room_name: str) -> float | None:
    if index >= len(schedule) or not isinstance(schedule[index], Mapping):
        return None
    value = schedule[index].get(room_name)
    if value is None:
        return None
    return round(float(value), 1)


_DATASHEET_BOUND_KEYS = (
    "datasheet_max_heating_power_W",
    "datasheet_max_cooling_power_W",
)


def _power_bounds_history(
    room_name: str,
    outdoor_history: list[Mapping[str, Any]],
    room_capacity: Callable[[str, float], float | None] | None,
    room_cooling_capacity: Callable[[str, float], float | None] | None,
    room_datasheet_bounds: Callable[[str, float], Mapping[str, float] | None] | None,
) -> list[dict[str, Any]]:
    """Reachable heating and cooling limits at each stored outdoor sample.

    ``max_heating_power_W`` is ``room_capacity`` (the forecast's heating
    capacity). ``max_cooling_power_W`` is the cooling magnitude, 0 when the
    room cannot cool. Optional datasheet keys are copied through unchanged
    in name so a later envelope can fill them without reshaping the array.
    """

    rows: list[dict[str, Any]] = []
    for sample in outdoor_history:
        if not isinstance(sample, Mapping):
            continue
        stamp = sample.get("time")
        if not isinstance(stamp, str) or not stamp:
            continue
        try:
            outdoor = float(sample.get("outdoor_temp"))
        except (TypeError, ValueError):
            continue
        if outdoor != outdoor:
            continue
        heating = _capacity_at({}, room_name, outdoor, room_capacity)
        if heating is None:
            continue
        cooling = _capacity_at({}, room_name, outdoor, room_cooling_capacity)
        row: dict[str, Any] = {
            "time": stamp,
            "max_heating_power_W": heating,
            "max_cooling_power_W": 0.0 if cooling is None else cooling,
        }
        _merge_datasheet_bounds(row, room_name, outdoor, room_datasheet_bounds)
        rows.append(row)
    return rows


def _merge_datasheet_bounds(
    entry: dict[str, Any],
    room_name: str,
    outdoor_temp: float,
    room_datasheet_bounds: Callable[[str, float], Mapping[str, float] | None] | None,
) -> None:
    """Add optional datasheet reference watts. Existing keys are left as they are."""

    if room_datasheet_bounds is None:
        return
    try:
        raw = room_datasheet_bounds(room_name, float(outdoor_temp))
    except (TypeError, ValueError):
        return
    if not isinstance(raw, Mapping):
        return
    for key in _DATASHEET_BOUND_KEYS:
        if key not in raw or raw[key] is None:
            continue
        try:
            entry[key] = round(float(raw[key]), 1)
        except (TypeError, ValueError):
            continue


_TRACE_KEYS = (
    "delivered_thermal_power_W",
    "max_heating_power_W",
    "max_cooling_power_W",
    "electrical_power_W",
    "cop",
    # Optional. Reachable limits stay in the max_* fields.
    "datasheet_max_heating_power_W",
    "datasheet_max_cooling_power_W",
    # Cooling steps only. Not the planner cost.
    "eer",
)


def _step_trace(power_trace: list[Any], index: int, room_name: str) -> dict[str, Any]:
    """Heat limits, electrical power and COP for one plan step, if traced."""

    if index < 0 or index >= len(power_trace) or not isinstance(power_trace[index], Mapping):
        return {}
    raw = power_trace[index].get(room_name)
    if not isinstance(raw, Mapping):
        return {}
    out: dict[str, Any] = {}
    for key in _TRACE_KEYS:
        value = raw.get(key)
        if value is None:
            if key == "cop" and key in raw:
                out[key] = None
            continue
        try:
            places = 3 if key == "cop" else 2 if key == "eer" else 1
            out[key] = round(float(value), places)
        except (TypeError, ValueError):
            continue
    return out


def _capacity_at(
    power_meta: Mapping[str, Mapping[str, float]],
    room_name: str,
    outdoor_temp: float | None,
    room_capacity: Callable[[str, float], float | None] | None = None,
) -> float | None:
    """Heating capacity for a step at that step's outdoor temperature.

    Uses ``room_capacity(room, outdoor)`` when given and the outdoor
    temperature is known. Falls back to the room's current capacity.
    """

    if room_capacity is not None and outdoor_temp is not None:
        try:
            value = room_capacity(room_name, float(outdoor_temp))
        except (TypeError, ValueError):
            value = None
        if value is not None:
            return round(float(value), 1)
    meta = power_meta.get(room_name)
    if not meta:
        return None
    value = meta.get("current_rated_max_power")
    if value is None:
        value = meta.get("max_power")
    if value is None:
        return None
    return round(float(value), 1)
