"""Per-room controller penalties and the smoothing_weight migration."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest

from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine.const import CONF_INPUT_RATE_OF_MOVEMENT_PENALTY
from heatingassistant.engine.controller.facade import HeatingMPCController
from heatingassistant.engine.heat_sources import ElectricHeater
from heatingassistant.engine.nmpc_ocp import MeanOcp
from heatingassistant.engine.room_weights import (
    migrate_stored_rate_penalty,
    normalize_rate_penalty_overrides,
)
from heatingassistant.engine.thermal_model import HouseModel, Room
from heatingassistant.persistence import load_config, save_config

pytestmark = pytest.mark.unit

_NOW = datetime(2024, 1, 15, 12, 0, tzinfo=timezone.utc)


def _pair(living_rate=None, bedroom_rate=None):
    living = Room(
        "living_room",
        5_000_000.0,
        0.05,
        temperature=15.0,
        setpoint=21.0,
        comfort_offset=1.0,
        input_rate_of_movement_penalty=living_rate,
    )
    bedroom = Room(
        "bedroom",
        5_000_000.0,
        0.05,
        temperature=15.0,
        setpoint=21.0,
        comfort_offset=1.0,
        input_rate_of_movement_penalty=bedroom_rate,
    )
    model = HouseModel([living, bedroom])
    sources = [
        ElectricHeater("living_heater", "living_room", max_power=2000.0),
        ElectricHeater("bedroom_heater", "bedroom", max_power=2000.0),
    ]
    return model, sources


def _controller(model, sources, **kwargs):
    params = dict(
        mpc_mode="linear",
        horizon=3,
        dt=900.0,
        tracking_weight=0.0,
        energy_weight=0.01,
        input_rate_of_movement_penalty=0.2,
        soft_constraint_weight=100.0,
        soft_constraint_linear_weight=1.0,
        terminal_weight=1.0,
    )
    params.update(kwargs)
    return HeatingMPCController(model, sources, **params)


def test_stored_smoothing_weight_migrates_to_new_key() -> None:
    config = {
        "smoothing_weight": 10.0,
        "rooms": [
            {"name": "Erik's Room", "smoothing_weight": 4.0},
            {"name": "Office", "input_rate_of_movement_penalty": 2.0, "smoothing_weight": 9.0},
        ],
    }

    assert migrate_stored_rate_penalty(config) is True

    assert config[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 10.0
    assert "smoothing_weight" not in config
    assert config["rooms"][0][CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 4.0
    assert "smoothing_weight" not in config["rooms"][0]
    assert config["rooms"][1][CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 2.0
    assert "smoothing_weight" not in config["rooms"][1]
    assert migrate_stored_rate_penalty(config) is False


def test_runtime_persists_migrated_rate_penalty(tmp_path) -> None:
    save_config(
        tmp_path,
        {
            "instance_id": "house",
            "smoothing_weight": 10.0,
            "rooms": [{"name": "Office", "smoothing_weight": 6.0}],
        },
    )

    runtime = HeatingRuntime(tmp_path)
    stored = load_config(tmp_path)

    assert runtime.options[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 10.0
    assert "smoothing_weight" not in runtime.options
    assert stored[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 10.0
    assert "smoothing_weight" not in stored
    assert stored["rooms"][0][CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 6.0
    assert "smoothing_weight" not in stored["rooms"][0]


def test_tuning_payload_inherit_removes_room_penalty(tmp_path) -> None:
    runtime = HeatingRuntime(
        tmp_path,
        options={
            "instance_id": "house",
            "rooms": [
                {"name": "Erik's Room", "input_rate_of_movement_penalty": 8.0},
                {"name": "Office"},
            ],
        },
    )

    payload = runtime._controller_tuning_payload(
        {
            "smoothing_weight": 10.0,
            "room_controller_weights": {
                "erik_s_room": {
                    "input_rate_of_movement_penalty": None,
                    "soft_constraint_weight": 250.0,
                    "soft_constraint_linear_weight": None,
                    "tracking_weight": None,
                },
            },
        }
    )

    assert payload[CONF_INPUT_RATE_OF_MOVEMENT_PENALTY] == 10.0
    assert "smoothing_weight" not in payload
    erik = payload["rooms"][0]
    assert "input_rate_of_movement_penalty" not in erik
    assert erik["soft_constraint_weight"] == 250.0
    assert "tracking_weight" not in erik
    office = payload["rooms"][1]
    assert "soft_constraint_weight" not in office


def test_preview_room_penalty_does_not_change_the_live_model() -> None:
    from heatingassistant.engine.control_loop import ControlEngine

    engine = ControlEngine(
        {
            "rooms": [
                {"name": "Living Room", "setpoint": 21.0, "temperature": 20.0},
                {"name": "Office", "setpoint": 20.0, "temperature": 19.0},
            ],
            "heat_sources": [
                {
                    "name": "living_heater",
                    "type": "electric_heater",
                    "room": "Living Room",
                    "max_power": 2000.0,
                },
                {
                    "name": "office_heater",
                    "type": "electric_heater",
                    "room": "Office",
                    "max_power": 1500.0,
                },
            ],
            "input_rate_of_movement_penalty": 0.2,
            "nmpc_period": 900.0,
            "nmpc_fast_substeps": 1,
            "nmpc_horizon_h": 0.5,
        }
    )
    if engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")

    prepared = engine.prepare_tuning_preview(
        {
            "room_controller_weights": {
                "living_room": {"input_rate_of_movement_penalty": 9.0},
            }
        },
        {"Living Room": 20.0, "Office": 19.0},
        5.0,
        {"Living Room": 21.0, "Office": 20.0},
    )

    assert prepared.controller is not None
    np.testing.assert_allclose(prepared.controller._input_rate_weights, [9.0, 0.2])
    assert engine.model.rooms["Living Room"].input_rate_of_movement_penalty is None
    assert engine._controller._input_rate_weights[0] == pytest.approx(0.2)


def test_room_config_still_reads_legacy_rate_penalty() -> None:
    from heatingassistant.engine.control_loop import ControlEngine, _build_house_model

    model = _build_house_model(
        [{"name": "Office", "smoothing_weight": 6.0, "tracking_weight": 0.4}]
    )
    assert model.rooms["Office"].input_rate_of_movement_penalty == pytest.approx(6.0)
    assert model.rooms["Office"].tracking_weight == pytest.approx(0.4)

    engine = ControlEngine({"rooms": [{"name": "Office"}], "smoothing_weight": 3.0})
    assert engine._configured_preview_weight(
        CONF_INPUT_RATE_OF_MOVEMENT_PENALTY, 0.1
    ) == pytest.approx(3.0)


def test_negative_room_penalty_is_rejected() -> None:
    with pytest.raises(ValueError, match="finite and >= 0"):
        Room(
            "office",
            1_000_000.0,
            0.05,
            input_rate_of_movement_penalty=-1.0,
        )


def test_normalize_keeps_new_key_when_both_are_sent() -> None:
    overrides = normalize_rate_penalty_overrides(
        {"smoothing_weight": 1.0, "input_rate_of_movement_penalty": 10.0}
    )
    assert overrides == {"input_rate_of_movement_penalty": 10.0}


def test_inherited_rooms_build_house_wide_diagonals() -> None:
    model, sources = _pair()
    ctrl = _controller(model, sources)

    np.testing.assert_allclose(ctrl._input_rate_weights, [0.2, 0.2])
    np.testing.assert_allclose(ctrl._tracking_weights, [0.0, 0.0])
    np.testing.assert_allclose(ctrl._band_weights, [100.0, 100.0])
    np.testing.assert_allclose(ctrl._band_linear_weights, [1.0, 1.0])
    np.testing.assert_allclose(np.diag(ctrl._mpc._ocp._Q_mats[0]), [0.0, 0.0])
    np.testing.assert_allclose(np.diag(ctrl._mpc._ocp._S_bar)[:2], [0.2, 0.2])
    rho = np.asarray(ctrl._mpc._ocp._rho, dtype=float)
    assert rho.shape == (ctrl.horizon, 2)
    np.testing.assert_allclose(rho, 100.0)
    rho_lin = np.asarray(ctrl._mpc._ocp._rho_lin, dtype=float)
    np.testing.assert_allclose(rho_lin, 1.0)


def test_room_rate_penalty_changes_only_that_heaters_diagonal() -> None:
    model, sources = _pair(living_rate=12.0)
    ctrl = _controller(model, sources, input_rate_of_movement_penalty=0.2)

    np.testing.assert_allclose(ctrl._input_rate_weights, [12.0, 0.2])
    np.testing.assert_allclose(np.diag(ctrl._mpc._ocp._S_bar)[:2], [12.0, 0.2])
    assert ctrl._smoothing_weight == pytest.approx(0.2)


def test_explicit_room_penalties_match_inherited_commands() -> None:
    inherited_model, inherited_sources = _pair()
    explicit_model, explicit_sources = _pair(living_rate=0.2, bedroom_rate=0.2)
    for room in explicit_model.rooms.values():
        room.tracking_weight = 0.0
        room.soft_constraint_weight = 100.0
        room.soft_constraint_linear_weight = 1.0
    inherited = _controller(inherited_model, inherited_sources)
    explicit = _controller(explicit_model, explicit_sources)

    inherited_actions = inherited.compute(outdoor_temp=0.0, now=_NOW)
    explicit_actions = explicit.compute(outdoor_temp=0.0, now=_NOW)

    assert set(inherited_actions) == set(explicit_actions)
    for name, value in inherited_actions.items():
        assert explicit_actions[name] == pytest.approx(value, abs=1e-6)


def _first_commands(ctrl: HeatingMPCController) -> np.ndarray:
    """First heater commands from a nonlinear solve.

    ``compute`` only applies a plan that was already accepted. The command
    change the penalty acts on is the solved trajectory.
    """

    plan = ctrl.solve_nmpc(
        0.0,
        _NOW,
        solar_gains={"living_room": 0.0, "bedroom": 0.0},
        outdoor_forecast=[0.0, 0.0],
    )
    return np.asarray(plan["u_star"], dtype=float)[0]


def test_large_room_rate_penalty_reduces_only_that_rooms_command_change() -> None:
    baseline_model, baseline_sources = _pair()
    penalised_model, penalised_sources = _pair(living_rate=1.0e6)
    common = dict(
        mpc_mode="nmpc",
        nmpc_period=900.0,
        nmpc_fast_substeps=1,
        nmpc_horizon_h=0.5,
        nmpc_max_compute_s=8.0,
        input_rate_of_movement_penalty=0.0,
        tracking_weight=0.0,
        soft_constraint_weight=1000.0,
        soft_constraint_linear_weight=0.0,
        energy_weight=0.01,
        terminal_weight=1.0,
    )
    baseline = HeatingMPCController(baseline_model, baseline_sources, **common)
    penalised = HeatingMPCController(penalised_model, penalised_sources, **common)

    baseline_u = _first_commands(baseline)
    penalised_u = _first_commands(penalised)

    assert baseline_u[0] > 0.05
    assert baseline_u[1] > 0.05
    assert penalised_u[0] < baseline_u[0] * 0.25
    assert penalised_u[1] == pytest.approx(baseline_u[1], rel=0.05, abs=0.02)


def test_vector_rate_penalty_gradient_matches_finite_difference() -> None:
    model, sources = _pair(living_rate=4.0)
    ctrl = _controller(
        model,
        sources,
        mpc_mode="nmpc",
        nmpc_period=900.0,
        nmpc_fast_substeps=1,
        nmpc_horizon_h=0.5,
        input_rate_of_movement_penalty=0.5,
    )
    timing = ctrl.timing
    sde = ctrl._control_system
    d_fast = [
        sde.disturbance_vector(0.0, {"living_room": 0.0, "bedroom": 0.0})
        for _ in range(timing.n_fast)
    ]
    t_min = np.array([20.0, 20.0])
    t_max = np.array([22.0, 22.0])
    ocp = MeanOcp(
        sde,
        sources,
        timing,
        ctrl._ekf.x_hat,
        np.zeros(2),
        d_fast,
        t_min=t_min,
        t_max=t_max,
        rho=ctrl._band_weights,
        s_rom=ctrl._input_rate_weights,
        energy_price_weight=0.0,
    )
    u = np.linspace(0.1, 0.4, ocp.n * ocp.nu)
    analytic = ocp.jac(u)
    numeric = np.zeros_like(analytic)
    step = 1e-6
    for index in range(u.size):
        up = u.copy()
        down = u.copy()
        up[index] += step
        down[index] -= step
        numeric[index] = (ocp.cost(up) - ocp.cost(down)) / (2.0 * step)
    np.testing.assert_allclose(analytic, numeric, rtol=1e-4, atol=1e-4)


_ROOM_KEYS = (
    "input_rate_of_movement_penalty",
    "soft_constraint_weight",
    "soft_constraint_linear_weight",
    "tracking_weight",
)
_ALL_HOUSE = {key: None for key in _ROOM_KEYS}


def _erik_placeholder_options() -> dict:
    """Office and Erik's Room as the Office/Erik migration finds them on first start."""

    def room(name: str) -> dict:
        return {"name": name, "thermal_mass": 2_500_000.0, "r_external": 0.05, "setpoint": 22.0}

    return {
        "instance_id": "house",
        "input_rate_of_movement_penalty": 10.0,
        "soft_constraint_weight": 1000.0,
        "rooms": [room("Office"), room("Erik's Room")],
        "heat_sources": [
            {"name": "Office Heater", "type": "electric_heater", "room": "Office", "max_power": 2000.0},
            {"name": "Erik Heater", "type": "electric_heater", "room": "Erik's Room", "max_power": 800.0},
        ],
    }


