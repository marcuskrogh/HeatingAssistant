"""Per-room controller penalties, with the house value as the fallback.

Three penalties can be set on a room. When a room has no value, it uses the
house-wide number, so an upgrade that only has the old house-wide settings
behaves the same.

* Input rate of movement penalty — quadratic cost on the change in each
  heater command from one step to the next. Stored as
  ``input_rate_of_movement_penalty``. A saved ``smoothing_weight`` is copied
  onto that key.
* Comfort-band violation penalty — quadratic cost on leaving the comfort
  band, plus its linear term.
* Setpoint deviation penalty — quadratic cost on the gap between room
  temperature and the setpoint.

The heater-effort penalty (``energy_weight``) stays one house-wide number.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .const import (
    CONF_INPUT_RATE_OF_MOVEMENT_PENALTY,
    CONF_SMOOTHING_WEIGHT,
    CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT,
    CONF_SOFT_CONSTRAINT_WEIGHT,
    CONF_TRACKING_WEIGHT,
    DEFAULT_INPUT_RATE_OF_MOVEMENT_PENALTY,
)
from .naming import room_slug

# Room-config keys for the three penalties. The linear comfort-band term is
# part of the comfort-band violation penalty.
PER_ROOM_CONTROLLER_WEIGHTS: tuple[str, ...] = (
    CONF_INPUT_RATE_OF_MOVEMENT_PENALTY,
    CONF_SOFT_CONSTRAINT_WEIGHT,
    CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT,
    CONF_TRACKING_WEIGHT,
)

_ROOM_ATTR = {
    CONF_INPUT_RATE_OF_MOVEMENT_PENALTY: "input_rate_of_movement_penalty",
    CONF_SOFT_CONSTRAINT_WEIGHT: "soft_constraint_weight",
    CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT: "soft_constraint_linear_weight",
    CONF_TRACKING_WEIGHT: "tracking_weight",
}


def coerce_optional_weight(value: Any) -> float | None:
    """Return a penalty, or None when the room should inherit the house value.

    Blank and null mean inherit. A negative number is rejected.
    """

    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"controller penalty must be a number; got {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"controller penalty must be finite; got {number}")
    if number < 0.0:
        raise ValueError(f"controller penalty must be >= 0; got {number}")
    return number


def configured_rate_penalty(config: Mapping[str, Any], default: float | None = None) -> float:
    """House input rate of movement penalty, accepting the legacy stored key."""

    fallback = (
        DEFAULT_INPUT_RATE_OF_MOVEMENT_PENALTY if default is None else float(default)
    )
    if CONF_INPUT_RATE_OF_MOVEMENT_PENALTY in config and config[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] is not None:
        return float(config[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY])
    if CONF_SMOOTHING_WEIGHT in config and config[CONF_SMOOTHING_WEIGHT] is not None:
        return float(config[CONF_SMOOTHING_WEIGHT])
    return fallback


def migrate_stored_rate_penalty(config: dict[str, Any]) -> bool:
    """Copy a stored ``smoothing_weight`` onto ``input_rate_of_movement_penalty``.

    The new key wins when both are present. The old key is removed. The same
    rule applies to each room. Returns True when ``config`` changed.
    """

    changed = _migrate_mapping(config)
    rooms = config.get("rooms")
    if isinstance(rooms, list):
        for room in rooms:
            if isinstance(room, dict):
                changed = _migrate_mapping(room) or changed
    return changed


def _migrate_mapping(mapping: dict[str, Any]) -> bool:
    if CONF_SMOOTHING_WEIGHT not in mapping:
        return False
    legacy = mapping.pop(CONF_SMOOTHING_WEIGHT)
    current = mapping.get(CONF_INPUT_RATE_OF_MOVEMENT_PENALTY)
    if current is None:
        mapping[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] = legacy
    return True


def normalize_rate_penalty_overrides(overrides: Mapping[str, Any]) -> dict[str, Any]:
    """Return overrides with the legacy rate-penalty key renamed."""

    out = dict(overrides)
    if CONF_INPUT_RATE_OF_MOVEMENT_PENALTY not in out and CONF_SMOOTHING_WEIGHT in out:
        out[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] = out[CONF_SMOOTHING_WEIGHT]
    out.pop(CONF_SMOOTHING_WEIGHT, None)
    return out


def resolved_weight(room_value: float | None, house_value: float) -> float:
    """Room value when set, otherwise the house value. Both must be >= 0."""

    house = float(house_value)
    if house < 0.0:
        raise ValueError(f"house controller penalty must be >= 0; got {house}")
    if room_value is None:
        return house
    room = float(room_value)
    if room < 0.0:
        raise ValueError(f"room controller penalty must be >= 0; got {room}")
    return room


def output_weight_vector(
    room_values: Sequence[float | None],
    house_value: float,
) -> np.ndarray:
    """One penalty per room (output), inheriting the house value where unset."""

    return np.asarray(
        [resolved_weight(value, house_value) for value in room_values],
        dtype=float,
    )


def input_rate_vector(
    source_rooms: Sequence[str],
    rate_by_room: Mapping[str, float | None],
    house_value: float,
) -> np.ndarray:
    """One input rate of movement penalty per heater command.

    A heater uses the penalty of the room it heats. Several heaters in one
    room share that room's penalty. An unknown room inherits the house value.
    """

    return np.asarray(
        [
            resolved_weight(rate_by_room.get(room), house_value)
            for room in source_rooms
        ],
        dtype=float,
    )


def diagonal_matrix(values: np.ndarray) -> np.ndarray:
    """Square diagonal matrix. A zero-length vector yields a (0, 0) matrix."""

    vector = np.asarray(values, dtype=float).reshape(-1)
    return np.diag(vector)


def horizon_weight_profile(values: np.ndarray, horizon: int) -> np.ndarray:
    """Repeat a per-output penalty on every step, shape ``(horizon, n_outputs)``.

    The linear planner accepts a comfort-band penalty as a scalar, one number
    per step, or a full ``(horizon, n_outputs)`` table. A length-``n_outputs``
    vector is not that table: when the horizon happens to equal the room
    count it would be read as one number per step. Repeating the row makes
    the per-room penalty unambiguous.
    """

    row = np.asarray(values, dtype=float).reshape(1, -1)
    steps = int(horizon)
    if steps < 1:
        raise ValueError(f"horizon must be >= 1; got {horizon}")
    return np.repeat(row, steps, axis=0)


def weight_from_room_config(room_cfg: Mapping[str, Any], key: str) -> float | None:
    """Optional penalty on a room config dict. A missing key inherits."""

    if key in room_cfg:
        return coerce_optional_weight(room_cfg.get(key))
    if key == CONF_INPUT_RATE_OF_MOVEMENT_PENALTY and CONF_SMOOTHING_WEIGHT in room_cfg:
        return coerce_optional_weight(room_cfg.get(CONF_SMOOTHING_WEIGHT))
    return None


def rate_penalty_by_room(model: Any, room_names: Sequence[str]) -> dict[str, float | None]:
    """Optional input rate of movement penalty stored on each room. None inherits."""

    rooms = getattr(model, "rooms", {}) or {}
    out: dict[str, float | None] = {}
    for name in room_names:
        room = rooms.get(name)
        out[name] = _room_attr(room, CONF_INPUT_RATE_OF_MOVEMENT_PENALTY)
    return out


def output_penalty_values(
    model: Any,
    room_names: Sequence[str],
    key: str,
) -> list[float | None]:
    """Optional per-room output penalty in room order. None inherits."""

    rooms = getattr(model, "rooms", {}) or {}
    return [_room_attr(rooms.get(name), key) for name in room_names]


def _room_attr(room: Any, key: str) -> float | None:
    if room is None:
        return None
    return coerce_optional_weight(getattr(room, _ROOM_ATTR[key], None))


def apply_room_controller_weights(
    rooms: Sequence[Mapping[str, Any]],
    weights: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    """Write per-room penalties onto room config dicts.

    A null entry removes the key so the room inherits the house value.
    Rooms missing from ``weights`` are left unchanged. Keys are matched by
    the app room slug (``Erik's Room`` → ``erik_s_room``) and then by name.
    """

    updated = [dict(room) for room in rooms]
    if not isinstance(weights, Mapping):
        return updated
    for room in updated:
        name = room.get("name")
        if not isinstance(name, str) or not name:
            continue
        entry = weights.get(room_slug(name))
        if entry is None:
            entry = weights.get(name)
        if not isinstance(entry, Mapping):
            continue
        for key in PER_ROOM_CONTROLLER_WEIGHTS:
            if key not in entry:
                continue
            value = coerce_optional_weight(entry.get(key))
            if value is None:
                room.pop(key, None)
                if key == CONF_INPUT_RATE_OF_MOVEMENT_PENALTY:
                    room.pop(CONF_SMOOTHING_WEIGHT, None)
            else:
                room[key] = value
                if key == CONF_INPUT_RATE_OF_MOVEMENT_PENALTY:
                    room.pop(CONF_SMOOTHING_WEIGHT, None)
    return updated


def stamp_room_weight_overrides(model: Any, weights: Mapping[str, Any] | None) -> None:
    """Apply a Tuning draft onto room objects. Null clears a room back to inherit."""

    if not isinstance(weights, Mapping):
        return
    rooms = getattr(model, "rooms", {}) or {}
    for name, room in rooms.items():
        entry = weights.get(room_slug(str(name)))
        if entry is None:
            entry = weights.get(name)
        if not isinstance(entry, Mapping):
            continue
        for key in PER_ROOM_CONTROLLER_WEIGHTS:
            if key not in entry:
                continue
            setattr(room, _ROOM_ATTR[key], coerce_optional_weight(entry.get(key)))


def room_controller_weight_snapshot(
    rooms: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, float | None]]:
    """Per-room penalties for the Tuning panel. Null means the room inherits."""

    snapshot: dict[str, dict[str, float | None]] = {}
    for room in rooms:
        name = room.get("name")
        if not isinstance(name, str) or not name:
            continue
        entry: dict[str, float | None] = {}
        for key in PER_ROOM_CONTROLLER_WEIGHTS:
            if key == CONF_INPUT_RATE_OF_MOVEMENT_PENALTY:
                raw_key = key if key in room else CONF_SMOOTHING_WEIGHT
                if raw_key not in room:
                    entry[key] = None
                    continue
                entry[key] = coerce_optional_weight(room.get(raw_key))
                continue
            if key not in room:
                entry[key] = None
                continue
            entry[key] = coerce_optional_weight(room.get(key))
        snapshot[room_slug(name)] = entry
    return snapshot
