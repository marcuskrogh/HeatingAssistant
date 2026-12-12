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
* The non-heat-pump heater of the room (a heat pump is never touched): nameplate 1300 W.
  There is no heater scale (removed 4 Dec 2026): a model mismatch is carried
  by the room parameters.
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
    command. The 3 Dec set carried the dead band as a heater scale 0.806
    (least-squares linear gain sum(u Q) / sum(u^2)). Heaters are no longer
    scaled (4 Dec 2026), so the room carries it instead: with the plain
    nameplate panel, capacity 1.4504 MJ/K (1.169 / 0.806) and conductances
    refitted on the same criterion (outdoor 8.880 W/K, living room 150.27 W/K)
    give the same error as the scaled set (0.74 K at 6 h, 0.85 K at 36 h).
    Keeping the 3 Dec room with the plain panel gave 0.79 K / 0.86 K.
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
    DEFAULT_MAX_TEMP_OFFSET,
    SOURCE_TYPE_ELECTRIC,
    SOURCE_TYPE_HEAT_PUMP,
)
from .parameter_lifecycle import (
    _MAX_PARAMETER_HISTORY,
    PARAMETER_HISTORY_KEY,
    _active_from_snapshot,
)

MIGRATIONS_KEY = "room_fit_migrations"
LIVING_MIGRATION = "living_room_one_node_2026-12-03"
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
    "source": "mirra-swd-693",
}

#: Erik's Room as written by the 3 Dec migration (heater scale 0.806). Kept to
#: recognise that set; ``apply_no_power_scale`` moves it to ``ERIK_FIT``.
ERIK_FIT_SCALED: dict[str, Any] = {
    "thermal_mass": 1.169e6,
    "r_external": 1.0 / _ERIK_OUTDOOR_W_PER_K,
    "internal_gain": 0.0,
    "solar_scale": 0.0,
    "power_scale": _ERIK_DEADBAND_LINEAR_GAIN,
    "living_room_r_value": 1.0 / _ERIK_LIVING_W_PER_K,
    "source": "mirra-swd-694",
}

_ERIK_NAMEPLATE_CAPACITY = 1.169e6 / _ERIK_DEADBAND_LINEAR_GAIN
_ERIK_NAMEPLATE_OUTDOOR_W_PER_K = 8.880
_ERIK_NAMEPLATE_LIVING_W_PER_K = 150.27

#: Erik's Room with the plain 1300 W panel (no heater scale).
ERIK_FIT: dict[str, Any] = {
    "thermal_mass": _ERIK_NAMEPLATE_CAPACITY,
    "r_external": 1.0 / _ERIK_NAMEPLATE_OUTDOOR_W_PER_K,
    "internal_gain": 0.0,
    "solar_scale": 0.0,
    "living_room_r_value": 1.0 / _ERIK_NAMEPLATE_LIVING_W_PER_K,
    "source": "nameplate-refit-2026-12-04",
}


#: Living Room, Mirra SWD-692 (``docs/rooms``, evidence/swd-692, ``oe-c200``),
#: as written by the 3 Dec migration. Kept to recognise that set;
#: ``apply_no_power_scale`` moves it to the meter fit below.
#: One node with the capacity fixed at 200 MJ/K (the data only fix ratios), loss
#: conductance 42.11 W/K, heat fraction eta 0.6851 (stored as the heat pump's
#: ``power_scale``), solar scale 2.207, unexplained heat -944.4 W. Heat pump
#: (heat mode): minimum load 0.5, so command 0 still delivers half of full-load
#: heat and draws half of full electrical power. Heat is command share times
#: electric power times COP(outdoor temperature) (Carnot ratio, 35 degC supply).
#: The three numbers (rated heat 3589 W and COP 8.5 at 15.7 degC, so 422 W of
#: electric power at full load; Mirra's pump draws 0.42 kW) are least-squares
#: fitted to Mirra's heat on the recorded commands and outdoor temperatures:
#: 69 W RMS on a mean of 1674 W. Mirra's COP also rises at part load, which a
#: map linear in the command cannot hold, so full-command heat is 4 to 15 %
#: high and heat at command 0 is up to 8 % low.
LIVING_FIT_SCALED: dict[str, Any] = {
    "thermal_mass": 200.0e6,
    "r_external": 1.0 / 42.11,
    "internal_gain": -944.4,
    "solar_scale": 2.207,
    "power_scale": 0.6851,
    "source": "mirra-swd-692",
}
LIVING_HEAT_PUMP_SCALED: dict[str, float] = {
    "max_power": 3589.0,
    "cop_rated": 8.5,
    "cop_temp_ref": 15.7,
    "min_load_fraction": 0.5,
}