def _room_weights(runtime: HeatingRuntime, slug: str) -> dict:
    return runtime.controller_config()["room_controller_weights"][slug]


async def test_null_clears_migrated_overrides_through_apply_and_restart(tmp_path) -> None:
    """Apply with null removes Erik's migrated room values for good.

    Path: update_controller_tuning -> _controller_tuning_payload ->
    update_config (which re-runs the room migrations) -> saved config ->
    controller_config snapshot, then a fresh runtime loaded from disk.
    """

    runtime = HeatingRuntime(tmp_path, options=_erik_placeholder_options())
    assert _room_weights(runtime, "erik_s_room") == {
        "input_rate_of_movement_penalty": 200.0,
        "soft_constraint_weight": 250.0,
        "soft_constraint_linear_weight": 100.0,
        "tracking_weight": 0.0,
    }

    await runtime.apply_service(
        "heating_assistant",
        "update_controller_tuning",
        {
            "input_rate_of_movement_penalty": 10.0,
            "room_controller_weights": {"erik_s_room": dict(_ALL_HOUSE), "office": dict(_ALL_HOUSE)},
        },
    )

    assert _room_weights(runtime, "erik_s_room") == _ALL_HOUSE
    stored_erik = next(r for r in load_config(tmp_path)["rooms"] if r["name"] == "Erik's Room")
    for key in _ROOM_KEYS:
        assert key not in stored_erik

    # A later, unrelated Apply runs update_config and the migrations again.
    await runtime.apply_service(
        "heating_assistant", "update_controller_tuning", {"tracking_weight": 0.5}
    )
    assert _room_weights(runtime, "erik_s_room") == _ALL_HOUSE

    assert _room_weights(HeatingRuntime(tmp_path), "erik_s_room") == _ALL_HOUSE


