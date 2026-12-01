"""Living Room parameter set fitted with the metered heat-pump input.

Train window 8–24 Nov 2026, held out 25 Nov–1 Dec. The pump's heat is the
meter curve, so ``internal_gain`` is only the non-heater residual. Solar
scale is zero: the logged solar series does not line up with the sun model.

The 8–24 Nov fit and the 26 Sep set stay in snapshot history.
``revert_parameters`` promotes a history entry back to active.
"""

from __future__ import annotations

import json
from importlib import resources
from typing import Any, Mapping, MutableMapping

from .const import CONF_ESTIMATED_PARAMS
from .parameter_lifecycle import _MAX_PARAMETER_HISTORY, _active_from_snapshot

_SNAPSHOT_NAME = "living_room_estimated_params.json"


def living_room_snapshot() -> dict[str, Any]:
    text = (
        resources.files("heatingassistant.engine.data")
        .joinpath(_SNAPSHOT_NAME)
        .read_text(encoding="utf-8")
    )
    return json.loads(text)


def _room(active: Mapping[str, Any], name: str = "Living Room") -> Mapping[str, Any] | None:
    rooms = active.get("rooms")
    if not isinstance(rooms, Mapping):
        return None
    room = rooms.get(name)
    return room if isinstance(room, Mapping) else None


def _is_september_set(room: Mapping[str, Any]) -> bool:
    try:
        capacity = float(room.get("thermal_mass"))
        resistance = float(room.get("r_external"))
        solar = float(room.get("solar_scale", 1.0))
    except (TypeError, ValueError):
        return False
    if resistance <= 0.0:
        return False
    heat_loss = 1.0 / resistance
    return (
        2.4e8 <= capacity <= 3.2e8
        and 250.0 <= heat_loss <= 320.0
        and 0.2 <= solar <= 0.35
    )


def _is_november_pump_base(active: Mapping[str, Any]) -> bool:
    """The November fit stored the pump minimum as 1550 W and a 0.15 scale."""

    room = _room(active)
    if room is None:
        return False
    try:
        capacity = float(room.get("thermal_mass"))
        gain = float(room.get("internal_gain", 0.0))
    except (TypeError, ValueError):
        return False
    sources = active.get("sources")
    scale = None
    if isinstance(sources, Mapping):
        for params in sources.values():
            if isinstance(params, Mapping) and "power_scale" in params:
                try:
                    scale = float(params.get("power_scale"))
                except (TypeError, ValueError):
                    continue
                break
    return (
        1.2e7 <= capacity <= 1.5e7
        and abs(gain - 1550.0) <= 1.0
        and scale is not None
        and abs(scale - 0.15) <= 1e-6
    )


def apply_living_room_fit(options: MutableMapping[str, Any]) -> bool:
    """Replace a 26 Sep or November Living Room set with the metered fit.

    The replaced set is inserted at the front of parameter history so it can
    be restored. A snapshot that is already the metered fit is left alone.
    Returns True when ``options`` was changed.
    """

    raw = options.get(CONF_ESTIMATED_PARAMS)
    if not isinstance(raw, Mapping):
        return False
    active = _active_from_snapshot(raw)
    room = _room(active)
    if room is None or not (
        _is_september_set(room) or _is_november_pump_base(active)
    ):
        return False

    packaged = living_room_snapshot()
    fitted = packaged["estimated_params"]["active"]
    history = list(raw.get("history") or [])
    history.insert(0, dict(active))
    snapshot = {
        "active": fitted,
        "history": history[:_MAX_PARAMETER_HISTORY],
        "rooms": fitted.get("rooms", {}),
        "sources": fitted.get("sources", {}),
        "connections": fitted.get("connections", {}),
        "estimated_at": fitted.get("estimated_at"),
        "source": fitted.get("source"),
    }
    options[CONF_ESTIMATED_PARAMS] = snapshot
    return True