#: Living Room heat pump re-fitted to the meter (``sensor.heat_pump_energi``,
#: hourly, 8-24 Nov 2026 train, 25 Nov-1 Dec test), with no power scale.
#: Electrical draw P = 399.5 W x (0.72 + 0.28 u) x (1 + 0.0808 (7 - T_out)):
#: daily RMSE 34 W train / 63 W test (R^2 0.86 / 0.70), energy ratio 1.00 /
#: 0.94. The COP curve is the same Carnot curve as ``LIVING_HEAT_PUMP``
#: (8.5 at 15.7 degC = 5.86 at 7 degC): the meter and room temperatures do not
#: identify COP (held-out error is flat for COP 2.6 to 5.9 at 7 degC).
#: Applied together with ``LIVING_METER_FIT_ROOM`` (the heat roughly doubles
#: against the scaled set).
LIVING_HEAT_PUMP_METER_FIT: dict[str, float] = {
    "max_power": 2340.4,
    "cop_rated": 5.859,
    "cop_temp_ref": 7.0,
    "min_load_fraction": 0.7201,
    "elec_temp_coeff": 0.08079,
}
#: Room set that keeps the living-room heat balance with the meter fit:
#: loss conductance 146.45 W/K and internal gain +82.7 W absorb the extra
#: modelled heat (mean 2311 W against 1183 W), capacity and solar unchanged.
#: Free-run RMSE on the test week 0.91 / 1.38 / 0.42 K at 4 / 12 / 24 h,
#: against 0.92 / 1.40 / 0.43 K for the live 2026.12.4 set.
LIVING_METER_FIT_ROOM: dict[str, Any] = {
    "thermal_mass": 200.0e6,
    "r_external": 1.0 / 146.45,
    "internal_gain": 82.7,
    "solar_scale": 2.207,
    "source": "meter-fit-2026-12-04",
}

#: Datasheet pump constants. Not applied by any migration: the live Living
#: Room stays on ``LIVING_HEAT_PUMP_METER_FIT`` until ``capacity_curve`` is set,
#: and that waits until the envelope and the command mapping are installed
#: together. ``q_max`` is the datasheet envelope (up to 6.3 kW). With the
#: MEASURED command shares, ``heating_capacity`` (the planner limit at u = 1)
#: is the reachable heat, about 2.2 kW at 7 °C, not 6.3 kW.
#: Living Room heat pump from the Mitsubishi MSZ-LN25VG + MUZ-LN25VGHZ
#: documentation, nothing fitted: capacity 2.3 / 3.2 / 6.3 kW at -25 / -15 /
#: +7 C, COP 5.52 at 3.2 kW and 7 C (indoor 20 C), approach 8.137 K/kW from the
#: service-manual rated-frequency table, fixed loss 113.9 W so that the EN
#: 14825 average-climate SCOP is 5.2, 1.0 kW minimum with Cd 0.25 cycling.
#: See ``heat_sources/datasheet_hp.py`` and research/lr-datasheet-refit-2026-12-05.
LIVING_HEAT_PUMP_DATASHEET: dict[str, Any] = {
    "max_power": 6300.0,
    "cop_rated": 5.52,
    "cop_temp_ref": 7.0,
    "min_load_fraction": 0.0,
    "elec_temp_coeff": 0.096,
    "capacity_curve": [[-25.0, 2300.0], [-15.0, 3200.0], [7.0, 6300.0]],
    "cop_rated_heat": 3200.0,
    "cop_rating_indoor": 20.0,
    "cop_indoor_temp": 24.0,
    "cop_approach_k_per_kw": 8.137,
    "cop_aux_power": 113.9,
    "min_heat": 1000.0,
    "cycling_degradation": 0.25,
    # Measured actuation (step test 6-7 Dec 2026 plus the 8 Nov-4 Dec meter):
    # at 7 C the setpoint-offset actuation moves the unit between 0.129 and
    # 0.233 of its maximum electrical power (offset 0 to 3 K, linear); the
    # draw rises 9.6 % per K colder outside (elec_temp_coeff) up to the rated
    # maximum. The unit keeps drawing about 260 W at 5 C at zero command. This
    # is what the actuator reaches, not the unit's rating (capacity curve).
    # MEASURED (step test 6-7 Dec 2026). Starting authority, not a room fit.
    # 0.129 of maximum electrical power at 0 K offset, 0.233 at +3 K.
    "command_share_zero": 0.129,
    "command_share_full": 0.233,
}
#: The proposed Living Room room re-fits (5 Dec datasheet set and 7 Dec
#: step-test set, C 9.24 MJ/K, UA 126.8 W/K, gain 600 W) are not in this
#: module. They were fitted to a plant that the command mapping will change,
#: and no migration applies them. The live room stays ``LIVING_METER_FIT_ROOM``.
#: Live Erik's Room <-> Living Room link (Erik fit, 2026-12-03), 150.27 W/K.
ERIK_LIVING_LINK_R: float = 0.006654688227856524

#: The sets the living-room migration writes (3 Dec migration on a new
#: install; ``apply_no_power_scale`` on an install that already has it).
LIVING_FIT: dict[str, Any] = LIVING_METER_FIT_ROOM
LIVING_HEAT_PUMP: dict[str, float] = LIVING_HEAT_PUMP_METER_FIT

#: Living-room parameter sets that this migration replaces: the placeholder,
#: the 26 September fit, the November fit (``living_room_fit``), and the stock
#: ``Large room`` configuration preset (capacity 9 MJ/K, resistance 0.05 K/W).
#: ``apply_living_room_fit`` writes only the estimated-parameter snapshot, so a
#: house that had the November fit applied can still have this preset in the
#: room config. That is the live Farum living room as read on 3 Dec 2026.
_NOVEMBER_THERMAL_MASS = 13_293_529.96
_NOVEMBER_R_EXTERNAL = 0.009081036
_SEPTEMBER_BOUNDS = (2.4e8, 3.2e8, 250.0, 320.0)
LARGE_ROOM_THERMAL_MASS = 9_000_000.0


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