async def test_room_value_on_then_off_round_trips(tmp_path) -> None:
    runtime = HeatingRuntime(tmp_path, options=_erik_placeholder_options())
    key = "input_rate_of_movement_penalty"

    await runtime.apply_service(
        "heating_assistant",
        "update_controller_tuning",
        {"room_controller_weights": {"office": {key: 42.0}}},
    )
    assert _room_weights(runtime, "office")[key] == 42.0

    await runtime.apply_service(
        "heating_assistant",
        "update_controller_tuning",
        {"room_controller_weights": {"office": {key: None}}},
    )
    assert _room_weights(runtime, "office")[key] is None
    assert _room_weights(HeatingRuntime(tmp_path), "office")[key] is None


def test_room_tuning_state_model_switches_both_ways() -> None:
    """Node test of the House/Room state model behind the Tuning page."""

    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        ["node", str(root / "tests" / "panel_room_tuning_model.harness.mjs")],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_room_penalty_fields_are_not_on_the_page_wide_input_listener() -> None:
    """Regression for the one-way toggle.

    The page-wide 'input' listener repainted the room checkbox before the
    checkbox's own 'change' handler ran (browsers fire input, then change),
    so a penalty on the house value could never be switched to a room value.
    """

    from pathlib import Path

    static = Path(__file__).resolve().parents[1] / "heatingassistant" / "app" / "static"
    page = (static / "js" / "pages" / "tuning-controller.js").read_text(encoding="utf-8")
    module = (static / "js" / "pages" / "room-tuning.js").read_text(encoding="utf-8")
    css = (static / "css" / "pages" / "tuning.css").read_text(encoding="utf-8")

    all_inputs = page.split("const allParamInputs = [", 1)[1].split("];", 1)[0]
    assert "room" not in all_inputs.lower()
    assert "refreshInheritedRoomWeights" not in page
    assert "checkbox" not in module
    assert "type: 'button'" in module
    assert "aria-pressed" in module
    assert "A checked box means the room inherits" not in page
    assert "room-weight-card" not in css
    assert "min-height: 44px" in css
