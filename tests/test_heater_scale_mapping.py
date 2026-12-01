"""Fitted heater scales must follow the room, not the display name.

The packaged November fit stores power_scale 0.15 under "Heat pump". The live
source is "Living Room Heater". Office and Erik's room make the house
multi-source, so the old single-source name fallback leaves the pump at 1.0.
Modelled heat then follows the unscaled heat-pump curve (the logged tick is
1204.7 W at u = 0.214 and T_out = 1.35 °C).
"""

from __future__ import annotations

import logging

import pytest

from heatingassistant.engine.const import CONF_ESTIMATED_PARAMS
from heatingassistant.engine.heat_sources.electric import ElectricHeater
from heatingassistant.engine.heat_sources.heat_pump import HeatPump
from heatingassistant.engine.living_room_fit import living_room_snapshot
from heatingassistant.engine.parameter_lifecycle import (
    apply_heater_scales,
    restore_estimated_parameters,
)
from heatingassistant.engine.thermal_model import HouseModel, Room

_U = 0.214
_T_OUT = 1.35
_LOGGED_SCALE_ONE_W = 1204.7


def _room(name: str) -> Room:
    return Room(name=name, thermal_mass=5_000_000.0, r_external=0.05, setpoint=21.0)


def _living_room_pump(*, power_scale: float) -> HeatPump:
    """Datasheet that reproduces the logged scale-1.0 tick at (_U, _T_OUT)."""

    return HeatPump(
        "Living Room Heater",
        "Living Room",
        max_power=6765.379672897191,
        cop_rated=3.5,
        cop_temp_ref=7.0,
        hvac_mode="heat",
        power_scale=power_scale,
    )


def _house() -> tuple[HouseModel, HeatPump, HeatPump, ElectricHeater]:
    living = _living_room_pump(power_scale=1.0)
    office = HeatPump(
        "Office Heater",
        "Office",
        max_power=2500.0,
        hvac_mode="heat",
        power_scale=1.0,
    )
    erik = ElectricHeater("Erik's Room Heater", "Erik's Room", max_power=800.0, power_scale=1.0)
    model = HouseModel([_room("Living Room"), _room("Office"), _room("Erik's Room")])
    return model, living, office, erik


def test_logged_tick_is_the_unscaled_heat_pump_curve():
    """The reported 1204.7 W is this pump at scale 1.0, not at 0.15."""

    bare = _living_room_pump(power_scale=1.0).thermal_power(_U, _T_OUT)
    fitted = _living_room_pump(power_scale=0.15).thermal_power(_U, _T_OUT)
    assert bare == pytest.approx(_LOGGED_SCALE_ONE_W, abs=0.05)
    assert fitted == pytest.approx(_LOGGED_SCALE_ONE_W * 0.15, rel=0.01)
    assert bare != pytest.approx(fitted)


def test_packaged_fit_migrates_living_room_pump_off_the_scale(caplog):
    """The November 1550 W + 0.15 scale becomes the metered curve.

    The scale still has to find the renamed living-room pump when Office
    and Erik's room exist. Once it does, that pair is the legacy pump base,
    so the watts come from the meter fit and the scale is not applied.
    The December snapshot no longer carries that pair; this uses the
    November entry kept in history.
    """

    import copy

    from heatingassistant.engine.heat_sources.metered_curve import (
        living_room_metered_curve,
    )

    model, living, office, erik = _house()
    legacy = copy.deepcopy(living_room_snapshot()["estimated_params"]["history"][0])
    with caplog.at_level(logging.WARNING, logger="heatingassistant.engine.parameter_lifecycle"):
        restore_estimated_parameters(model, [living, office, erik], {"active": legacy})

    curve = living_room_metered_curve()
    assert living.metered_curve is not None
    assert living.power_scale == pytest.approx(1.0)
    assert living.thermal_power(_U, _T_OUT) == pytest.approx(
        curve.heating_power(_U, _T_OUT), abs=0.05
    )
    assert model.rooms["Living Room"].internal_gain == pytest.approx(0.0)
    assert "Migrated heat pump" in caplog.text
    assert legacy["rooms"]["Living Room"]["internal_gain"] == pytest.approx(0.0)
    assert legacy["sources"]["Heat pump"]["power_scale"] == pytest.approx(1.0)
    assert "metered_curve" in legacy["sources"]["Heat pump"]
    assert office.metered_curve is None
    assert office.power_scale == pytest.approx(1.0)
    assert erik.power_scale == pytest.approx(1.0)
    assert model.rooms["Living Room"].thermal_mass == pytest.approx(13293529.957768452, rel=1e-6)
    held = living.thermal_power(_U, _T_OUT)
    living.power_scale = 0.5
    assert living.thermal_power(_U, _T_OUT) == pytest.approx(held)