def _sync_explicit_history(
    options: MutableMapping[str, Any],
    old_active: Mapping[str, Any],
    new_active: Mapping[str, Any],
    previous: Mapping[str, Any],
) -> None:
    """Keep the stored parameter-history list in step with the snapshot.

    Once a parameter set has been stored the panel and ``revert_parameters``
    read ``parameter_history`` (the active set first, then older ones), not the
    snapshot's own ``history``. Without this the migration's revert entry would
    exist but never be offered.
    """

    explicit = options.get(PARAMETER_HISTORY_KEY)
    if not isinstance(explicit, list):
        return
    rest = [dict(x) for x in explicit if isinstance(x, Mapping)]
    if rest and rest[0].get("rooms") == old_active.get("rooms"):
        rest = rest[1:]
    options[PARAMETER_HISTORY_KEY] = [dict(new_active), dict(previous), *rest][
        : _MAX_PARAMETER_HISTORY + 1
    ]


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
    _sync_explicit_history(options, active, new_active, previous)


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
        source.pop("power_scale", None)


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


def _is_known_living_set(room: Mapping[str, Any]) -> bool:
    """True for a set this migration is allowed to replace.

    That is the placeholder, the stock Large-room preset (9 MJ/K and 0.05 K/W),
    the 26 September set, or the November set. The Large-room resistance equals
    the placeholder resistance; only the capacity distinguishes them.
    """

    if _is_placeholder(room):
        return True
    if _close(room.get("thermal_mass"), LARGE_ROOM_THERMAL_MASS) and _close(
        room.get("r_external"), PLACEHOLDER_R_EXTERNAL
    ):
        return True
    if _close(room.get("thermal_mass"), _NOVEMBER_THERMAL_MASS, 0.01) and _close(
        room.get("r_external"), _NOVEMBER_R_EXTERNAL, 0.01
    ):
        return True
    try:
        capacity = float(room.get("thermal_mass"))
        resistance = float(room.get("r_external"))
    except (TypeError, ValueError):
        return False
    if resistance <= 0.0:
        return False
    lo_c, hi_c, lo_ua, hi_ua = _SEPTEMBER_BOUNDS
    return lo_c <= capacity <= hi_c and lo_ua <= 1.0 / resistance <= hi_ua


def _living_heat_pumps(options: Mapping[str, Any]) -> list[dict[str, Any]]:
    sources = options.get(CONF_HEAT_SOURCES)
    if not isinstance(sources, list):
        return []
    return [
        s
        for s in sources
        if isinstance(s, dict)
        and s.get("room") == LIVING_ROOM
        and str(s.get("type") or SOURCE_TYPE_ELECTRIC) == SOURCE_TYPE_HEAT_PUMP
    ]


def _heat_pump_entry(source: Mapping[str, Any]) -> dict[str, Any]:
    """Snapshot entry of one heat pump: its own heat model."""

    return {
        "room": LIVING_ROOM,
        "kind": "HeatPump",
        "heat_pump": {
            "max_power": float(source.get("max_power") or 0.0),
            "cop_rated": float(source.get("cop_rated") or 3.5),
            "cop_temp_ref": float(
                7.0 if source.get("cop_temp_ref") is None else source["cop_temp_ref"]
            ),
            "min_load_fraction": float(source.get("min_load_fraction") or 0.0),
            "elec_temp_coeff": float(source.get("elec_temp_coeff") or 0.0),
            "hvac_mode": str(source.get("hvac_mode") or "heat"),
        },
    }


