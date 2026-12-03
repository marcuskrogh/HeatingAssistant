"""Fitted one-node models for the Office and Erik's Room (Mirra, 3 Dec 2026).

The numbers come from the Mirra repository (marcuskrogh/digital-twin-test-bench):
``docs/rooms/OFFICE.md`` (pull request 109) and ``docs/rooms/ERIK_ROOM.md``
(pull request 108). Both were fitted on 6-hour and 36-hour simulation error and
judged on held-out blocks, not on one-step error.

The migration runs once per room. It replaces a room that still carries the
old placeholder (capacity 2.5 MJ/K, thermal resistance 0.05 K/W) and leaves any
room alone that someone has already changed or identified.

What is stored
--------------
* Room config: ``thermal_mass``, ``r_external`` and, for Erik's room, a
  connection to the Living Room.
* The active estimated-parameter snapshot: ``internal_gain`` and ``solar_scale``
  (these two are not read from the room config). The previous active set moves
  to the parameter history with the room's old placeholder values, so
  ``revert_parameters`` restores the room parameters. The heater scale and
  the Erik's-room connection stay as written.
* The non-heat-pump heater of the room (a heat pump is never touched): nameplate 1300 W and a ``power_scale``.
* Erik's room only: its per-room controller penalties (see ``ERIK_PENALTIES``).

Office (heater: 1300 W resistive, efficiency 1)
    capacity 8.0 MJ/K, loss conductance 32.5 W/K, unexplained heat 511 W,
    solar scale 0. Held-out error 1.11 K at 6 h and 1.18 K at 36 h; the
    placeholder gave 2.06 K and 4.07 K. The 511 W is mostly heat from the
    warmer living room, which a one-node model can only carry as a constant.

Erik's room (heater: 1300 W resistive panel, no heat below command 0.1)
    Mirra's model: capacity 1.169 MJ/K, outdoor 8.03 W/K, living room 55 W/K,
    entrance 91.5 W/K, kitchen and office 0, no internal gain, no solar. The
    entrance is not a room in HeatingAssistant, so it cannot be a fixed-
    temperature neighbour here. The entrance (mean 24.6 °C) is within 0.2 K of
    the living room (mean 24.4 °C) over the record, so its conductance is added
    to the living-room connection and the three conductances are refitted on
    the same criterion with the capacity fixed. Result: outdoor 7.15 W/K,
    living room 121.1 W/K (thermal resistance 0.00826 K/W).

    Dead-band heat: the panel gives Q(u) = 1300 (u - 0.1) / 0.9 W for
    u >= 0.1, else 0. The planner and the Kalman filter are linear in the
    command, so the dead band is carried as the least-squares linear gain over
    the recorded commands, sum(u Q) / sum(u^2) = 0.806 of nameplate
    (power_scale 0.806 on 1300 W). The actuation layer already sends the idle
    command for u < 0.1 (``CLIMATE_THERMOSTAT_IDLE_BELOW_U``). The linear
    nameplate model instead gives 0.79 K / 0.86 K error against 0.74 K / 0.85 K
    for the dead-band-equivalent gain.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, MutableMapping
from typing import Any

from .const import (
    CONF_ESTIMATED_PARAMS,
    CONF_HEAT_SOURCES,
    CONF_INPUT_RATE_OF_MOVEMENT_PENALTY,
    CONF_ROOMS,
    CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT,
    CONF_SOFT_CONSTRAINT_WEIGHT,
    CONF_TRACKING_WEIGHT,
    SOURCE_TYPE_ELECTRIC,
    SOURCE_TYPE_HEAT_PUMP,
)
from .parameter_lifecycle import _MAX_PARAMETER_HISTORY, _active_from_snapshot

MIGRATIONS_KEY = "room_fit_migrations"
_FIT_TIME = "2026-12-03T00:00:00+00:00"

PLACEHOLDER_THERMAL_MASS = 2_500_000.0
PLACEHOLDER_R_EXTERNAL = 0.05

OFFICE_ROOM = "Office"
ERIK_ROOM = "Erik's Room"
LIVING_ROOM = "Living Room"

OFFICE_MIGRATION = "office_one_node_2026-12-03"
ERIK_MIGRATION = "erik_one_node_2026-12-03"

#: Per-room penalties recommended for Erik's room (Mirra evidence/swd-694):
#: input rate of movement penalty 200, comfort-band 250 with linear term 100,
#: setpoint deviation 0. Mirra planned 96 steps (24 h); the house horizon
#: (``nmpc_horizon_h``) is shared by all rooms and is not changed here.
ERIK_PENALTIES: dict[str, float] = {
    CONF_INPUT_RATE_OF_MOVEMENT_PENALTY: 200.0,
    CONF_SOFT_CONSTRAINT_WEIGHT: 250.0,
    CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT: 100.0,
    CONF_TRACKING_WEIGHT: 0.0,
}

_NAMEPLATE_W = 1300.0
_ERIK_DEADBAND_LINEAR_GAIN = 0.806
_ERIK_OUTDOOR_W_PER_K = 7.1546
_ERIK_LIVING_W_PER_K = 121.06

OFFICE_FIT: dict[str, Any] = {
    "thermal_mass": 8.0e6,
    "r_external": 1.0 / 32.5,
    "internal_gain": 511.0,
    "solar_scale": 0.0,
    "power_scale": 1.0,
    "source": "mirra-swd-693",
}

ERIK_FIT: dict[str, Any] = {
    "thermal_mass": 1.169e6,
    "r_external": 1.0 / _ERIK_OUTDOOR_W_PER_K,
    "internal_gain": 0.0,
    "solar_scale": 0.0,
    "power_scale": _ERIK_DEADBAND_LINEAR_GAIN,
    "living_room_r_value": 1.0 / _ERIK_LIVING_W_PER_K,
    "source": "mirra-swd-694",
}


def _close(value: Any, target: float, rel: float = 1e-6) -> bool:
    try:
        return math.isclose(float(value), target, rel_tol=rel)
    except (TypeError, ValueError):
        return False


def _is_placeholder(room: Mapping[str, Any]) -> bool:
    return _close(room.get("thermal_mass"), PLACEHOLDER_THERMAL_MASS) and _close(
        room.get("r_external"), PLACEHOLDER_R_EXTERNAL
    )


def _snapshot_room_is_identified(active: Mapping[str, Any], name: str) -> bool:
    rooms = active.get("rooms")
    if not isinstance(rooms, Mapping):
        return False
    entry = rooms.get(name)
    return isinstance(entry, Mapping) and bool(entry.get("is_estimated"))


def _set_snapshot(options: MutableMapping[str, Any], fits: Mapping[str, Mapping[str, Any]]) -> None:
    """Make the fits active. One history entry keeps the placeholders.

    The previous set goes to history with each fitted room as it was (the
    placeholder), so the Tuning page can bring it back in one step.
    """

    raw = options.get(CONF_ESTIMATED_PARAMS)
    raw = raw if isinstance(raw, Mapping) else {}
    active = _active_from_snapshot(raw)
    history = list(raw.get("history") or [])
    previous = dict(active)
    previous_rooms = dict(previous.get("rooms") or {})
    new_active = {k: v for k, v in active.items() if k != "history"}
    rooms = dict(new_active.get("rooms") or {})
    for name, fit in fits.items():
        previous_rooms[name] = {
            "thermal_mass": PLACEHOLDER_THERMAL_MASS,
            "r_external": PLACEHOLDER_R_EXTERNAL,
            "internal_gain": 0.0,
            "solar_scale": 1.0,
            "is_estimated": False,
        }
        rooms[name] = {
            "thermal_mass": float(fit["thermal_mass"]),
            "r_external": float(fit["r_external"]),
            "internal_gain": float(fit["internal_gain"]),
            "solar_scale": float(fit["solar_scale"]),
            "is_estimated": True,
            "estimated_at": _FIT_TIME,
            "estimation_source": str(fit["source"]),
        }
    previous["rooms"] = previous_rooms
    history.insert(0, previous)
    new_active["rooms"] = rooms
    new_active["estimated_at"] = _FIT_TIME
    new_active["source"] = "mirra-swd-693-694"
    sources = dict(new_active.get("sources") or {})
    new_active["sources"] = sources
    snapshot = dict(raw)
    snapshot.update(
        {
            "active": new_active,
            "history": history[:_MAX_PARAMETER_HISTORY],
            "rooms": rooms,
            "sources": sources,
            "connections": dict(new_active.get("connections") or {}),
            "estimated_at": _FIT_TIME,
            "source": new_active["source"],
        }
    )
    options[CONF_ESTIMATED_PARAMS] = snapshot


def _fit_heaters(options: MutableMapping[str, Any], name: str, fit: Mapping[str, Any]) -> None:
    sources = options.get(CONF_HEAT_SOURCES)
    if not isinstance(sources, list):
        return
    for source in sources:
        if not isinstance(source, dict) or source.get("room") != name:
            continue
        if str(source.get("type") or SOURCE_TYPE_ELECTRIC) == SOURCE_TYPE_HEAT_PUMP:
            # A heat pump keeps its outdoor-temperature-dependent COP model.
            continue
        source["max_power"] = _NAMEPLATE_W
        source["power_scale"] = float(fit["power_scale"])


def _fit_room_config(room: dict[str, Any], fit: Mapping[str, Any], rooms: list[Any]) -> None:
    room["thermal_mass"] = float(fit["thermal_mass"])
    room["r_external"] = float(fit["r_external"])
    if "living_room_r_value" in fit and any(
        isinstance(r, Mapping) and r.get("name") == LIVING_ROOM for r in rooms
    ):
        keep = [
            c
            for c in (room.get("connections") or [])
            if isinstance(c, Mapping) and c.get("room") != LIVING_ROOM
        ]
        keep.append({"room": LIVING_ROOM, "r_value": float(fit["living_room_r_value"])})
        room["connections"] = keep


def apply_office_erik_fits(options: MutableMapping[str, Any]) -> bool:
    """Apply the Office and Erik's Room fits once each. True when ``options`` changed.

    A room is skipped (and not marked done) when it does not exist. A room that
    is no longer the placeholder, or that already has an identified parameter
    set, is marked done without changes, so a later restart cannot overwrite it.
    """

    rooms = options.get(CONF_ROOMS)
    if not isinstance(rooms, list):
        return False
    done = list(options.get(MIGRATIONS_KEY) or [])
    changed = False
    snapshot_raw = options.get(CONF_ESTIMATED_PARAMS)
    active = _active_from_snapshot(snapshot_raw if isinstance(snapshot_raw, Mapping) else None)

    fitted: dict[str, Mapping[str, Any]] = {}
    for name, tag, fit in (
        (OFFICE_ROOM, OFFICE_MIGRATION, OFFICE_FIT),
        (ERIK_ROOM, ERIK_MIGRATION, ERIK_FIT),
    ):
        if tag in done:
            continue
        room = next((r for r in rooms if isinstance(r, dict) and r.get("name") == name), None)
        if room is None:
            continue
        done.append(tag)
        changed = True
        if not _is_placeholder(room) or _snapshot_room_is_identified(active, name):
            continue
        _fit_room_config(room, fit, rooms)
        _fit_heaters(options, name, fit)
        fitted[name] = fit
        if name == ERIK_ROOM:
            for key, value in ERIK_PENALTIES.items():
                if room.get(key) is None:
                    room[key] = value
    if fitted:
        _set_snapshot(options, fitted)
    if changed:
        options[MIGRATIONS_KEY] = done
    return changed