def test_multi_room_scales_use_room_kind_and_entity_not_display_name(caplog):
    """Each room keeps its own fitted scale when display names have changed.

    "Heat pump" is the legacy living-room key. Office and Erik's room are
    stored by room+kind and by heater entity. An unknown key is not applied
    and is logged.
    """

    model, living, office, erik = _house()
    spare = ElectricHeater("Spare", "Office", max_power=400.0, power_scale=1.0)
    office.heater_entity = "climate.office"
    snapshot = {
        "active": {
            "rooms": {
                "Living Room": {"thermal_mass": 1.0e6, "r_external": 0.02},
                "Office": {"thermal_mass": 2.0e6, "r_external": 0.04},
                "Erik's Room": {"thermal_mass": 3.0e6, "r_external": 0.06},
            },
            "sources": {
                "Heat pump": {"power_scale": 0.15},
                "Office panel": {
                    "power_scale": 0.4,
                    "room": "Office",
                    "kind": "HeatPump",
                    "heater_entity": "climate.office",
                },
                "Erik panel": {
                    "power_scale": 0.7,
                    "room": "Erik's Room",
                    "kind": "ElectricHeater",
                },
                "Removed heater": {"power_scale": 2.5},
            },
        }
    }

    with caplog.at_level(logging.WARNING, logger="heatingassistant.engine.parameter_lifecycle"):
        restore_estimated_parameters(model, [living, office, erik, spare], snapshot)

    assert living.power_scale == pytest.approx(0.15)
    assert living.thermal_power(_U, _T_OUT) == pytest.approx(
        _living_room_pump(power_scale=0.15).thermal_power(_U, _T_OUT),
        abs=0.05,
    )
    assert office.power_scale == pytest.approx(0.4)
    assert erik.power_scale == pytest.approx(0.7)
    assert spare.power_scale == pytest.approx(1.0)
    assert "Removed heater" in caplog.text
    assert any(record.levelno == logging.WARNING for record in caplog.records)


def test_saved_scale_follows_room_and_kind_after_a_rename():
    """A snapshot written now still applies after the display name changes."""

    model, living, office, erik = _house()
    options: dict = {}
    apply_heater_scales(
        [living, office, erik],
        options,
        {
            "Living Room Heater": 0.15,
            "Office Heater": 0.4,
            "Erik's Room Heater": 0.7,
        },
        model=model,
    )
    saved = options[CONF_ESTIMATED_PARAMS]["sources"]
    assert saved["Living Room Heater"]["room"] == "Living Room"
    assert saved["Living Room Heater"]["kind"] == "HeatPump"
    assert saved["Office Heater"]["kind"] == "HeatPump"
    assert saved["Erik's Room Heater"]["kind"] == "ElectricHeater"

    living.name = "Pump"
    office.name = "Panel"
    erik.name = "Radiator"
    living.power_scale = 1.0
    office.power_scale = 1.0
    erik.power_scale = 1.0
    restore_estimated_parameters(model, [living, office, erik], options[CONF_ESTIMATED_PARAMS])

    assert living.power_scale == pytest.approx(0.15)
    assert office.power_scale == pytest.approx(0.4)
    assert erik.power_scale == pytest.approx(0.7)