def apply_living_room_one_node_fit(options: MutableMapping[str, Any]) -> bool:
    """Move the Living Room onto Mirra's fitted one-node model, once.

    Runs only for a room on a known earlier set (placeholder, Large-room
    preset, 26 September or November), with a heat pump in ``heat`` or
    ``heat_cool`` mode. The pump's ``hvac_mode`` is left as it is: Marcus
    chose to keep the living-room unit in heat-and-cool. The minimum load
    and the outdoor-temperature COP apply whenever the pump is heating.
    Anything else is marked done without a change, so a later start cannot
    overwrite a set someone chose, and a start that was already marked done
    is not run again. A room whose pump is cool-only, or that has no heat
    pump, is left alone and not marked, so the migration can still run later.

    Written: room ``thermal_mass`` and ``r_external``; the active snapshot's
    ``internal_gain`` and ``solar_scale``; per heat pump its own model
    (``heat_pump`` entry); and the same pump fields in the heat-source config. The previous active set goes to the front of the
    parameter history with the pump's earlier values, so ``revert_parameters``
    brings back both the room and the pump. Per-room controller weights are
    not touched. Returns True when ``options`` changed.
    """

    rooms = options.get(CONF_ROOMS)
    if not isinstance(rooms, list):
        return False
    done = list(options.get(MIGRATIONS_KEY) or [])
    if LIVING_MIGRATION in done:
        return False
    room = next((r for r in rooms if isinstance(r, dict) and r.get("name") == LIVING_ROOM), None)
    if room is None:
        return False
    pumps = [
        p
        for p in _living_heat_pumps(options)
        if str(p.get("hvac_mode") or "heat") in ("heat", "heat_cool")
    ]
    if not pumps:
        return False

    raw = options.get(CONF_ESTIMATED_PARAMS)
    raw = raw if isinstance(raw, Mapping) else {}
    active = _active_from_snapshot(raw)
    active_rooms = active.get("rooms") if isinstance(active.get("rooms"), Mapping) else {}
    snap_room = active_rooms.get(LIVING_ROOM) if isinstance(active_rooms, Mapping) else None
    done.append(LIVING_MIGRATION)
    options[MIGRATIONS_KEY] = done
    known = _is_known_living_set(room) and (
        not isinstance(snap_room, Mapping) or _is_known_living_set(snap_room)
    )
    if not known:
        return True

    fit = LIVING_FIT
    active_sources = active.get("sources") if isinstance(active.get("sources"), Mapping) else {}
    previous = dict(active)
    previous_rooms = dict(previous.get("rooms") or {})
    if not isinstance(snap_room, Mapping):
        previous_rooms[LIVING_ROOM] = {
            "thermal_mass": float(room.get("thermal_mass", PLACEHOLDER_THERMAL_MASS)),
            "r_external": float(room.get("r_external", PLACEHOLDER_R_EXTERNAL)),
            "internal_gain": 0.0,
            "solar_scale": 1.0,
            "is_estimated": False,
        }
    previous["rooms"] = previous_rooms
    previous_sources = dict(active_sources)
    new_sources = dict(active_sources)
    for pump in pumps:
        name = str(pump.get("name"))
        previous_sources[name] = _heat_pump_entry(pump)
        pump.pop("power_scale", None)
        pump.update(LIVING_HEAT_PUMP)
        new_sources[name] = _heat_pump_entry(pump)
    previous["sources"] = previous_sources

    room["thermal_mass"] = float(fit["thermal_mass"])
    room["r_external"] = float(fit["r_external"])
    new_rooms = dict(active_rooms or {})
    new_rooms[LIVING_ROOM] = {
        "thermal_mass": float(fit["thermal_mass"]),
        "r_external": float(fit["r_external"]),
        "internal_gain": float(fit["internal_gain"]),
        "solar_scale": float(fit["solar_scale"]),
        "is_estimated": True,
        "estimated_at": _FIT_TIME,
        "estimation_source": str(fit["source"]),
    }
    new_active = {k: v for k, v in active.items() if k != "history"}
    new_active.update(
        {
            "rooms": new_rooms,
            "sources": new_sources,
            "estimated_at": _FIT_TIME,
            "source": str(fit["source"]),
        }
    )
    history = list(raw.get("history") or [])
    history.insert(0, previous)
    snapshot = dict(raw)
    snapshot.update(
        {
            "active": new_active,
            "history": history[:_MAX_PARAMETER_HISTORY],
            "rooms": new_rooms,
            "sources": new_sources,
            "connections": dict(new_active.get("connections") or {}),
            "estimated_at": _FIT_TIME,
            "source": str(fit["source"]),
        }
    )
    options[CONF_ESTIMATED_PARAMS] = snapshot
    _sync_explicit_history(options, active, new_active, previous)
    return True


# ---------------------------------------------------------------------------
# 4 Dec 2026: no heater scale
# ---------------------------------------------------------------------------

NO_SCALE_MIGRATION = "no_power_scale_2026-12-04"
_NO_SCALE_TIME = "2026-12-04T00:00:00+00:00"
_NO_SCALE_SOURCE = "no-power-scale-2026-12-04"


def _connection_key(a: str, b: str) -> str:
    first, second = sorted((str(a), str(b)))
    return f"{first}:{second}"


def _living_r_value(room: Mapping[str, Any]) -> float | None:
    for conn in room.get("connections") or []:
        if isinstance(conn, Mapping) and conn.get("room") == LIVING_ROOM:
            try:
                return float(conn.get("r_value"))
            except (TypeError, ValueError):
                return None
    return None


def _is_scaled_living_set(
    room: Mapping[str, Any], snap_room: Any, pumps: list[dict[str, Any]]
) -> bool:
    """The live set written on 3 Dec (heat pump scaled by 0.6851)."""

    if not (
        _close(room.get("thermal_mass"), LIVING_FIT_SCALED["thermal_mass"], 1e-4)
        and _close(room.get("r_external"), LIVING_FIT_SCALED["r_external"], 1e-4)
    ):
        return False
    if isinstance(snap_room, Mapping) and snap_room.get("internal_gain") is not None:
        if not _close(snap_room.get("internal_gain"), LIVING_FIT_SCALED["internal_gain"], 1e-3):
            return False
    if not pumps:
        return False
    return all(
        _close(p.get("max_power"), LIVING_HEAT_PUMP_SCALED["max_power"], 1e-4)
        and _close(p.get("cop_rated"), LIVING_HEAT_PUMP_SCALED["cop_rated"], 1e-4)
        and _close(p.get("cop_temp_ref"), LIVING_HEAT_PUMP_SCALED["cop_temp_ref"], 1e-4)
        for p in pumps
    )


