"""Controller Tuning preview helpers for ControlEngine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import copy
import logging
from typing import Any

from . import const
from .nmpc_timing import timing_from_preview_overrides
from .room_weights import (
    PER_ROOM_CONTROLLER_WEIGHTS,
    coerce_optional_weight,
    configured_rate_penalty,
    normalize_rate_penalty_overrides,
    stamp_room_weight_overrides,
    weight_from_room_config,
)
from .naming import room_slug

_LOGGER = logging.getLogger("heatingassistant.engine.control_loop")

# MPC tuning keys accepted by Controller Tuning preview (exclude window detection).
_PREVIEW_TUNING_KEYS = frozenset(
    {
        const.CONF_COMFORT_OFFSET,
        const.CONF_TRACKING_WEIGHT,
        const.CONF_ENERGY_WEIGHT,
        const.CONF_ENERGY_PRICE_WEIGHT,
        const.CONF_INPUT_RATE_OF_MOVEMENT_PENALTY,
        const.CONF_SMOOTHING_WEIGHT,
        const.CONF_SOFT_CONSTRAINT_WEIGHT,
        const.CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT,
        const.CONF_TERMINAL_WEIGHT,
        const.CONF_UPDATE_INTERVAL,
        const.CONF_HORIZON,
        const.CONF_NMPC_PERIOD,
        const.CONF_NMPC_FAST_SUBSTEPS,
        const.CONF_NMPC_HORIZON_H,
        const.CONF_NMPC_MAX_COMPUTE_S,
        const.CONF_MPC_MODE,
    }
)

_PREVIEW_WEIGHT_DEFAULTS: dict[str, float] = {
    const.CONF_TRACKING_WEIGHT: const.DEFAULT_TRACKING_WEIGHT,
    const.CONF_ENERGY_WEIGHT: const.DEFAULT_ENERGY_WEIGHT,
    const.CONF_ENERGY_PRICE_WEIGHT: const.DEFAULT_ENERGY_PRICE_WEIGHT,
    const.CONF_INPUT_RATE_OF_MOVEMENT_PENALTY: const.DEFAULT_INPUT_RATE_OF_MOVEMENT_PENALTY,
    const.CONF_SOFT_CONSTRAINT_WEIGHT: const.DEFAULT_SOFT_CONSTRAINT_WEIGHT,
    const.CONF_SOFT_CONSTRAINT_LINEAR_WEIGHT: const.DEFAULT_SOFT_CONSTRAINT_LINEAR_WEIGHT,
    const.CONF_TERMINAL_WEIGHT: const.DEFAULT_TERMINAL_WEIGHT,
    const.CONF_NMPC_MAX_COMPUTE_S: const.DEFAULT_NMPC_MAX_COMPUTE_S,
}


def _float_room_map(raw: Any) -> dict[str, float]:
    out: dict[str, float] = {}
    if not isinstance(raw, Mapping):
        return out
    for key, value in raw.items():
        try:
            out[str(key)] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _snapshot_from_controller(
    controller: Any,
    *,
    dt: float,
    horizon: int,
    compute_ts: datetime | None = None,
) -> dict[str, Any]:
    """Build a forecast snapshot dict from a one-off controller solve."""

    filtered = _float_room_map(getattr(controller, "filtered_temperatures", None))
    walls = _float_room_map(getattr(controller, "wall_temperatures", None))
    return {
        "mode": "mpc",
        "compute_ts": compute_ts or datetime.now(timezone.utc),
        "predictions": [dict(item) for item in list(getattr(controller, "predictions", []) or [])],
        "linearised_predictions": [
            dict(item)
            for item in list(getattr(controller, "linearised_predictions", []) or [])
        ],
        "wall_predictions": [
            dict(item) for item in list(getattr(controller, "wall_predictions", []) or [])
        ],
        "heating_schedule": [
            dict(item) for item in list(getattr(controller, "heating_schedule", []) or [])
        ],
        "power_trace": [
            {str(room): dict(values) for room, values in dict(item).items()}
            for item in list(getattr(controller, "power_trace", []) or [])
        ],
        "outdoor_forecast": [
            float(value) for value in list(getattr(controller, "outdoor_forecast", []) or [])
        ],
        "solar_forecast": [
            dict(item) for item in list(getattr(controller, "solar_forecast", []) or [])
        ],
        "price_forecast": [
            float(value) for value in list(getattr(controller, "price_forecast", []) or [])
        ],
        "filtered_temperatures": filtered,
        "wall_temperatures": walls,
        "dt": float(dt),
        "horizon": int(horizon),
    }


@dataclass
class _PreparedPreview:
    """Work captured under the control lock. The NLP runs later, outside it."""

    result: dict[str, Any] | None = None
    controller: Any = None
    outdoor_temp: float = 0.0
    compute_now: datetime | None = None
    preview_dt: float = 0.0
    preview_horizon: int = 0
    outdoor_forecast: list[float] | None = None
    cloud_forecast: list[float] | None = None
    cloud_cover_now: float | None = None
    ghi_forecast: list[float | None] | None = None
    ghi_now: float | None = None
    price_forecast: list[float] | None = None
    control_trajectory: Any | None = None


class PreviewMixin:
    """One-off Controller Tuning forecast without mutating the live plan cache."""

    def _preview_matches_live(self, overrides: Mapping[str, Any], timing) -> bool:
        """True when a Tuning preview would solve the same problem as the live plan."""

        if self._controller is None:
            return False
        try:
            live = self._nmpc_timing()
        except ValueError:
            return False
        live_mode = const.coerce_mpc_mode(self.config.get(const.CONF_MPC_MODE))
        draft_mode = const.coerce_mpc_mode(
            overrides.get(const.CONF_MPC_MODE, live_mode)
        )
        if draft_mode != live_mode:
            return False
        if abs(float(timing.dt_s) - float(live.dt_s)) > 1e-6:
            return False
        if int(timing.n_fast) != int(live.n_fast):
            return False
        if abs(float(timing.period_s) - float(live.period_s)) > 1e-6:
            return False
        for key, default in _PREVIEW_WEIGHT_DEFAULTS.items():
            if key not in overrides:
                continue
            try:
                draft = float(overrides[key])
            except (TypeError, ValueError):
                return False
            live_v = self._configured_preview_weight(key, default)
            if abs(draft - live_v) > 1e-9:
                return False
        comfort = overrides.get(const.CONF_COMFORT_OFFSET)
        if comfort is not None:
            try:
                draft_c = float(comfort)
            except (TypeError, ValueError):
                return False
            for name in self.model.rooms:
                if abs(draft_c - self._configured_room_comfort(name)) > 1e-9:
                    return False
        return True

    def _configured_room_comfort(self, name: str) -> float:
        """Comfort the room was configured with, not the schedule's current offset.

        ``stage_nmpc_inputs`` writes the active period's offset onto
        ``room.comfort_offset`` (Night Mode can be 3 °C while the saved global
        is 1 °C). Comparing the draft to that transient value would miss the
        live plan and start another NLP.
        """

        rooms = self.config.get("rooms") or []
        if isinstance(rooms, list):
            for room in rooms:
                if not isinstance(room, Mapping) or room.get("name") != name:
                    continue
                raw = room.get(const.CONF_COMFORT_OFFSET)
                if raw is None:
                    break
                try:
                    return float(raw)
                except (TypeError, ValueError):
                    break
        raw = self.config.get(const.CONF_COMFORT_OFFSET)
        if raw is not None:
            try:
                return float(raw)
            except (TypeError, ValueError):
                pass
        return float(const.DEFAULT_COMFORT_OFFSET)

    def _configured_preview_weight(self, key: str, default: float) -> float:
        """Live house penalty, reading the legacy rate-penalty key when needed."""

        if key == const.CONF_INPUT_RATE_OF_MOVEMENT_PENALTY:
            return configured_rate_penalty(self.config, default)
        try:
            return float(self.config.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    def _room_weight_draft_matches(self, weights: Any) -> bool:
        """True when a Tuning draft does not change any room penalty."""

        if not isinstance(weights, dict) and not isinstance(weights, Mapping):
            return True
        rooms = self.config.get("rooms") or []
        stored: dict[str, Mapping[str, Any]] = {}
        if isinstance(rooms, list):
            for room in rooms:
                if isinstance(room, Mapping) and isinstance(room.get("name"), str):
                    stored[room_slug(str(room["name"]))] = room
                    stored[str(room["name"])] = room
        for name, room in getattr(self.model, "rooms", {}).items():
            entry = weights.get(room_slug(str(name)))
            if entry is None:
                entry = weights.get(name)
            if not isinstance(entry, Mapping):
                continue
            saved = stored.get(room_slug(str(name))) or stored.get(str(name)) or {}
            for key in PER_ROOM_CONTROLLER_WEIGHTS:
                if key not in entry:
                    continue
                try:
                    draft = coerce_optional_weight(entry.get(key))
                    live = weight_from_room_config(saved, key)
                except ValueError:
                    return False
                if draft != live:
                    return False
        return True

    def preview_tuning_forecast(
        self,
        overrides: Mapping[str, Any] | None,
        room_temps: Mapping[str, float | None],
        outdoor_temp: float,
        setpoints: Mapping[str, float] | None = None,
        *,
        outdoor_forecast: list[float] | None = None,
        cloud_forecast: list[float] | None = None,
        cloud_cover_now: float | None = None,
        ghi_forecast: list[float | None] | None = None,
        ghi_now: float | None = None,
        price_forecast: list[float] | None = None,
        now: datetime | None = None,
        control_trajectory: Any | None = None,
    ) -> dict[str, Any]:
        """Run a one-off MPC solve with proposed tuning parameters.

        Does not mutate the live forecast cache, the live room model, or the
        live heat sources. The NLP runs on a copy.

        When the draft matches the live controller and a plan is already
        cached, return that plan instead of solving a second NLP. An empty
        prediction cache is not reusable, so the preview solves.
        """

        prepared = self.prepare_tuning_preview(
            overrides,
            room_temps,
            outdoor_temp,
            setpoints,
            outdoor_forecast=outdoor_forecast,
            cloud_forecast=cloud_forecast,
            cloud_cover_now=cloud_cover_now,
            ghi_forecast=ghi_forecast,
            ghi_now=ghi_now,
            price_forecast=price_forecast,
            now=now,
            control_trajectory=control_trajectory,
        )
        return self.execute_tuning_preview(prepared)

    def prepare_tuning_preview(
        self,
        overrides: Mapping[str, Any] | None,
        room_temps: Mapping[str, float | None],
        outdoor_temp: float,
        setpoints: Mapping[str, float] | None = None,
        *,
        outdoor_forecast: list[float] | None = None,
        cloud_forecast: list[float] | None = None,
        cloud_cover_now: float | None = None,
        ghi_forecast: list[float | None] | None = None,
        ghi_now: float | None = None,
        price_forecast: list[float] | None = None,
        now: datetime | None = None,
        control_trajectory: Any | None = None,
    ) -> _PreparedPreview:
        """Copy the plant under the caller's lock. Does not run the NLP."""

        raw = normalize_rate_penalty_overrides(dict(overrides or {}))
        room_weights = raw.get("room_controller_weights")
        ov = {
            key: value
            for key, value in raw.items()
            if key in _PREVIEW_TUNING_KEYS and value is not None
        }
        try:
            timing = timing_from_preview_overrides(
                self.config,
                ov,
                default_period=const.DEFAULT_NMPC_PERIOD,
                default_substeps=const.DEFAULT_NMPC_FAST_SUBSTEPS,
                default_horizon_h=const.DEFAULT_NMPC_HORIZON_H,
            )
            preview_dt = timing.dt_s
            preview_horizon = timing.n_fast
        except ValueError as exc:
            _LOGGER.warning("preview_tuning_forecast: invalid NMPC timing: %s", exc)
            return _PreparedPreview(result={"error": "invalid_nmpc_timing"})

        if self._preview_matches_live(ov, timing) and self._room_weight_draft_matches(
            room_weights
        ):
            live = self.forecast_snapshot()
            if live.get("predictions"):
                return _PreparedPreview(result=live)

        try:
            model = copy.deepcopy(self.model)
            sources = copy.deepcopy(self.heat_sources)
        except Exception as exc:
            _LOGGER.warning("preview_tuning_forecast: could not copy plant: %s", exc)
            return _PreparedPreview(result={"error": "controller_unavailable"})

        comfort_override = ov.get(const.CONF_COMFORT_OFFSET)
        if comfort_override is not None:
            preview_comfort = float(comfort_override)
            for room in model.rooms.values():
                room.comfort_offset = preview_comfort
        stamp_room_weight_overrides(model, room_weights)
        self._stamp_preview_model(model, room_temps, dict(setpoints or {}))

        preview_ctrl = self._preview_controller(
            ov,
            timing,
            preview_dt,
            preview_horizon,
            model=model,
            heat_sources=sources,
        )
        if preview_ctrl is None:
            return _PreparedPreview(result={"error": "controller_unavailable"})
        self._copy_live_ekf_into(preview_ctrl)
        return _PreparedPreview(
            controller=preview_ctrl,
            outdoor_temp=float(outdoor_temp),
            compute_now=now or datetime.now(timezone.utc),
            preview_dt=float(preview_dt),
            preview_horizon=int(preview_horizon),
            outdoor_forecast=outdoor_forecast,
            cloud_forecast=cloud_forecast,
            cloud_cover_now=cloud_cover_now,
            ghi_forecast=ghi_forecast,
            ghi_now=ghi_now,
            price_forecast=price_forecast,
            control_trajectory=control_trajectory,
        )

    def execute_tuning_preview(self, prepared: _PreparedPreview) -> dict[str, Any]:
        """Run the NLP, or return a result already decided under the lock."""

        if prepared.result is not None:
            return prepared.result
        compute_now = prepared.compute_now or datetime.now(timezone.utc)
        return self._preview_snapshot(
            prepared.controller,
            prepared.outdoor_temp,
            compute_now,
            prepared.preview_dt,
            prepared.preview_horizon,
            outdoor_forecast=prepared.outdoor_forecast,
            cloud_forecast=prepared.cloud_forecast,
            cloud_cover_now=prepared.cloud_cover_now,
            ghi_forecast=prepared.ghi_forecast,
            ghi_now=prepared.ghi_now,
            price_forecast=prepared.price_forecast,
            control_trajectory=prepared.control_trajectory,
        )

    def _stamp_preview_model(
        self,
        model: Any,
        room_temps: Mapping[str, float | None],
        setpoints: Mapping[str, float],
    ) -> None:
        for name, room in model.rooms.items():
            temp = room_temps.get(name)
            if temp is not None:
                room.temperature = float(temp)
            room.setpoint = float(setpoints.get(name, room.setpoint))

    def _preview_controller(
        self,
        ov: Mapping[str, Any],
        timing: Any,
        preview_dt: float,
        preview_horizon: int,
        *,
        model: Any | None = None,
        heat_sources: Any | None = None,
    ) -> Any:
        try:
            return self._build_controller_from_config(
                {**self.config, **ov},
                timing=timing,
                horizon=preview_horizon,
                dt=preview_dt,
                model=model,
                heat_sources=heat_sources,
            )
        except Exception as exc:
            _LOGGER.warning(
                "preview_tuning_forecast: controller build failed: %s", exc
            )
            return None

    def _copy_live_ekf_into(self, preview_ctrl: Any) -> None:
        if self._controller is None:
            return
        try:
            x_hat, P = self._controller.ekf_state
            preview_ctrl.restore_ekf_state(x_hat, P)
        except Exception:  # pragma: no cover - defensive
            _LOGGER.debug(
                "preview_tuning_forecast: could not copy EKF state",
                exc_info=True,
            )

    def _preview_snapshot(
        self,
        preview_ctrl: Any,
        outdoor_temp: float,
        compute_now: datetime,
        preview_dt: float,
        preview_horizon: int,
        *,
        outdoor_forecast: list[float] | None,
        cloud_forecast: list[float] | None,
        cloud_cover_now: float | None,
        ghi_forecast: list[float | None] | None,
        ghi_now: float | None,
        price_forecast: list[float] | None,
        control_trajectory: Any | None = None,
    ) -> dict[str, Any]:
        try:
            if getattr(preview_ctrl, "mpc_mode", None) != const.MPC_MODE_LINEAR:
                plan = preview_ctrl.solve_nmpc(
                    outdoor_temp,
                    now=compute_now,
                    outdoor_forecast=outdoor_forecast,
                    cloud_forecast=cloud_forecast,
                    cloud_cover_now=cloud_cover_now,
                    ghi_forecast=ghi_forecast,
                    ghi_now=ghi_now,
                    price_forecast=price_forecast,
                    control_trajectory=control_trajectory,
                )
                preview_ctrl.apply_nmpc_result(plan)
            preview_ctrl.compute(
                outdoor_temp,
                solar_gains=None,
                now=compute_now,
                outdoor_forecast=outdoor_forecast,
                cloud_forecast=cloud_forecast,
                cloud_cover_now=cloud_cover_now,
                ghi_forecast=ghi_forecast,
                ghi_now=ghi_now,
                price_forecast=price_forecast,
                control_trajectory=control_trajectory,
                run_optimization=True,
            )
        except Exception as exc:
            _LOGGER.warning(
                "preview_tuning_forecast: MPC compute failed: %s", exc
            )
            return {"error": "preview_compute_failed"}
        return _snapshot_from_controller(
            preview_ctrl,
            dt=preview_dt,
            horizon=preview_horizon,
            compute_ts=compute_now,
        )
