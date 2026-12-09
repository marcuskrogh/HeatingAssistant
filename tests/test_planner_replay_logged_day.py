"""The datasheet pump is not the live Living Room, and u = 1 is not 6.3 kW.

The proposed room re-fits are not shipping constants. The live migration
still writes the meter-fit pump, which has no ``capacity_curve``.
"""

from __future__ import annotations

from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.parameter_lifecycle import (
    estimated_params_snapshot,
    restore_estimated_parameters,
)
from heatingassistant.engine.room_fits import (
    LIVING_HEAT_PUMP,
    LIVING_HEAT_PUMP_DATASHEET,
    LIVING_METER_FIT_ROOM,
)

SOURCE = "Living Room Heater"


def _config() -> dict:
    # The live meter-fit room. The dropped datasheet room re-fit is not loaded.
    room = {k: v for k, v in LIVING_METER_FIT_ROOM.items() if k != "source"}
    return {
        "nmpc_period": 900,
        "nmpc_fast_substeps": 1,
        "nmpc_horizon_h": 0.25,
        "rooms": [{"name": "Living Room", "thermal_mass": 9.0e6, "r_external": 0.05,
                   "setpoint": 21.0}],
        "heat_sources": [dict(LIVING_HEAT_PUMP_DATASHEET, name=SOURCE, type="heat_pump",
                              room="Living Room", hvac_mode="heat_cool", cooling_cop=2.9)],
        "estimated_params": {
            "active": {
                "rooms": {"Living Room": dict(room, is_estimated=True,
                                              estimated_at="2026-12-05T00:00:00+00:00",
                                              estimation_source="datasheet-refit-2026-12-05")},
                "sources": {SOURCE: {}},
                "estimated_at": "2026-12-05T00:00:00+00:00",
                "source": "datasheet-refit-2026-12-05",
            },
            "history": [],
        },
    }


def _planner():
    config = _config()
    engine = ControlEngine(config)
    restore_estimated_parameters(
        engine.model, engine.heat_sources, estimated_params_snapshot(config),
    )
    sde = engine._controller._control_system
    room = sde._room_list[0]
    n_rooms = int(sde._n_rooms)
    coefficients = {
        "a_out": float(sde._G_d[0, 0]),
        "b_sol": float(sde._G_d[0, 1]),
        "inv_c": float(sde._inv_C_cap[0]),
        "q_internal": float(sde._G_d[0, 1 + n_rooms])
        * float(sde._model.rooms[room].internal_gain),
    }
    return engine.heat_sources[0], coefficients


def test_live_pump_has_no_datasheet_curve() -> None:
    assert "capacity_curve" not in LIVING_HEAT_PUMP
    assert LIVING_HEAT_PUMP is not LIVING_HEAT_PUMP_DATASHEET


def test_planner_uses_the_proposed_set() -> None:
    pump, _c = _planner()
    assert pump.uses_datasheet
    # DATASHEET envelope (Hero sheet / #750 curve): 6.3 kW at 7 °C.
    # MEASURED authority (shares 0.129 and 0.233) makes the reachable heat
    # about 2.2 kW. The planner limit is the reachable heat.
    assert pump._ds.q_max(7.0) == 6300.0
    assert 2000.0 < pump.heating_capacity(7.0) < 2500.0
    assert pump.heating_capacity(7.0) < pump._ds.q_max(7.0)
    assert pump.measured_actuation