def _erik_heaters(options: Mapping[str, Any]) -> list[dict[str, Any]]:
    sources = options.get(CONF_HEAT_SOURCES)
    if not isinstance(sources, list):
        return []
    return [
        s
        for s in sources
        if isinstance(s, dict)
        and s.get("room") == ERIK_ROOM
        and str(s.get("type") or SOURCE_TYPE_ELECTRIC) != SOURCE_TYPE_HEAT_PUMP
    ]


def _is_scaled_erik_set(room: Mapping[str, Any], heaters: list[dict[str, Any]]) -> bool:
    """Erik's Room as written on 3 Dec (1300 W panel scaled by 0.806)."""

    if not (
        _close(room.get("thermal_mass"), ERIK_FIT_SCALED["thermal_mass"], 1e-4)
        and _close(room.get("r_external"), ERIK_FIT_SCALED["r_external"], 1e-4)
    ):
        return False
    r_living = _living_r_value(room)
    if r_living is None or not _close(r_living, ERIK_FIT_SCALED["living_room_r_value"], 1e-4):
        return False
    if len(heaters) != 1:
        return False
    return _close(heaters[0].get("power_scale"), ERIK_FIT_SCALED["power_scale"], 1e-4)


def _strip_scale(entry: Any) -> Any:
    if isinstance(entry, dict):
        entry.pop("power_scale", None)
    return entry


def drop_power_scale(options: MutableMapping[str, Any]) -> bool:
    """Remove every stored ``power_scale`` from the config and active set.

    Heat sources have no scale any more. Old parameter-history entries keep
    their values as a record; restoring one ignores the key. True when
    ``options`` changed.
    """

    changed = False
    for source in options.get(CONF_HEAT_SOURCES) or []:
        if isinstance(source, dict) and "power_scale" in source:
            source.pop("power_scale")
            changed = True
    raw = options.get(CONF_ESTIMATED_PARAMS)
    if isinstance(raw, dict):
        blocks = [raw.get("sources")]
        active = raw.get("active")
        if isinstance(active, dict):
            blocks.append(active.get("sources"))
        for block in blocks:
            if not isinstance(block, dict):
                continue
            for entry in block.values():
                if isinstance(entry, dict) and "power_scale" in entry:
                    entry.pop("power_scale")
                    changed = True
    return changed


def apply_no_power_scale(options: MutableMapping[str, Any]) -> bool:
    """Move rooms that relied on a heater scale to unscaled sets, once.

    * Living Room on the 3 Dec set (heat pump scaled by 0.6851): the pump gets
      the meter fit (``LIVING_HEAT_PUMP_METER_FIT``) and the room the matching
      balance (``LIVING_METER_FIT_ROOM``). ``hvac_mode`` is not touched.
    * Erik's Room on the 3 Dec set (panel scaled by 0.806): the room gets the
      nameplate refit (``ERIK_FIT``).

    The previous active set goes to the front of the parameter history (one
    Revert entry for both rooms and the pump). A room on any other set is left
    alone. Then every stored ``power_scale`` is dropped. The marker is written
    on the first run, so a later start does not run it again. True when
    ``options`` changed.
    """

    rooms = options.get(CONF_ROOMS)
    if not isinstance(rooms, list):
        return False
    done = list(options.get(MIGRATIONS_KEY) or [])
    if NO_SCALE_MIGRATION in done:
        return drop_power_scale(options)

    raw = options.get(CONF_ESTIMATED_PARAMS)
    raw = raw if isinstance(raw, Mapping) else {}
    active = _active_from_snapshot(raw)
    active_rooms = active.get("rooms") if isinstance(active.get("rooms"), Mapping) else {}
    active_sources = active.get("sources") if isinstance(active.get("sources"), Mapping) else {}
    active_connections = (
        active.get("connections") if isinstance(active.get("connections"), Mapping) else {}
    ) or (raw.get("connections") if isinstance(raw.get("connections"), Mapping) else {})

    previous = {k: v for k, v in active.items() if k != "history"}
    previous_rooms = {k: dict(v) for k, v in dict(active_rooms or {}).items() if isinstance(v, Mapping)}
    previous_sources = {k: dict(v) for k, v in dict(active_sources or {}).items() if isinstance(v, Mapping)}
    previous_connections = dict(active_connections or {})
    new_rooms = {k: dict(v) for k, v in previous_rooms.items()}
    new_sources = {k: dict(v) for k, v in previous_sources.items()}
    new_connections = dict(previous_connections)
    applied = False

    living = next((r for r in rooms if isinstance(r, dict) and r.get("name") == LIVING_ROOM), None)
    if living is not None:
        pumps = [
            p
            for p in _living_heat_pumps(options)
            if str(p.get("hvac_mode") or "heat") in ("heat", "heat_cool")
        ]
        snap_room = (active_rooms or {}).get(LIVING_ROOM)
        if _is_scaled_living_set(living, snap_room, pumps):
            prev_room = dict(snap_room) if isinstance(snap_room, Mapping) else {}
            prev_room.update(
                {
                    "thermal_mass": float(living["thermal_mass"]),
                    "r_external": float(living["r_external"]),
                }
            )
            prev_room.setdefault("internal_gain", LIVING_FIT_SCALED["internal_gain"])
            prev_room.setdefault("solar_scale", LIVING_FIT_SCALED["solar_scale"])
            previous_rooms[LIVING_ROOM] = prev_room
            for pump in pumps:
                name = str(pump.get("name"))
                entry = _heat_pump_entry(pump)
                scale = pump.get("power_scale")
                if scale is not None:
                    entry["power_scale"] = float(scale)  # record of the old set
                previous_sources[name] = entry
                pump.pop("power_scale", None)
                pump.update(LIVING_HEAT_PUMP_METER_FIT)  # hvac_mode untouched
                new_sources[name] = _heat_pump_entry(pump)
            fit = LIVING_METER_FIT_ROOM
            living["thermal_mass"] = float(fit["thermal_mass"])
            living["r_external"] = float(fit["r_external"])
            new_rooms[LIVING_ROOM] = {
                "thermal_mass": float(fit["thermal_mass"]),
                "r_external": float(fit["r_external"]),
                "internal_gain": float(fit["internal_gain"]),
                "solar_scale": float(fit["solar_scale"]),
                "is_estimated": True,
                "estimated_at": _NO_SCALE_TIME,
                "estimation_source": str(fit["source"]),
            }
            applied = True

    erik = next((r for r in rooms if isinstance(r, dict) and r.get("name") == ERIK_ROOM), None)
    if erik is not None:
        heaters = _erik_heaters(options)
        if _is_scaled_erik_set(erik, heaters):
            key = _connection_key(ERIK_ROOM, LIVING_ROOM)
            old_r = _living_r_value(erik)
            snap_erik = (active_rooms or {}).get(ERIK_ROOM)
            prev_room = dict(snap_erik) if isinstance(snap_erik, Mapping) else {}
            prev_room.update(
                {
                    "thermal_mass": float(erik["thermal_mass"]),
                    "r_external": float(erik["r_external"]),
                }
            )
            prev_room.setdefault("internal_gain", ERIK_FIT_SCALED["internal_gain"])
            prev_room.setdefault("solar_scale", ERIK_FIT_SCALED["solar_scale"])
            previous_rooms[ERIK_ROOM] = prev_room
            if old_r is not None:
                previous_connections[key] = float(old_r)
            heater = heaters[0]
            heater_name = str(heater.get("name"))
            prev_heater = dict(previous_sources.get(heater_name) or {})
            prev_heater.update({"room": ERIK_ROOM, "power_scale": float(heater["power_scale"])})
            previous_sources[heater_name] = prev_heater
            heater.pop("power_scale", None)
            _fit_room_config(erik, ERIK_FIT, rooms)
            new_rooms[ERIK_ROOM] = {
                "thermal_mass": float(ERIK_FIT["thermal_mass"]),
                "r_external": float(ERIK_FIT["r_external"]),
                "internal_gain": float(ERIK_FIT["internal_gain"]),
                "solar_scale": float(ERIK_FIT["solar_scale"]),
                "is_estimated": True,
                "estimated_at": _NO_SCALE_TIME,
                "estimation_source": str(ERIK_FIT["source"]),
            }
            new_connections[key] = float(ERIK_FIT["living_room_r_value"])
            new_sources.setdefault(heater_name, {"room": ERIK_ROOM})
            applied = True

    done.append(NO_SCALE_MIGRATION)
    options[MIGRATIONS_KEY] = done
    if applied:
        previous["rooms"] = previous_rooms
        previous["sources"] = previous_sources
        previous["connections"] = previous_connections
        previous.setdefault("source", active.get("source") or "previous")
        for entry in new_sources.values():
            _strip_scale(entry)
        new_active = {k: v for k, v in active.items() if k != "history"}
        new_active.update(
            {
                "rooms": new_rooms,
                "sources": new_sources,
                "connections": new_connections,
                "estimated_at": _NO_SCALE_TIME,
                "source": _NO_SCALE_SOURCE,
            }
        )
        history = list(raw.get("history") or [])
        history.insert(0, previous)
        snapshot = dict(raw)
        snapshot.update(
            {
                "active": new_active,
                "history": history[:_MAX_PARAMETER_HISTORY],
                "rooms": new_rooms,
                "sources": new_sources,
                "connections": new_connections,
                "estimated_at": _NO_SCALE_TIME,
                "source": _NO_SCALE_SOURCE,
            }
        )
        options[CONF_ESTIMATED_PARAMS] = snapshot
        _sync_explicit_history(options, active, new_active, previous)
    drop_power_scale(options)
    return True


#: 10 Dec 2026: the Living Room heat pump moves onto the Mitsubishi datasheet
#: model. Its heating limit is the datasheet capacity curve (6.3 kW at 7 °C,
#: 3.2 kW at -15 °C) and its cooling limit the datasheet cooling envelope (up
#: to 3.5 kW), instead of the meter-fitted 2340 W rated heat and the
#: 399 W x cooling_cop (about 1.16 kW) cooling constant. The command is the
#: share of the maximum electrical power (no measured command shares), so
#: ``u = 1`` reaches the datasheet maximum and ``u = -1`` the cooling envelope.
#: The setpoint-offset actuation is unchanged. Room parameters are unchanged.
DATASHEET_MIGRATION = "living_datasheet_pump_2026-12-10"
_DATASHEET_TIME = "2026-12-10T00:00:00+00:00"
_DATASHEET_SOURCE = "datasheet-pump-2026-12-10"
_RATED_KEYS = ("max_power", "cop_rated", "cop_temp_ref", "min_load_fraction", "elec_temp_coeff")

#: The pump keys the migration writes: the datasheet set without the measured
#: command shares.
LIVING_HEAT_PUMP_DATASHEET_LIMITS: dict[str, Any] = {
    k: v for k, v in LIVING_HEAT_PUMP_DATASHEET.items() if not k.startswith("command_share")
}


def _datasheet_mapping(pump: Mapping[str, Any]) -> dict[str, Any]:
    """Snapshot ``datasheet`` mapping of a source config (``{}`` = off)."""

    if not pump.get("capacity_curve"):
        return {}
    out: dict[str, Any] = {"capacity_curve": [list(map(float, pt)) for pt in pump["capacity_curve"]]}
    for key in (
        "cop_rated_heat",
        "cop_rating_indoor",
        "cop_indoor_temp",
        "cop_approach_k_per_kw",
        "cop_aux_power",
        "min_heat",
        "cycling_degradation",
        "command_share_zero",
        "command_share_full",
    ):
        if pump.get(key) is not None:
            out[key] = float(pump[key])
    return out


def apply_living_datasheet_pump(options: MutableMapping[str, Any]) -> bool:
    """Put the Living Room heat pump on its datasheet limits, once.

    Runs for each Living Room heat pump that has no ``capacity_curve``. The
    pump config gets ``LIVING_HEAT_PUMP_DATASHEET_LIMITS`` (``hvac_mode`` and
    ``cooling_cop`` untouched). The active parameter set gets the same pump
    model, so a restart does not restore the meter fit over it. The previous
    active set goes to the front of the parameter history with
    ``datasheet: {}``, so one Revert brings the meter-fit pump back. The marker
    is written on the first run. True when ``options`` changed.
    """

    done = list(options.get(MIGRATIONS_KEY) or [])
    if DATASHEET_MIGRATION in done:
        return False
    pumps = [p for p in _living_heat_pumps(options) if not p.get("capacity_curve")]
    done.append(DATASHEET_MIGRATION)
    options[MIGRATIONS_KEY] = done
    if not pumps:
        return True

    raw = options.get(CONF_ESTIMATED_PARAMS)
    raw = raw if isinstance(raw, Mapping) else {}
    active = _active_from_snapshot(raw)
    active_sources = active.get("sources") if isinstance(active.get("sources"), Mapping) else {}
    previous = {k: v for k, v in active.items() if k != "history"}
    previous_sources = {
        k: dict(v) for k, v in dict(active_sources or {}).items() if isinstance(v, Mapping)
    }
    new_sources = {k: dict(v) for k, v in previous_sources.items()}

    for pump in pumps:
        name = str(pump.get("name"))
        old_entry = dict(previous_sources.get(name) or {})
        old_model = dict(old_entry.get("heat_pump") or _heat_pump_entry(pump)["heat_pump"])
        old_model["datasheet"] = {}
        old_entry.update({"room": LIVING_ROOM, "kind": "HeatPump", "heat_pump": old_model})
        previous_sources[name] = old_entry
        pump.pop("command_share_zero", None)
        pump.pop("command_share_full", None)
        pump.update(
            {
                k: ([list(pt) for pt in v] if k == "capacity_curve" else v)
                for k, v in LIVING_HEAT_PUMP_DATASHEET_LIMITS.items()
            }
        )
        entry = _heat_pump_entry(pump)
        entry["heat_pump"]["datasheet"] = _datasheet_mapping(pump)
        new_entry = dict(new_sources.get(name) or {})
        new_entry.update(entry)
        new_sources[name] = new_entry

    if not active:
        # No stored set: the config alone builds the pump.
        return True
    previous["sources"] = previous_sources
    previous.setdefault("source", active.get("source") or "previous")
    new_active = {k: v for k, v in active.items() if k != "history"}
    new_active.update(
        {"sources": new_sources, "estimated_at": _DATASHEET_TIME, "source": _DATASHEET_SOURCE}
    )
    history = list(raw.get("history") or [])
    history.insert(0, previous)
    snapshot = dict(raw)
    snapshot.update(
        {
            "active": new_active,
            "history": history[:_MAX_PARAMETER_HISTORY],
            "sources": new_sources,
            "estimated_at": _DATASHEET_TIME,
            "source": _DATASHEET_SOURCE,
        }
    )
    options[CONF_ESTIMATED_PARAMS] = snapshot
    _sync_explicit_history(options, active, new_active, previous)
    return True



#: 12 Dec 2026: the Living Room heat pump's full command now asks for the
#: configured maximum setpoint offset (``max_temp_offset``, 5 K) instead of the
#: hidden 3 K default, and the planner's heat at full command is made honest
#: without a refit. The measured actuation (step test 6-7 Dec 2026 plus the
#: 8 Nov-4 Dec meter) is linear in the offset: 0.129 of the maximum electrical
#: power at 0 K and 0.233 at +3 K, so 0.0347 per K. The migration stores that
#: map extended linearly to the configured ceiling (0.302 at +5 K). This is an
#: extrapolation of measured data, not a new fit: above +3 K the unit has not
#: been measured. Room parameters are unchanged. One Revert restores the
#: datasheet set without command shares.
OFFSET_CEILING_MIGRATION = "living_offset_ceiling_2026-12-12"
_OFFSET_CEILING_TIME = "2026-12-12T00:00:00+00:00"
_OFFSET_CEILING_SOURCE = "offset-ceiling-2026-12-12"
#: Measured share of maximum electrical power at a 0 K offset.
MEASURED_SHARE_ZERO: float = 0.129
#: Measured share at the step test's +3 K offset.
MEASURED_SHARE_AT_3K: float = 0.233
#: Offset of that second measured point [K].
MEASURED_OFFSET_K: float = 3.0


def measured_share_at_offset(offset_k: float) -> float:
    """Linear measured share of maximum electrical power at ``offset_k`` (capped at 1)."""

    slope = (MEASURED_SHARE_AT_3K - MEASURED_SHARE_ZERO) / MEASURED_OFFSET_K
    return float(min(1.0, MEASURED_SHARE_ZERO + slope * max(0.0, float(offset_k))))


def _offset_ceiling(pump: Mapping[str, Any]) -> float:
    """The offset the pump commands at full output: ``delta_sat`` if set, else ``max_temp_offset``."""

    for key in ("delta_sat", "max_temp_offset"):
        value = pump.get(key)
        try:
            out = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(out) and out > 0.0:
            return out
    return float(DEFAULT_MAX_TEMP_OFFSET)


def apply_living_offset_ceiling(options: MutableMapping[str, Any]) -> bool:
    """Give the Living Room datasheet heat pump its measured offset map, once.

    Runs for each Living Room heat pump on the datasheet model
    (``capacity_curve`` set) that has no measured command shares. The pump gets
    ``command_share_zero`` 0.129 and ``command_share_full`` = the measured share
    at its offset ceiling. With the shares the command is a linear share of the
    offset range (full command = full ceiling) and the heat at full command is
    what that offset draws, not the datasheet maximum. The active parameter set
    gets the same, and the previous set goes to the front of the history so
    one Revert undoes it. True when ``options`` changed.
    """

    done = list(options.get(MIGRATIONS_KEY) or [])
    if OFFSET_CEILING_MIGRATION in done:
        return False
    pumps = [
        p
        for p in _living_heat_pumps(options)
        if p.get("capacity_curve") and p.get("command_share_full") is None
    ]
    done.append(OFFSET_CEILING_MIGRATION)
    options[MIGRATIONS_KEY] = done
    if not pumps:
        return True

    raw = options.get(CONF_ESTIMATED_PARAMS)
    raw = raw if isinstance(raw, Mapping) else {}
    active = _active_from_snapshot(raw)
    active_sources = active.get("sources") if isinstance(active.get("sources"), Mapping) else {}
    previous = {k: v for k, v in active.items() if k != "history"}
    previous_sources = {
        k: dict(v) for k, v in dict(active_sources or {}).items() if isinstance(v, Mapping)
    }
    new_sources = {k: json_clone(v) for k, v in previous_sources.items()}

    for pump in pumps:
        name = str(pump.get("name"))
        share_full = measured_share_at_offset(_offset_ceiling(pump))
        pump["command_share_zero"] = MEASURED_SHARE_ZERO
        pump["command_share_full"] = share_full
        entry = new_sources.get(name)
        if isinstance(entry, dict) and isinstance(entry.get("heat_pump"), dict):
            model = entry["heat_pump"]
            datasheet = dict(model.get("datasheet") or _datasheet_mapping(pump))
            datasheet["command_share_zero"] = MEASURED_SHARE_ZERO
            datasheet["command_share_full"] = share_full
            model["datasheet"] = datasheet
        else:
            fresh = _heat_pump_entry(pump)
            fresh["heat_pump"]["datasheet"] = _datasheet_mapping(pump)
            new_sources[name] = {**dict(entry or {}), **fresh}

    if not active:
        return True
    previous["sources"] = previous_sources
    previous.setdefault("source", active.get("source") or "previous")
    new_active = {k: v for k, v in active.items() if k != "history"}
    new_active.update(
        {
            "sources": new_sources,
            "estimated_at": _OFFSET_CEILING_TIME,
            "source": _OFFSET_CEILING_SOURCE,
        }
    )
    history = list(raw.get("history") or [])
    history.insert(0, previous)
    snapshot = dict(raw)
    snapshot.update(
        {
            "active": new_active,
            "history": history[:_MAX_PARAMETER_HISTORY],
            "sources": new_sources,
            "estimated_at": _OFFSET_CEILING_TIME,
            "source": _OFFSET_CEILING_SOURCE,
        }
    )
    options[CONF_ESTIMATED_PARAMS] = snapshot
    _sync_explicit_history(options, active, new_active, previous)
    return True


def json_clone(value: Any) -> Any:
    """Deep copy of a JSON-like value (dicts and lists)."""

    if isinstance(value, Mapping):
        return {k: json_clone(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_clone(v) for v in value]
    return value
