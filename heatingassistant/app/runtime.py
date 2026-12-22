"""Application runtime for the MQTT-based Heating Assistant architecture."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import asyncio
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from heatingassistant.app.forecast_payload import build_app_forecast_payload
from heatingassistant.app.disturbance_forecasts import build_mpc_disturbance_inputs
from heatingassistant.app.system_health import evaluate_system_health
from heatingassistant.app.id_history_health import evaluate_id_history_health
from heatingassistant.app.actuation import (
    climate_offset_hold_decision,
    climate_write_payload,
    clamp_to_entity_limits,
    commanded_climate_offset,
    hold_hvac_mode,
    coerce_climate_attrs,
    number_write_payload,
    switch_write_payload,
)
from heatingassistant.app import sysid_services
from heatingassistant.app.plot_history import PlotHistoryStore
from heatingassistant.app import core_restart
from heatingassistant.app import window_override as window_ov
from heatingassistant.fusion.averaging import average_numeric_tags
from heatingassistant.engine.control_loop import ControlEngine, reject_negative_p_gating_knobs
from heatingassistant.engine.weather import attach_condition_from_reason
from heatingassistant.engine import const
from heatingassistant.engine.datasets import DatasetStore
from heatingassistant.engine.electricity_price import (
    PRICE_LATCH_AWAITING,
    PRICE_LATCH_IGNORED,
    PRICE_LATCH_PASSTHROUGH,
    PRICE_LATCH_STATE_KEY,
    PriceDayLatch,
    align_prices_to_horizon,
    collect_price_series,
    live_price_from_series,
)
from heatingassistant.engine.history.store import IdentificationHistoryStore
from heatingassistant.engine.naming import room_slug
from heatingassistant.engine.room_weights import (
    apply_room_controller_weights,
    configured_rate_penalty,
    migrate_stored_rate_penalty,
    normalize_rate_penalty_overrides,
    room_controller_weight_snapshot,
)
from heatingassistant.engine.solar_model import coerce_solar_gain_smoothing_tau_s
from heatingassistant.engine.living_room_fit import apply_living_room_fit
from heatingassistant.engine.room_fits import (
    apply_living_datasheet_pump,
    apply_living_offset_ceiling,
    apply_living_room_one_node_fit,
    apply_no_power_scale,
    apply_office_erik_fits,
)
from heatingassistant.engine.parameter_lifecycle import (
    PARAMETER_HISTORY_KEY,
    PE_FIT_RESULTS_KEY,
    estimated_params_snapshot,
    restore_estimated_parameters,
)
from heatingassistant.engine.heat_sources import HeatSource
from heatingassistant.engine.schedule import EffectiveControlParams
from heatingassistant.engine.schedule_control import (
    ControlTrajectory,
    compute_control_trajectory,
    resolve_room_effective_params,
    schedule_off_zeros_live_actuation,
)

from heatingassistant.mqtt.bridge import InMemoryMqttBus, MqttBus, Unsubscribe
from heatingassistant.mqtt.supervisor import (
    apply_supervisor_mqtt_discovery,
    get_last_discovery_error,
)
from heatingassistant.mqtt.topics import (
    DEFAULT_QOS,
    MqttTagPayload,
    bindings as bindings_topic,
    entities as entities_topic,
    parse_tag_topic,
    status as status_topic,
    step_test_cmd,
    tag_in,
    tag_out,
)
from heatingassistant.persistence import load_config, load_state, save_config, save_state

from heatingassistant.app.runtime_const import (
    _ELECTRICITY_PRICE_ENTITY,
    _MQTT_DISCOVERY_RETRY_INITIAL_S,
    _MQTT_DISCOVERY_RETRY_MAX_S,
    _logger,
)
from heatingassistant.app.control_log_runtime import ControlLogMixin
from heatingassistant.app.runtime_history import HistoryMixin
from heatingassistant.app.runtime_nmpc import NmpcMixin
from heatingassistant.app.runtime_states import HassStatesMixin
from heatingassistant.app.runtime_ticker import TickerMixin
from heatingassistant.app.runtime_wiring import WiringMixin
from heatingassistant.app.step_test_runtime import StepTestMixin


@dataclass(frozen=True)
class Binding:
    """A bridge binding between a HA entity and an App tag."""

    tag: str
    entity_id: str
    direction: str

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "Binding":
        tag = data.get("tag")
        entity_id = data.get("entity_id")
        direction = data.get("direction")
        if not isinstance(tag, str) or not tag:
            raise ValueError("binding tag must be a non-empty string")
        if not isinstance(entity_id, str) or not entity_id:
            raise ValueError("binding entity_id must be a non-empty string")
        if direction not in {"in", "out"}:
            raise ValueError("binding direction must be 'in' or 'out'")
        return cls(tag=tag, entity_id=entity_id, direction=direction)

    def to_dict(self) -> dict[str, str]:
        return {
            "tag": self.tag,
            "entity_id": self.entity_id,
            "direction": self.direction,
        }


class HeatingRuntime(
    ControlLogMixin,
    TickerMixin,
    NmpcMixin,
    HassStatesMixin,
    WiringMixin,
    HistoryMixin,
    StepTestMixin,
):
    """Owns App state and MQTT-facing contract data."""

    def __init__(
        self,
        data_dir: str | Path,
        *,
        bus: MqttBus | None = None,
        options: Mapping[str, Any] | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.options = dict(options) if options is not None else load_config(self.data_dir)
        migrate_stored_rate_penalty(self.options)
        self.state = load_state(self.data_dir)
        self.instance_id = str(self.options.get("instance_id") or "default")
        self.dataset_store = DatasetStore(self.data_dir, entry_id=self.instance_id)
        self.dataset_store.load()
        self.mqtt_broker = self.options.get("mqtt_broker")
        self.bus = bus or InMemoryMqttBus()
        # Derive MQTT tags/bindings from configured HA entity IDs (Ingress UI
        # stores entity_ids; the thin HA bridge consumes the bindings map).
        self._apply_entity_wiring()
        self.bindings = self._load_bindings()
        if not any(
            self.options.get(key) is not None
            for key in (
                const.CONF_NMPC_PERIOD,
                const.CONF_NMPC_FAST_SUBSTEPS,
                const.CONF_NMPC_HORIZON_H,
            )
        ):
            self.options[const.CONF_NMPC_PERIOD] = const.DEFAULT_NMPC_PERIOD
            self.options[const.CONF_NMPC_FAST_SUBSTEPS] = const.DEFAULT_NMPC_FAST_SUBSTEPS
            self.options[const.CONF_NMPC_HORIZON_H] = const.DEFAULT_NMPC_HORIZON_H
        save_config(self.data_dir, self.options)
        self.tag_values: dict[str, Any] = dict(self.state.get("tag_values") or {})
        self.tag_statuses: dict[str, str] = dict(self.state.get("tag_statuses") or {})
        self.tag_timestamps: dict[str, float] = {}
        for key, raw in dict(self.state.get("tag_timestamps") or {}).items():
            try:
                self.tag_timestamps[str(key)] = float(raw)
            except (TypeError, ValueError):
                continue
        self.tag_attributes: dict[str, dict[str, Any]] = {
            str(key): dict(value)
            for key, value in dict(self.state.get("tag_attributes") or {}).items()
            if isinstance(value, Mapping)
        }
        self.room_temperatures: dict[str, float | None] = dict(
            self.state.get("room_temperatures") or {}
        )
        self.actuator_outputs: dict[str, float] = dict(self.state.get("actuator_outputs") or {})
        # Tags whose retained command has already been cleared while the room
        # is watch-only. Not persisted: a restart clears once more.
        self._watch_only_retained_cleared: set[str] = set()
        self._climate_offset_holds: dict[str, dict[str, Any]] = {}
        self._climate_offset_hold_writes = 0
        self._climate_command_now: float | None = None
        if apply_living_room_fit(self.options):
            save_config(self.data_dir, self.options)
        if apply_office_erik_fits(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_room_one_node_fit(self.options):
            save_config(self.data_dir, self.options)
        if apply_no_power_scale(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_datasheet_pump(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_offset_ceiling(self.options):
            save_config(self.data_dir, self.options)
        self.control_engine = ControlEngine(self.options)
        self.control_engine.restore_solar_lpf_runtime(
            filt=self.state.get(const.STATE_SOLAR_GAIN_FILT),
            solar_forecast=self.state.get(const.STATE_SOLAR_FORECAST),
        )
        self._restore_estimated_parameters()
        self.sysid_results: dict[str, Any] = {}
        self.open_loop_results: dict[str, Any] = {}
        self._last_pe_fit: dict[str, Any] | None = None
        # HA entity catalog published by the thin bridge for Ingress pickers
        # (SWD-271). Not persisted — refreshed over MQTT when the bridge starts.
        self._ha_entity_catalog: list[dict[str, str]] = []
        self._ha_entity_catalog_ts: float | None = None
        self._prune_unbound_tag_quality()
        self._subscriptions: list[Unsubscribe] = []
        self._started = False
        self._started_monotonic: float | None = None
        self._history: dict[str, deque[dict[str, Any]]] = {}
        self._history_last_ts: float = 0.0
        self._history_buffer: deque[dict[str, Any]] = deque(
            maxlen=const.HISTORY_BUFFER_SIZE
        )
        self._id_history_last_ts: float = 0.0
        self._id_history_disk_last_ts: float = 0.0
        self._id_history_append_failure_streak: int = 0
        self._id_history_last_append_ok: bool | None = None
        self._last_control_ts: float | None = self._coerce_number(self.state.get("last_control_ts"))
        self._last_nmpc_ts: float | None = self._coerce_number(self.state.get("last_nmpc_ts"))
        if self._last_nmpc_ts is not None:
            # Both countdown rings share this origin; never restore a drifted
            # last_control_ts from older App versions.
            self._last_control_ts = self._last_nmpc_ts
        self._last_control_ran_ts: float | None = self._coerce_number(
            self.state.get("last_control_ran_ts")
        )
        self._ekf_last_t: float | None = self._coerce_number(self.state.get("ekf_last_t"))
        self._clock = time.time
        # Last forecast attributes, kept when a later scalar tag update clears
        # the live attribute dict. The 15-minute tick would otherwise repeat
        # the current outdoor temperature and price across the horizon.
        self._forecast_attr_cache: dict[str, dict[str, Any]] = {}
        self._price_latch = PriceDayLatch.from_dict(self.state.get(PRICE_LATCH_STATE_KEY))
        self._price_live_fallback_logged = False
        self._last_nmpc_attempt_ts: float | None = self._coerce_number(
            self.state.get("last_nmpc_attempt_ts")
        )
        slow_slot = self._coerce_number(self.state.get("last_nmpc_slow_slot"))
        self._last_nmpc_slow_slot: int | None = (
            int(slow_slot) if slow_slot is not None else None
        )
        self._last_control_duration_s: float = float(
            self._coerce_number(self.state.get("last_control_duration_s")) or 0.0
        )
        self._last_nmpc_duration_s: float | None = self._coerce_number(
            self.state.get("last_nmpc_duration_s")
        )
        self._last_control_trajectory: ControlTrajectory | None = None
        self._last_effective_params: dict[str, EffectiveControlParams] = {}
        self._energy_total_wh: dict[str, float] = {
            str(key): float(value)
            for key, value in dict(self.state.get("energy_total_wh") or {}).items()
            if self._coerce_number(value) is not None
        }
        # Do not restore the energy clock from disk — integrating across App
        # downtime would spike Daily Energy on the first control cycle (SWD-269).
        self._energy_last_ts: float | None = None
        # Retry Supervisor discovery when we started without a live MQTT session
        # and credentials were blank / supervisor-sourced (SWD-273).
        self._mqtt_discovery_retry = self._should_retry_mqtt_discovery(self.options)
        self._mqtt_discovery_stop = threading.Event()
        self._mqtt_discovery_thread: threading.Thread | None = None
        # Wall-clock history + control when tag events are quiet (SWD-276).
        self._ticker_stop = threading.Event()
        self._ticker_thread: threading.Thread | None = None
        self._control_lock = threading.Lock()
        self._preview_job_lock = threading.Lock()
        self._preview_job: dict[str, Any] | None = None
        self._pe_lock = threading.Lock()
        self._pe_job: dict[str, Any] = {"status": "idle"}
        self._pe_thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._nmpc_thread: threading.Thread | None = None
        self._nmpc_loop: asyncio.AbstractEventLoop | None = None
        self._nmpc_computing = False
        self._control_computing = False
        self._nmpc_result_ts: float | None = None
        self._history_lock = threading.Lock()
        # Open-window / door override (SWD-298): state machine + debounce timers.
        self._window_tags: dict[str, list[str]] = {}
        self._window_tag_to_room: dict[str, str] = {}
        self._window_state: dict[str, str] = {}
        self._window_state_since: dict[str, datetime] = {}
        self._window_pending: dict[str, asyncio.Task[Any]] = {}
        self._rebuild_window_maps()
        # Durable plot + identification history on the App data volume (SWD-281).
        plot_hours = float(
            self.options.get(const.CONF_PLOT_HISTORY_HOURS, const.DEFAULT_PLOT_HISTORY_HOURS)
        )
        self._plot_history_store = PlotHistoryStore(
            self.data_dir,
            retention_days=PlotHistoryStore.retention_days_for_plot_hours(plot_hours),
        )
        id_days = int(
            self.options.get(
                const.CONF_PARAMETER_ESTIMATION_HISTORY_DAYS,
                const.DEFAULT_PARAMETER_ESTIMATION_HISTORY_DAYS,
            )
        )
        self.id_history_store = IdentificationHistoryStore(
            entry_id=self.instance_id,
            retention_days=id_days,
            data_dir=self.data_dir,
        )
        self._init_control_log()
        self._restore_durable_history(plot_hours=plot_hours)
        self._recompute_room_temperatures()
        self._init_step_tests()
        self._record_history_samples(force=True)

    async def start(self) -> None:
        """Subscribe to inbound tags and publish retained App metadata.

        MQTT publish failures must not prevent Ingress HTTP from coming up —
        the broker may still be starting. Retained metadata is republished when
        the Paho bus reports a successful connect.
        """

        if self._started:
            return
        self._subscriptions.append(
            self.bus.subscribe(
                f"heatingassistant/{self.instance_id}/tag/+/in",
                self._handle_tag_message,
            )
        )
        self._subscriptions.append(
            self.bus.subscribe(
                entities_topic(self.instance_id),
                self._handle_entities_catalog_message,
            )
        )
        self._subscriptions.append(
            self.bus.subscribe(
                step_test_cmd(self.instance_id),
                self._handle_step_test_command,
            )
        )
        # Replay retained catalog for in-memory bus / late subscribers.
        replay = getattr(self.bus, "replay_retained", None)
        if callable(replay):
            await replay(entities_topic(self.instance_id), self._handle_entities_catalog_message)
        add_connect = getattr(self.bus, "add_connect_handler", None)
        if callable(add_connect):
            add_connect(self._on_mqtt_connected)
        self._started = True
        self._started_monotonic = time.monotonic()
        if bool(self.options.get("system_enabled", False)) and self._last_nmpc_ts is None:
            self._anchor_schedule_epoch(time.time())
        self._start_mqtt_discovery_retry()
        await self._publish_startup_metadata()
        # The ticker also samples. Starting it before the startup sample
        # writes a second tick row with the same timestamp.
        self._start_background_ticker()
        if self.step_tests.has_pending():
            self._start_step_test_worker()
            try:
                await self._step_test_tick()
            except Exception:
                _logger.exception("Step test resume failed during runtime start")

    async def _on_mqtt_connected(self) -> None:
        """Republish retained metadata after (re)connect.

        The connect callback must not sample again. ``start`` already wrote
        the startup tick, and a broker that is already connected runs this
        handler in the same second.
        """

        await self._publish_retained_metadata()

    @staticmethod
    def _blank_mqtt_value(value: Any) -> bool:
        return value is None or (isinstance(value, str) and not value.strip())

    @classmethod
    def _should_retry_mqtt_discovery(cls, options: Mapping[str, Any]) -> bool:
        """Retry only while the credential pair is still blank."""

        return cls._blank_mqtt_value(options.get("mqtt_username")) and cls._blank_mqtt_value(
            options.get("mqtt_password")
        )

    def _start_mqtt_discovery_retry(self) -> None:
        """Background thread: rediscover Mosquitto creds while disconnected."""

        if not self._mqtt_discovery_retry:
            return
        if self._mqtt_discovery_thread is not None and self._mqtt_discovery_thread.is_alive():
            return
        reconfigure = getattr(self.bus, "reconfigure", None)
        if not callable(reconfigure):
            return
        self._mqtt_discovery_stop.clear()
        self._mqtt_discovery_thread = threading.Thread(
            target=self._mqtt_discovery_retry_loop,
            name="heatingassistant-mqtt-discovery",
            daemon=True,
        )
        self._mqtt_discovery_thread.start()

    def _mqtt_discovery_retry_loop(self) -> None:
        delay = _MQTT_DISCOVERY_RETRY_INITIAL_S
        while not self._mqtt_discovery_stop.is_set():
            if self._mqtt_connected():
                # Spec: retry only while disconnected — wait longer when healthy.
                if self._mqtt_discovery_stop.wait(timeout=_MQTT_DISCOVERY_RETRY_MAX_S):
                    return
                continue
            if not self._should_retry_mqtt_discovery(self.options):
                return
            if self._mqtt_discovery_stop.wait(timeout=delay):
                return
            if self._mqtt_connected() or not self._should_retry_mqtt_discovery(self.options):
                delay = _MQTT_DISCOVERY_RETRY_INITIAL_S
                continue
            if not self._try_apply_supervisor_mqtt_discovery():
                delay = min(delay * 2.0, _MQTT_DISCOVERY_RETRY_MAX_S)
                continue
            delay = _MQTT_DISCOVERY_RETRY_INITIAL_S

    def _try_apply_supervisor_mqtt_discovery(self) -> bool:
        """Fetch Supervisor MQTT details and reconfigure the bus when useful."""

        prior = {
            "mqtt_broker": self.options.get("mqtt_broker"),
            "mqtt_port": self.options.get("mqtt_port"),
            "mqtt_username": self.options.get("mqtt_username"),
            "mqtt_password": self.options.get("mqtt_password"),
            "mqtt_ssl": self.options.get("mqtt_ssl", False),
        }
        both_blank = self._blank_mqtt_value(prior.get("mqtt_username")) and self._blank_mqtt_value(
            prior.get("mqtt_password")
        )
        if not both_blank:
            # Non-blank pair already present — never blank-and-rediscover over it.
            return False

        # Force a fresh discovery pass so merge takes the full Supervisor
        # endpoint (host/port/ssl/user/pass).
        probe = dict(self.options)
        probe["mqtt_username"] = ""
        probe["mqtt_password"] = ""
        merged = apply_supervisor_mqtt_discovery(probe, fallback=prior)
        if merged.get("mqtt_source") != "supervisor":
            return False

        changed = any(
            merged.get(key) != prior.get(key)
            for key in (
                "mqtt_broker",
                "mqtt_port",
                "mqtt_username",
                "mqtt_password",
                "mqtt_ssl",
            )
        )
        has_creds = not self._blank_mqtt_value(merged.get("mqtt_username"))
        if not has_creds:
            return False
        if not changed and not self._blank_mqtt_value(prior.get("mqtt_username")):
            return False

        self.options["mqtt_broker"] = merged.get("mqtt_broker")
        self.options["mqtt_port"] = merged.get("mqtt_port", 1883)
        self.options["mqtt_username"] = merged.get("mqtt_username") or ""
        self.options["mqtt_password"] = merged.get("mqtt_password") or ""
        self.options["mqtt_ssl"] = bool(merged.get("mqtt_ssl", False))
        self.options["mqtt_source"] = "supervisor"
        self.mqtt_broker = self.options.get("mqtt_broker")
        save_config(self.data_dir, self.options)

        reconfigure = getattr(self.bus, "reconfigure", None)
        if not callable(reconfigure):
            return False
        try:
            reconfigure(
                host=str(self.options.get("mqtt_broker") or ""),
                port=int(self.options.get("mqtt_port") or 1883),
                username=str(self.options.get("mqtt_username") or "") or None,
                password=str(self.options.get("mqtt_password") or ""),
                ssl=bool(self.options.get("mqtt_ssl", False)),
            )
        except Exception:
            _logger.exception("Failed to reconfigure MQTT bus after Supervisor discovery")
            return False
        _logger.info(
            "Applied Supervisor MQTT discovery retry for %s:%s (user=%s)",
            self.options.get("mqtt_broker"),
            self.options.get("mqtt_port"),
            self.options.get("mqtt_username") or "(none)",
        )
        return True

    async def _publish_startup_metadata(self) -> None:
        """Best-effort bindings / control / status publish for Ingress readiness."""

        await self._publish_retained_metadata()
        try:
            await self.run_control_tick()
        except Exception:
            _logger.exception("Control tick failed during runtime start")

    async def _publish_retained_metadata(self) -> None:
        """Republish retained discovery without taking another control sample."""

        try:
            await self.publish_bindings()
        except Exception:
            _logger.exception("Failed to publish MQTT bindings; will retry on connect")
        try:
            await self.publish_status()
        except Exception:
            _logger.exception("Failed to publish MQTT status; will retry on connect")
        try:
            await self.publish_core_restart_required()
        except Exception:
            _logger.exception(
                "Failed to tombstone leftover MQTT Update discovery; will retry on connect"
            )
        try:
            await self._publish_step_test_status()
        except Exception:
            _logger.exception("Failed to publish step-test status; will retry on connect")

    async def stop(self) -> None:
        """Unsubscribe from MQTT topics and stop background workers."""

        self._stop_step_test_worker()
        self._ticker_stop.set()
        if self._ticker_thread is not None:
            self._ticker_thread.join(timeout=2)
            self._ticker_thread = None
        nmpc_thread = getattr(self, "_nmpc_thread", None)
        if nmpc_thread is not None:
            nmpc_thread.join(timeout=5)
            self._nmpc_thread = None
        self._mqtt_discovery_stop.set()
        if self._mqtt_discovery_thread is not None:
            self._mqtt_discovery_thread.join(timeout=2)
            self._mqtt_discovery_thread = None
        for unsubscribe in self._subscriptions:
            unsubscribe()
        self._subscriptions.clear()
        self._cancel_all_window_timers()
        self._started = False
        close = getattr(self.bus, "close", None)
        if callable(close):
            close()

    async def publish_bindings(self) -> None:
        """Publish the retained bridge binding map."""

        await self.bus.publish(
            bindings_topic(self.instance_id),
            json.dumps({"bindings": self.binding_dicts()}, sort_keys=True),
            qos=DEFAULT_QOS,
            retain=True,
        )

    async def publish_status(self) -> None:
        """Publish retained runtime status."""

        await self.bus.publish(
            status_topic(self.instance_id),
            json.dumps(self.status(), sort_keys=True),
            qos=DEFAULT_QOS,
            retain=True,
        )

    async def publish_core_restart_required(self) -> None:
        """Tombstone leftover MQTT Update discovery from SWD-352.

        Restart required is a Settings **repair** on the thin integration
        (HACS path), not an Update entity. Empty retained discovery removes
        any card still sitting under Updates.
        """

        await self.bus.publish(
            core_restart.discovery_topic(), "", qos=DEFAULT_QOS, retain=True
        )
        await self.bus.publish(
            core_restart.state_topic(self.instance_id),
            "",
            qos=DEFAULT_QOS,
            retain=True,
        )

    async def publish_actuator_outputs(self) -> None:
        """Publish the latest App -> HA actuator tag values.

        Internal ``actuator_outputs`` stay as MPC fractions in ``[-1, 1]``.
        Domain-specific HA write payloads (climate mode/setpoint, number %,
        switch bool) are derived at publish time (SWD-280).

        A room with ``watch_only`` true publishes nothing for its heat-source
        tags: no heat, no temperature, and no off. That includes a room that
        is also disabled, and the window-override path, which calls this
        method. The first publish while the flag is true clears the retained
        command with an empty payload. The bridge treats that payload as
        invalid JSON and does not call a climate service, so a later
        subscribe cannot re-apply the last command. Later publishes skip the
        tag. The planner, model, and estimator are not consulted here.
        """

        # Held across each publish so a step-test write cannot land between
        # the ownership check and the planner publish.
        with self.step_tests.lock:
            owned = self.step_tests.held_output_tags()
            command_now = self._climate_command_now
            if command_now is None:
                command_now = time.time()
            for tag, value in sorted(self.actuator_outputs.items()):
                # A running step test owns this tag. Do not clear the retained
                # command and do not publish the planner output over it.
                # Drop any hold so a later internal-temperature reading cannot
                # rewrite the step-test target.
                if tag in owned:
                    self._climate_offset_holds.pop(tag, None)
                    continue
                if self._output_tag_is_watch_only(tag):
                    self._climate_offset_holds.pop(tag, None)
                    if tag not in self._watch_only_retained_cleared:
                        await self.bus.publish(
                            tag_out(self.instance_id, tag),
                            "",
                            qos=DEFAULT_QOS,
                            retain=True,
                        )
                        self._watch_only_retained_cleared.add(tag)
                    continue
                self._watch_only_retained_cleared.discard(tag)
                command = self._actuator_write_value(tag, float(value))
                self._remember_climate_command(tag, command, float(command_now))
                await self.bus.publish(
                    tag_out(self.instance_id, tag),
                    MqttTagPayload(value=command, status="GOOD").encode(),
                    qos=DEFAULT_QOS,
                    retain=True,
                )

    async def _best_effort_mqtt(self, coro: Any, what: str) -> None:
        """Run an MQTT side-effect without failing the HTTP/config path."""

        try:
            await coro
        except Exception:
            _logger.exception("Best-effort MQTT %s failed; will retry on connect", what)

    async def _handle_tag_message(
        self,
        topic: str,
        payload: str | bytes,
        qos: int,
        retain: bool,
        now: float | None = None,
    ) -> None:
        parsed = parse_tag_topic(topic)
        if parsed is None or parsed.instance_id != self.instance_id or parsed.direction != "in":
            return
        tag_payload = MqttTagPayload.decode(payload)
        if self._is_stale_unavailable_payload(parsed.tag, tag_payload, retain=retain):
            return
        previous_value = self.tag_values.get(parsed.tag)
        self.update_tag(parsed.tag, tag_payload)
        # Climate heater feedback tags only refresh anchoring inputs. Re-running
        # MPC here would thrash: write setpoint → HA state change → tag/in →
        # compute → write again (SWD-280 review-fix).
        if self._is_heater_state_feedback_tag(parsed.tag):
            # Offset hold only. This is not a sample: no estimator step, no solve.
            stamp = float(now) if now is not None else float(self._clock())
            await self.reapply_climate_setpoints(now=stamp, tag=parsed.tag)
            return
        # Window/door contacts drive the override state machine + debounce timers
        # without a full MPC cycle (SWD-298).
        if self._is_window_tag(parsed.tag):
            await self._on_window_tag_changed(parsed.tag, previous_value, tag_payload.value)
            return
        # Room temperatures update the estimator on the real elapsed time.
        # Price and other tags only store the value. Neither solves nor writes.
        if self._is_room_measurement_tag(parsed.tag):
            stamp = float(now) if now is not None else float(self._clock())
            self._update_estimate(stamp)

    async def _handle_entities_catalog_message(
        self,
        topic: str,
        payload: str | bytes,
        qos: int,
        retain: bool,
    ) -> None:
        """Accept a retained HA entity catalog from the thin bridge (SWD-271)."""

        if topic != entities_topic(self.instance_id):
            return
        try:
            if isinstance(payload, (bytes, bytearray)):
                payload = payload.decode("utf-8")
            data = json.loads(payload)
            raw = data.get("entities", data) if isinstance(data, dict) else data
            if not isinstance(raw, list):
                raise ValueError("entities catalog must be a list")
            catalog_ts = None
            if isinstance(data, dict) and isinstance(data.get("ts"), (int, float)):
                catalog_ts = float(data["ts"])
        except (TypeError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
            _logger.warning("Ignoring invalid HA entity catalog payload")
            return

        catalog: list[dict[str, str]] = []
        for item in raw:
            if not isinstance(item, Mapping):
                continue
            entity_id = item.get("entity_id")
            if not isinstance(entity_id, str) or "." not in entity_id:
                continue
            name = item.get("name")
            if not isinstance(name, str) or not name:
                name = entity_id
            entry: dict[str, str] = {
                "entity_id": entity_id,
                "name": name,
                "state": str(item.get("state", "unknown")),
            }
            unit = item.get("unit")
            if isinstance(unit, str) and unit:
                entry["unit"] = unit
            catalog.append(entry)
        self._ha_entity_catalog = catalog
        self._ha_entity_catalog_ts = catalog_ts if catalog_ts is not None else time.time()
        self._apply_catalog_to_inbound_tags()
        _logger.debug("Loaded HA entity catalog (%d entities)", len(catalog))

    def update_tag(self, tag: str, payload: MqttTagPayload) -> None:
        """Store a tag payload and recompute any affected room averages."""

        self.tag_values[tag] = payload.value
        self.tag_statuses[tag] = payload.status
        if payload.ts is not None:
            self.tag_timestamps[tag] = float(payload.ts)
        else:
            self.tag_timestamps[tag] = time.time()
        if payload.status == "BAD":
            self.tag_attributes.pop(tag, None)
            self._forecast_attr_cache.pop(tag, None)
        elif payload.attributes is not None:
            # Explicit empty dict clears prior forecast attrs (SWD-278).
            attrs = dict(payload.attributes)
            attach_condition_from_reason(attrs, payload.reason)
            if attrs:
                # A price refresh often republishes the forecast list and omits
                # raw_today. Replacing the whole dict dropped today's quarters,
                # and the lookup then filled "now" with the last forecast hour.
                if tag == self._price_tag():
                    decision = self._price_latch.consider(dict(attrs), datetime.now(timezone.utc))
                    self._note_price_latch(decision)
                    if decision.event == PRICE_LATCH_PASSTHROUGH:
                        previous = self._forecast_attr_cache.get(tag)
                        if isinstance(previous, dict):
                            for key in (
                                "forecast",
                                "raw_today",
                                "raw_tomorrow",
                                "today",
                                "tomorrow",
                                "prices_today",
                                "prices_tomorrow",
                            ):
                                if key not in attrs and key in previous:
                                    attrs[key] = previous[key]
                    elif not decision.attrs:
                        attrs = {}
                    else:
                        attrs = decision.attrs
                if attrs:
                    self.tag_attributes[tag] = attrs
                    self._forecast_attr_cache[tag] = dict(attrs)
                else:
                    self.tag_attributes.pop(tag, None)
                    self._forecast_attr_cache.pop(tag, None)
            else:
                self.tag_attributes.pop(tag, None)
                self._forecast_attr_cache.pop(tag, None)
        else:
            # GOOD scalar-only update: drop the live attribute dict so a failed
            # forecast publish does not keep stale keys on the tag. The planner
            # still reads _forecast_attr_cache, so the last real series survives
            # until the next full payload.
            self.tag_attributes.pop(tag, None)
            cond_attrs: dict[str, Any] = {}
            attach_condition_from_reason(cond_attrs, payload.reason)
            if cond_attrs:
                self.tag_attributes[tag] = cond_attrs
        self._recompute_room_temperatures()
        self._record_history_samples()
        # Plot writers also feed ID history (SWD-318); interval gate dedupes
        # against control-cycle samples.
        self._record_identification_sample()
        self._save_runtime_state()

    def _advance_estimate_clock(self, now: float) -> float:
        """Return seconds since the last estimator update and store ``now``."""

        stamp = float(now)
        last = self._ekf_last_t
        dt = 0.0 if last is None else max(0.0, stamp - float(last))
        self._ekf_last_t = stamp
        return dt

    def _seed_uncommanded_from_actuators(self) -> None:
        """Give a fresh controller the command that is already on the actuator.

        A restart builds ``u_prev`` at zero, then the tick log reads that zero
        while ``u_applied`` is still the restored command. The row shows 0 W
        at full command. Seeding once, only while the model command is still
        zero, makes the logged power the scaled power of that command.
        """

        controller = getattr(self.control_engine, "_controller", None)
        if controller is None:
            return
        previous = getattr(controller, "_u_prev", None)
        if previous is None:
            return
        try:
            if any(abs(float(value)) > 1e-9 for value in previous):
                return
        except (TypeError, ValueError):
            return
        tags = getattr(self.control_engine, "_source_output_tags", {}) or {}
        for source in self.control_engine.heat_sources:
            tag = tags.get(source.name)
            if not isinstance(tag, str):
                continue
            fraction = self._coerce_number(self.actuator_outputs.get(tag))
            if fraction is None:
                continue
            controller.notify_applied_u(source.name, float(fraction))

    def _stage_planner_inputs(self) -> None:
        """Fill solver inputs from the current tags and schedule. No solve."""

        outdoor = self._outdoor_temperature()
        schedule_ctx = self._schedule_control_context()
        disturbances = self._mpc_disturbance_inputs(
            outdoor, now=schedule_ctx["now_utc"]
        )
        self._last_control_trajectory = schedule_ctx["trajectory"]
        self._last_effective_params = schedule_ctx["effective"]
        self._nmpc_plan_wind = self._control_log_wind_forecast(
            now=schedule_ctx["now_utc"]
        )
        self.control_engine.stage_nmpc_inputs(
            outdoor,
            comfort_offsets=schedule_ctx["comfort_offsets"],
            control_trajectory=schedule_ctx["trajectory"],
            now=schedule_ctx["now_utc"],
            **disturbances,
        )

    def _update_estimate(self, now: float, *, use_staged_inputs: bool = False) -> None:
        """One estimator predict+update. No planner solve and no actuator write."""

        dt = self._advance_estimate_clock(now)
        self.control_engine.arm_estimate_dt(dt)
        self._recompute_room_temperatures()
        outdoor = self._outdoor_temperature()
        schedule_ctx = self._schedule_control_context()
        self._apply_window_q_inflation()
        self.control_engine.estimate_measurements(
            self.room_temperatures,
            outdoor,
            schedule_ctx["setpoints"],
            now=schedule_ctx["now_utc"],
            use_staged_inputs=use_staged_inputs,
        )

    def _is_room_measurement_tag(self, tag: str) -> bool:
        for room in self._rooms():
            if tag in self._room_temp_tags(room):
                return True
        return False

    async def _publish_tick_actuators(self, now: float | None = None) -> bool:
        """Publish the command chosen for this sample.

        This is the sample's one actuator write. Climate offset-hold writes
        use ``reapply_climate_setpoints`` and are not counted here.
        """

        self._climate_command_now = None if now is None else float(now)
        try:
            await self._best_effort_mqtt(self.publish_actuator_outputs(), "actuator outputs")
        finally:
            self._climate_command_now = None
        return True

    async def run_control_tick(self, now: float | None = None) -> dict[str, float]:
        """One sample: one estimator step, one planner solve, one actuator write.

        Between samples, ``reapply_climate_setpoints`` may write the climate
        target again when the pump's internal temperature changes. That path
        does not step the estimator and does not solve. It is the documented
        exception to the one-write sample (SWD-598 / PR #710).
        """

        stamp = float(self._clock()) if now is None else float(now)
        self._active_tick_now = stamp
        self._last_control_ran_ts = time.time()
        controller = getattr(self.control_engine, "_controller", None)
        if controller is None or (
            const.coerce_mpc_mode(self.options.get(const.CONF_MPC_MODE)) == const.MPC_MODE_LINEAR
        ):
            dt = self._advance_estimate_clock(stamp)
            return await self.run_control_cycle(estimate_dt=dt, now=stamp)
        # The planner path never reaches run_control_cycle, which used to be the
        # only place energy was integrated. The command held since the previous
        # tick has run for the whole interval, so integrate it before this tick's
        # solve can replace it. Without this the energy totals freeze and the
        # Daily Energy KPI reads 0.0 kWh.
        self._accumulate_energy(stamp)
        self._seed_uncommanded_from_actuators()
        self._stage_planner_inputs()
        self._update_estimate(stamp, use_staged_inputs=True)
        self._record_control_log_tick(stamp)
        self._schedule_nmpc_worker()
        return dict(self.actuator_outputs)

    async def run_control_cycle(
        self,
        *,
        wait_for_lock: bool = False,
        estimate_dt: float | None = None,
        now: float | None = None,
    ) -> dict[str, float]:
        """Compute and publish actuator outputs for the current runtime state."""

        if wait_for_lock:
            if not self._control_lock.acquire(blocking=True, timeout=30.0):
                _logger.warning("Control cycle after NMPC timed out waiting for lock")
                return dict(self.actuator_outputs)
        elif not self._control_lock.acquire(blocking=False):
            # Another cycle (MQTT tag or ticker) is already running.
            return dict(self.actuator_outputs)
        try:
            self._control_computing = True
            await self._best_effort_mqtt(self.publish_status(), "control computing")
            if estimate_dt is not None:
                self.control_engine.arm_estimate_dt(estimate_dt)
            sample_stamp = float(now) if now is not None else time.time()
            started = time.time()
            self._refresh_configured_sensor_quality()
            self._sync_p_fast_index(sample_stamp)
            self._recompute_room_temperatures()
            outdoor = self._outdoor_temperature()
            disturbances = self._mpc_disturbance_inputs(outdoor)
            schedule_ctx = self._schedule_control_context()
            self._apply_window_q_inflation()
            outputs = self.control_engine.compute_actions(
                self.room_temperatures,
                outdoor,
                schedule_ctx["setpoints"],
                comfort_offsets=schedule_ctx["comfort_offsets"],
                control_trajectory=schedule_ctx["trajectory"],
                disabled_sources=schedule_ctx["disabled_sources"],
                now=schedule_ctx["now_utc"],
                **disturbances,
            )
            self._last_control_trajectory = schedule_ctx["trajectory"]
            self._last_effective_params = schedule_ctx["effective"]
            self.actuator_outputs = dict(outputs)
            self._clamp_window_override_actuators()
            now = time.time()
            self._accumulate_energy(now)
            self._last_control_ran_ts = now
            self._last_control_duration_s = max(0.0, now - started)
            # Gate on update_interval — do not force a sample every control/tag.
            pending_plot = self._record_history_samples(persist=False)
            if pending_plot:
                await asyncio.to_thread(
                    self._plot_history_store.append_samples, pending_plot
                )
                await asyncio.to_thread(self._plot_history_store.purge_old)
            id_record = self._take_identification_sample(now)
            if id_record is not None:
                try:
                    await self.id_history_store.async_append(id_record)
                except Exception:
                    _logger.exception(
                        "Failed to persist identification history record"
                    )
                    self._note_identification_append_failure()
                else:
                    self._commit_identification_sample(id_record)
                    try:
                        await self.id_history_store.async_purge_old()
                    except Exception:
                        _logger.exception(
                            "Failed to purge old identification history"
                        )
            self._record_control_log_tick(now)
            self._save_runtime_state()
            await self._publish_tick_actuators(sample_stamp)
            return dict(self.actuator_outputs)
        finally:
            self._control_computing = False
            try:
                await self._best_effort_mqtt(self.publish_status(), "status")
            finally:
                self._control_lock.release()

    async def update_config(
        self,
        updates: Mapping[str, Any],
        now: float | None = None,
    ) -> dict[str, Any]:
        """Persist config updates and rebuild runtime-derived state."""

        reject_negative_p_gating_knobs(updates)
        was_enabled = bool(self.options.get("system_enabled", False))
        self.options = {**self.options, **dict(updates)}
        migrate_stored_rate_penalty(self.options)
        if apply_living_room_fit(self.options):
            save_config(self.data_dir, self.options)
        if apply_office_erik_fits(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_room_one_node_fit(self.options):
            save_config(self.data_dir, self.options)
        if apply_no_power_scale(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_datasheet_pump(self.options):
            save_config(self.data_dir, self.options)
        if apply_living_offset_ceiling(self.options):
            save_config(self.data_dir, self.options)
        now_enabled = bool(self.options.get("system_enabled", False))
        if now_enabled and not was_enabled:
            self._anchor_schedule_epoch(time.time())
        self.instance_id = str(self.options.get("instance_id") or "default")
        if getattr(getattr(self, "dataset_store", None), "path", None) is not None:
            expected_name = f"{self.instance_id}.json"
            if self.dataset_store.path.name != expected_name:
                self.dataset_store = DatasetStore(self.data_dir, entry_id=self.instance_id)
                self.dataset_store.load()
        self.mqtt_broker = self.options.get("mqtt_broker")
        self._apply_entity_wiring()
        self.bindings = self._load_bindings()
        save_config(self.data_dir, self.options)
        self._rebuild_window_maps()
        self.control_engine.update_config(self.options)
        self._bind_control_log()
        self._record_control_log_params()
        for key in (
            const.CONF_UPDATE_INTERVAL,
            const.CONF_HORIZON,
            const.CONF_NMPC_PERIOD,
            const.CONF_NMPC_FAST_SUBSTEPS,
            const.CONF_NMPC_HORIZON_H,
        ):
            if key in self.control_engine.config:
                self.options[key] = self.control_engine.config[key]
        save_config(self.data_dir, self.options)
        self._restore_estimated_parameters()
        self._sync_history_retention()
        self._recompute_room_temperatures()
        self._record_history_samples(force=True)
        self._save_runtime_state()
        # Persist locally even when Mosquitto is down (SWD-269) — Ingress must
        # not 502 on Controller Tuning Apply / config writes.
        await self._best_effort_mqtt(self.publish_bindings(), "bindings")
        await self.run_control_tick(now=now)
        return dict(self.options)

    async def update_schedule(
        self,
        room_name: str,
        *,
        periods: list[Mapping[str, Any]] | None = None,
        enabled: bool | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        """Persist one room schedule in App config for dashboard edits."""

        slug = self._room_slug(room_name)
        if not slug:
            raise ValueError("room_name must be a non-empty string")

        schedules = self.schedules()
        current = dict(schedules.get(slug) or {"enabled": True, "periods": []})
        if periods is not None:
            if not isinstance(periods, list):
                raise ValueError("periods must be a list")
            current["periods"] = [dict(period) for period in periods if isinstance(period, Mapping)]
        if enabled is not None:
            current["enabled"] = bool(enabled)

        schedules[slug] = current
        self.options["schedules"] = schedules
        save_config(self.data_dir, self.options)
        self.control_engine.update_config(self.options)
        self._restore_estimated_parameters()
        self._save_runtime_state()
        await self.run_control_tick(now=now)
        return self.schedules()

    async def apply_service(self, domain: str, service: str, data: Mapping[str, Any]) -> dict[str, Any]:
        """Apply dashboard service calls through the App configuration API."""

        payload = dict(data)
        if domain == "heating_assistant":
            if service == "update_room_schedule":
                return {
                    "room_schedules": await self.update_schedule(
                        str(payload.get("room_name") or ""),
                        periods=payload.get("periods") if isinstance(payload.get("periods"), list) else [],
                    )
                }
            if service == "set_schedule_enabled":
                return {
                    "room_schedules": await self.update_schedule(
                        str(payload.get("room_name") or ""),
                        enabled=bool(payload.get("enabled")),
                    )
                }
            if service == "update_ui_settings":
                return {"ui_settings": await self.update_ui_settings(payload)}
            if service == "update_rooms":
                rooms = payload.get("rooms")
                if not isinstance(rooms, list):
                    raise ValueError("rooms must be a list")
                return {"config": await self.update_config({"rooms": rooms})}
            if service == "update_heat_sources":
                sources = payload.get("heat_sources")
                if not isinstance(sources, list):
                    raise ValueError("heat_sources must be a list")
                return {"config": await self.update_config({"heat_sources": sources})}
            if service in {"update_system_config", "update_system_params", "update_controller_tuning"}:
                if service == "update_controller_tuning":
                    payload = self._controller_tuning_payload(payload)
                return {"config": await self.update_config(payload)}
            if service == "set_system_enabled":
                return {"config": await self.update_config({"system_enabled": bool(payload.get("enabled"))})}
            if service == "set_room_setpoint":
                return {"config": await self._update_room_value(payload, "setpoint")}
            if service == "set_room_comfort_offset":
                return {"config": await self._update_room_value(payload, "comfort_offset")}
            if service == "set_room_enabled":
                return {"config": await self._set_room_enabled(payload)}
            if service == "estimate_parameters_ml":
                return sysid_services.start_estimate_parameters_ml(self, payload)
            if service == "cancel_parameter_estimation":
                return sysid_services.cancel_estimate_parameters_ml(self)
            sysid_handler = {
                "get_pe_coverage": sysid_services.handle_get_pe_coverage,
                "get_pe_inputs": sysid_services.handle_get_pe_inputs,
                "run_sysid_simulation": sysid_services.handle_run_sysid_simulation,
                "run_open_loop_simulation": sysid_services.handle_run_open_loop_simulation,
                "store_identified_parameters": sysid_services.handle_store_identified_parameters,
                "update_estimation_params": sysid_services.handle_update_estimation_params,
                "delete_parameter_history": sysid_services.handle_delete_parameter_history,
                "delete_pe_fit_result": sysid_services.handle_delete_pe_fit_result,
                "create_dataset": sysid_services.handle_create_dataset,
                "delete_dataset": sysid_services.handle_delete_dataset,
            }.get(service)
            if sysid_handler is not None:
                return await sysid_handler(self, payload)
            if service in {"start_step_test", "stop_step_test", "export_step_test", "step_test_status"}:
                action = {
                    "start_step_test": "start",
                    "stop_step_test": "stop",
                    "export_step_test": "export",
                    "step_test_status": "status",
                }[service]
                return await self._run_step_test_command({**payload, "action": action})
            # Mutating sysid/experiment services are accepted as no-ops until the
            # App runtime owns those stores.
            return {"accepted": True, "domain": domain, "service": service}

        if domain == "climate" and service in {"set_temperature", "turn_on", "turn_off"}:
            return await self._apply_climate_service(service, payload)

        raise ValueError(f"unsupported service {domain}.{service}")

    async def update_ui_settings(self, updates: Mapping[str, Any]) -> dict[str, float]:
        """Persist dashboard display-window settings."""

        allowed = {const.CONF_PLOT_HISTORY_HOURS, const.CONF_PLOT_FORECAST_HOURS}
        next_updates: dict[str, float] = {}
        for key in allowed:
            if key in updates:
                next_updates[key] = float(updates[key])
        if next_updates:
            await self.update_config(next_updates)
        return self.ui_settings()

    async def update_bindings(self, bindings: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
        """Persist bridge bindings and publish the retained binding map."""

        self.options["bindings"] = [dict(item) for item in bindings]
        self.bindings = self._load_bindings()
        save_config(self.data_dir, self.options)
        self._save_runtime_state()
        await self._best_effort_mqtt(self.publish_bindings(), "bindings")
        await self._best_effort_mqtt(self.publish_status(), "status")
        return self.binding_dicts()
    def room_temperature(self, room_name: str) -> float | None:
        """Return the current fused temperature for a room."""

        return self.room_temperatures.get(room_name)

    def binding_dicts(self) -> list[dict[str, str]]:
        return [binding.to_dict() for binding in self.bindings]

    def config(self) -> dict[str, Any]:
        """Return the persisted App configuration."""

        return dict(self.options)

    def schedules(self) -> dict[str, dict[str, Any]]:
        """Return schedule payloads keyed by room slug, matching panel WS shape."""

        source = self.options.get("schedules", self.options.get("room_schedules", {}))
        schedules: dict[str, dict[str, Any]] = {}
        if isinstance(source, Mapping):
            for key, value in source.items():
                slug = self._room_slug(str(key))
                if slug:
                    schedules[slug] = self._normalise_schedule(value)

        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            slug = self._room_slug(name)
            room_schedule = room.get("schedule")
            if slug not in schedules and room_schedule is not None:
                schedules[slug] = self._normalise_schedule(room_schedule)
            schedules.setdefault(slug, {"enabled": self._room_enabled(room), "periods": []})
        return schedules

    def _parameter_history_for_ui(self) -> list[dict[str, Any]]:
        """Return parameter history with room keys slugified for the panel."""

        estimated_snapshot = self.options.get(const.CONF_ESTIMATED_PARAMS)
        parameter_history = self.options.get(PARAMETER_HISTORY_KEY)
        if not isinstance(parameter_history, list):
            parameter_history = []
            if isinstance(estimated_snapshot, Mapping):
                snapshot_history = estimated_snapshot.get("history")
                if isinstance(snapshot_history, list):
                    parameter_history = [
                        dict(item) for item in snapshot_history if isinstance(item, Mapping)
                    ]
        ui_history: list[dict[str, Any]] = []
        for entry in parameter_history:
            if not isinstance(entry, Mapping):
                continue
            item = dict(entry)
            rooms = item.get("rooms")
            if isinstance(rooms, Mapping):
                item["rooms"] = {
                    self._room_slug(str(room_name)): (
                        dict(room_data) if isinstance(room_data, Mapping) else room_data
                    )
                    for room_name, room_data in rooms.items()
                }
            tw = item.get("t_wall_initial")
            if isinstance(tw, Mapping):
                item["t_wall_initial"] = {
                    self._room_slug(str(room_name)): value
                    for room_name, value in tw.items()
                }
            by_ds = item.get("t_wall_initial_by_dataset")
            if isinstance(by_ds, Mapping):
                item["t_wall_initial_by_dataset"] = {
                    str(dataset_id): {
                        self._room_slug(str(room_name)): value
                        for room_name, value in (block.items() if isinstance(block, Mapping) else [])
                    }
                    for dataset_id, block in by_ds.items()
                }
            fp = item.get("param_fingerprint")
            if isinstance(fp, Mapping):
                item["param_fingerprint"] = {
                    self._room_slug(str(room_name)): (
                        dict(room_data) if isinstance(room_data, Mapping) else room_data
                    )
                    for room_name, room_data in fp.items()
                }
            ui_history.append(item)
        return ui_history

    def _slugify_mapping_keys(self, values: Mapping[str, Any] | None) -> dict[str, Any]:
        if not isinstance(values, Mapping):
            return {}
        out: dict[str, Any] = {}
        for room_name, room_data in values.items():
            out[self._room_slug(str(room_name))] = (
                dict(room_data) if isinstance(room_data, Mapping) else room_data
            )
        return out

    def _pe_fit_results_for_ui(self) -> list[dict[str, Any]]:
        """House-level PE catalog with room keys slugified for the panel."""

        catalog = self.options.get(PE_FIT_RESULTS_KEY)
        if not isinstance(catalog, list):
            return []
        ui_rows: list[dict[str, Any]] = []
        for entry in catalog:
            if not isinstance(entry, Mapping):
                continue
            item = dict(entry)
            item["rooms"] = self._slugify_mapping_keys(item.get("rooms"))
            tw = item.get("t_wall_initial")
            if isinstance(tw, Mapping):
                item["t_wall_initial"] = self._slugify_mapping_keys(tw)
            fp = item.get("param_fingerprint")
            if isinstance(fp, Mapping):
                item["param_fingerprint"] = self._slugify_mapping_keys(fp)
            ui_rows.append(item)
        return ui_rows

    def controller_config(self) -> dict[str, Any]:
        """Return the industrial panel's controller-configuration snapshot."""

        parameter_history = self._parameter_history_for_ui()
        config = {
            const.CONF_MPC_MODE: const.coerce_mpc_mode(
                self.options.get(const.CONF_MPC_MODE, const.DEFAULT_MPC_MODE)
            ),
            "comfort_offset": float(self.options.get("comfort_offset", const.DEFAULT_COMFORT_OFFSET)),
            "tracking_weight": float(self.options.get("tracking_weight", 1.0)),
            "energy_weight": float(self.options.get("energy_weight", 1.0)),
            "energy_price_weight": float(
                self.options.get("energy_price_weight", const.DEFAULT_ENERGY_PRICE_WEIGHT)
            ),
            "input_rate_of_movement_penalty": configured_rate_penalty(self.options, 0.05),
            "soft_constraint_weight": float(self.options.get("soft_constraint_weight", 10.0)),
            "soft_constraint_linear_weight": float(
                self.options.get("soft_constraint_linear_weight", 0.0)
            ),
            "terminal_weight": float(self.options.get("terminal_weight", 1.0)),
            "horizon": int(self.options.get("horizon", const.DEFAULT_HORIZON)),
            "update_interval": int(
                self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL)
            ),
            const.CONF_NMPC_PERIOD: float(
                self.options.get(const.CONF_NMPC_PERIOD, const.DEFAULT_NMPC_PERIOD)
            ),
            const.CONF_NMPC_FAST_SUBSTEPS: int(
                self.options.get(
                    const.CONF_NMPC_FAST_SUBSTEPS, const.DEFAULT_NMPC_FAST_SUBSTEPS
                )
            ),
            const.CONF_NMPC_HORIZON_H: float(
                self.options.get(const.CONF_NMPC_HORIZON_H, const.DEFAULT_NMPC_HORIZON_H)
            ),
            const.CONF_NMPC_MAX_COMPUTE_S: const.coerce_nmpc_max_compute_s(
                self.options.get(
                    const.CONF_NMPC_MAX_COMPUTE_S, const.DEFAULT_NMPC_MAX_COMPUTE_S
                )
            ),
            "window_open_debounce": int(
                self.options.get("window_open_debounce", const.DEFAULT_WINDOW_OPEN_DEBOUNCE)
            ),
            "window_open_close_settle": int(
                self.options.get(
                    "window_open_close_settle", const.DEFAULT_WINDOW_OPEN_CLOSE_SETTLE
                )
            ),
            "window_open_q_inflation": float(
                self.options.get(
                    "window_open_q_inflation", const.DEFAULT_WINDOW_OPEN_Q_INFLATION
                )
            ),
            "room_schedules": self.schedules(),
            "room_comfort_offsets": self._room_comfort_offsets(),
            "room_controller_weights": room_controller_weight_snapshot(self._rooms()),
            "room_enabled": self._room_enabled_map(),
            "room_active": self._room_enabled_map(),
            "system_enabled": bool(self.options.get("system_enabled", False)),
            "parameter_history": parameter_history,
            "pe_fit_results": self._pe_fit_results_for_ui(),
            "sigma_w": float(self.options.get(const.CONF_SIGMA_W, const.DEFAULT_SIGMA_W)),
            "sigma_v": float(self.options.get(const.CONF_SIGMA_V, const.DEFAULT_SIGMA_V)),
            "parameter_estimation_horizon_hours": float(
                self.options.get(
                    const.CONF_PARAMETER_ESTIMATION_HORIZON_HOURS,
                    const.DEFAULT_PARAMETER_ESTIMATION_HORIZON_HOURS,
                )
            ),
        }
        return config

    def ui_settings(self) -> dict[str, float]:
        """Return dashboard plotting window settings."""

        return {
            const.CONF_PLOT_HISTORY_HOURS: float(
                self.options.get(
                    const.CONF_PLOT_HISTORY_HOURS, const.DEFAULT_PLOT_HISTORY_HOURS
                )
            ),
            const.CONF_PLOT_FORECAST_HOURS: float(
                self.options.get(
                    const.CONF_PLOT_FORECAST_HOURS, const.DEFAULT_PLOT_FORECAST_HOURS
                )
            ),
        }

    def model_config(self) -> dict[str, Any]:
        """Return editable model/system configuration for the panel config pages."""

        system = {
            const.CONF_OUTDOOR_TEMP_ENTITY: self.options.get(
                const.CONF_OUTDOOR_TEMP_ENTITY, ""
            ),
            const.CONF_WEATHER_ENTITY: self.options.get(const.CONF_WEATHER_ENTITY, ""),
            const.CONF_SOLAR_RADIATION_ENTITY: self.options.get(
                const.CONF_SOLAR_RADIATION_ENTITY, ""
            ),
            const.CONF_PRICE_ENTITY: self.options.get(const.CONF_PRICE_ENTITY, ""),
            const.CONF_LATITUDE: self.options.get(const.CONF_LATITUDE, 0.0),
            const.CONF_LONGITUDE: self.options.get(const.CONF_LONGITUDE, 0.0),
            const.CONF_SOLAR_GAIN_SMOOTHING_TAU_S: (
                coerce_solar_gain_smoothing_tau_s(
                    self.options.get(
                        const.CONF_SOLAR_GAIN_SMOOTHING_TAU_S,
                        const.SOLAR_GAIN_SMOOTHING_TAU_S,
                    )
                )
            ),
        }
        return {
            "rooms": [dict(room) for room in self._rooms()],
            "heat_sources": [dict(source) for source in self._heat_sources()],
            "system": system,
            "ui_settings": self.ui_settings(),
            "system_params": {
                const.CONF_PARAMETER_ESTIMATION_HISTORY_DAYS: int(
                    self.options.get(
                        const.CONF_PARAMETER_ESTIMATION_HISTORY_DAYS,
                        const.DEFAULT_PARAMETER_ESTIMATION_HISTORY_DAYS,
                    )
                ),
                const.CONF_PE_MAX_COMPUTE_S: float(
                    self.options.get(
                        const.CONF_PE_MAX_COMPUTE_S,
                        const.DEFAULT_PE_MAX_COMPUTE_S,
                    )
                ),
            },
            "enums": {
                "floor_types": list(const.FLOOR_TYPE_DEFAULTS.keys()),
                "facade_colours": list(const.FACADE_COLOUR_TO_ABSORPTANCE.keys()),
                "solar_exposures": list(const.SOLAR_EXPOSURE_TO_APERTURE.keys()),
                "envelope_tightness": list(
                    const.ENVELOPE_TIGHTNESS_TO_INFILTRATION_FRACTION.keys()
                ),
                "envelope_tightness_map": dict(
                    const.ENVELOPE_TIGHTNESS_TO_INFILTRATION_FRACTION
                ),
                "source_types": list(const.ALL_SOURCE_TYPES),
                "hvac_modes": [
                    const.SOURCE_HVAC_MODE_HEAT,
                    const.SOURCE_HVAC_MODE_COOL,
                    const.SOURCE_HVAC_MODE_HEAT_COOL,
                ],
            },
        }

    def _plot_outdoor_history(self) -> list[dict[str, Any]]:
        """Outdoor samples in the plot window, oldest first. Current parameters apply."""

        hours = self.options.get(const.CONF_PLOT_HISTORY_HOURS, const.DEFAULT_PLOT_HISTORY_HOURS)
        try:
            window_s = max(0.0, float(hours)) * 3600.0
        except (TypeError, ValueError):
            window_s = float(const.DEFAULT_PLOT_HISTORY_HOURS) * 3600.0
        end = time.time()
        entity = "sensor.heating_assistant_outdoor_temperature_measured"
        samples = self.history(entity_ids=[entity], start_ts=end - window_s, end_ts=end).get(entity, [])
        points: list[dict[str, Any]] = []
        for sample in samples:
            try:
                outdoor = float(sample["s"])
                lu = float(sample["lu"])
            except (KeyError, TypeError, ValueError):
                continue
            if outdoor != outdoor:
                continue
            points.append(
                {
                    "time": datetime.fromtimestamp(lu, tz=timezone.utc).isoformat(),
                    "outdoor_temp": outdoor,
                }
            )
        return points

    def forecasts(self, plot_forecast_hours: float | None = None) -> dict[str, Any]:
        """Return MPC trajectories for Ingress plots (SWD-277/278)."""

        snapshot = self.control_engine.forecast_snapshot()
        price_tag = self.options.get("price_tag") or "energy_price"
        if not isinstance(price_tag, str) or not price_tag:
            price_tag = "energy_price"
        energy_price = self._coerce_number(self.tag_values.get(price_tag))
        if energy_price is None and price_tag != "energy_price":
            energy_price = self._coerce_number(self.tag_values.get("energy_price"))
        outdoor_temp = self._outdoor_temperature()
        dt = float(snapshot.get("dt") or self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL))
        n_pred = len(list(snapshot.get("predictions") or []))
        if plot_forecast_hours is not None and dt > 0:
            target_steps = max(0, int(round(float(plot_forecast_hours) * 3600.0 / dt)))
        else:
            target_steps = n_pred
        traj_steps = max(n_pred, target_steps, 1) + 1  # cover now + futures
        trajectory = self._build_control_trajectory(n_steps=traj_steps, dt_seconds=dt)
        return build_app_forecast_payload(
            rooms=self._rooms_for_forecast(),
            room_temperatures=self.room_temperatures,
            outdoor_temp=outdoor_temp,
            energy_price=energy_price,
            snapshot=snapshot,
            plot_forecast_hours=plot_forecast_hours,
            room_power_meta=self.control_engine.room_power_meta(outdoor_temp),
            room_capacity=self.control_engine.room_heating_capacity,
            room_cooling_capacity=self.control_engine.room_cooling_capacity,
            room_datasheet_bounds=self.control_engine.room_datasheet_bounds,
            outdoor_history=self._plot_outdoor_history(),
            control_trajectory=trajectory,
        )

    def preview_tuning_forecast(
        self,
        tuning_params: Mapping[str, Any] | None = None,
        plot_forecast_hours: float | None = None,
    ) -> dict[str, Any]:
        """One-off MPC solve with proposed tuning params (not applied).

        Returns the same payload shape as :meth:`forecasts`, or
        ``{"error": "..."}`` when a required input is missing.
        """

        overrides = {
            key: value
            for key, value in dict(tuning_params or {}).items()
            if key
            not in {
                "type",
                "id",
                "plot_forecast_hours",
                "plot_forecast_steps",
            }
            and value is not None
        }
        outdoor_temp = self._outdoor_temperature()
        if outdoor_temp is None:
            return {"error": "outdoor_temperature_unavailable"}

        from heatingassistant.engine.nmpc_timing import (  # noqa: PLC0415
            timing_from_preview_overrides,
        )

        try:
            preview_timing = timing_from_preview_overrides(
                self.options,
                overrides,
                default_period=const.DEFAULT_NMPC_PERIOD,
                default_substeps=const.DEFAULT_NMPC_FAST_SUBSTEPS,
                default_horizon_h=const.DEFAULT_NMPC_HORIZON_H,
            )
            preview_horizon = preview_timing.n_fast
            preview_dt = preview_timing.dt_s
        except ValueError:
            return {"error": "invalid_nmpc_timing"}
        # Take a short snapshot of disturbances, the schedule, and a copy of
        # the plant. The NLP runs after the lock is released so a live P
        # publish is not blocked for the whole solve. If the lock is already
        # held, fail immediately instead of waiting out the old 90 s timeout.
        if not self._control_lock.acquire(blocking=False):
            return {"error": "controller_busy"}
        try:
            disturbances = self._mpc_disturbance_inputs(
                outdoor_temp,
                horizon=preview_horizon,
                dt_s=preview_dt,
            )
            # When previewing a global comfort_offset, hold that draft band flat
            # (SWD-285) — skip schedule trajectory so rooms[] overrides win.
            comfort_override = overrides.get(const.CONF_COMFORT_OFFSET)
            trajectory = None
            if comfort_override is None:
                trajectory = self._build_control_trajectory(
                    n_steps=max(preview_horizon, 1) + 1,
                    dt_seconds=preview_dt,
                )

            prepared = self.control_engine.prepare_tuning_preview(
                overrides,
                self.room_temperatures,
                outdoor_temp,
                self._setpoints(),
                control_trajectory=trajectory,
                **disturbances,
            )
        finally:
            self._control_lock.release()

        snapshot = self.control_engine.execute_tuning_preview(prepared)
        if snapshot.get("error"):
            return snapshot

        rooms = [dict(room) for room in self._rooms()]
        if comfort_override is not None:
            preview_comfort = float(comfort_override)
            for room in rooms:
                room["comfort_offset"] = preview_comfort

        price_tag = self.options.get("price_tag") or "energy_price"
        if not isinstance(price_tag, str) or not price_tag:
            price_tag = "energy_price"
        energy_price = self._coerce_number(self.tag_values.get(price_tag))
        if energy_price is None and price_tag != "energy_price":
            energy_price = self._coerce_number(self.tag_values.get("energy_price"))

        return build_app_forecast_payload(
            rooms=rooms,
            room_temperatures=self.room_temperatures,
            outdoor_temp=outdoor_temp,
            energy_price=energy_price,
            snapshot=snapshot,
            plot_forecast_hours=plot_forecast_hours,
            room_power_meta=self.control_engine.room_power_meta(outdoor_temp),
            room_capacity=self.control_engine.room_heating_capacity,
            room_cooling_capacity=self.control_engine.room_cooling_capacity,
            room_datasheet_bounds=self.control_engine.room_datasheet_bounds,
            outdoor_history=self._plot_outdoor_history(),
            control_trajectory=trajectory,
        )

    def start_preview_job(
        self,
        tuning_params: Mapping[str, Any] | None = None,
        plot_forecast_hours: float | None = None,
    ) -> dict[str, Any]:
        """Start the one preview job. Returns immediately.

        A second start while the job is running returns
        ``{"error": "preview_in_progress", "job_id", "status": "running"}``.
        """

        with self._preview_job_lock:
            current = self._preview_job
            if current is not None and current.get("status") == "running":
                return {
                    "error": "preview_in_progress",
                    "job_id": current["job_id"],
                    "status": "running",
                }
            job_id = uuid.uuid4().hex
            self._preview_job = {"job_id": job_id, "status": "running"}
        thread = threading.Thread(
            target=self._run_preview_job,
            args=(job_id, dict(tuning_params or {}), plot_forecast_hours),
            name="preview-job",
            daemon=True,
        )
        thread.start()
        return {"job_id": job_id, "status": "running"}

    def preview_job(self, job_id: str) -> dict[str, Any] | None:
        """Status of the current preview job, or None when the id is unknown."""

        with self._preview_job_lock:
            job = self._preview_job
            if job is None or job.get("job_id") != job_id:
                return None
            return self._public_preview_job(job)

    def _run_preview_job(
        self,
        job_id: str,
        tuning_params: Mapping[str, Any],
        plot_forecast_hours: float | None,
    ) -> None:
        try:
            result = self.preview_tuning_forecast(tuning_params, plot_forecast_hours)
        except Exception as exc:
            self._finish_preview_job(
                job_id,
                status="failed",
                error=f"{type(exc).__name__}: {exc}"[:300],
            )
            return
        if not isinstance(result, dict):
            self._finish_preview_job(job_id, status="failed", error="preview_failed")
            return
        error = result.get("error")
        if error:
            self._finish_preview_job(job_id, status="failed", error=str(error)[:300])
            return
        self._finish_preview_job(job_id, status="done", result=result)

    def _finish_preview_job(
        self,
        job_id: str,
        *,
        status: str,
        error: str | None = None,
        result: dict[str, Any] | None = None,
    ) -> None:
        with self._preview_job_lock:
            job = self._preview_job
            if job is None or job.get("job_id") != job_id:
                return
            finished: dict[str, Any] = {"job_id": job_id, "status": status}
            if status == "failed":
                finished["error"] = error or "preview_failed"
            elif status == "done":
                finished["result"] = result or {}
            self._preview_job = finished

    @staticmethod
    def _public_preview_job(job: Mapping[str, Any]) -> dict[str, Any]:
        status = str(job.get("status") or "running")
        public: dict[str, Any] = {"job_id": job.get("job_id"), "status": status}
        if status == "done":
            public["result"] = job.get("result") or {}
        elif status == "failed":
            public["error"] = str(job.get("error") or "preview_failed")
        return public

    def _attrs_for_disturbance(self, tag: str) -> dict[str, Any] | None:
        """Live tag attributes, or the last full forecast payload for that tag."""

        if not isinstance(tag, str) or not tag:
            return None
        live = self.tag_attributes.get(tag)
        if isinstance(live, dict) and live:
            return live
        cached = self._forecast_attr_cache.get(tag)
        if isinstance(cached, dict) and cached:
            return cached
        return live if isinstance(live, dict) else None

    def _mpc_disturbance_inputs(
        self,
        outdoor_temp: float | None,
        *,
        horizon: int | None = None,
        dt_s: float | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Build outdoor / solar / price series for the next control compute."""

        if horizon is None or dt_s is None:
            try:
                timing = self.control_engine._nmpc_timing(self.control_engine.config)
                default_horizon = int(timing.n_fast)
                default_dt = float(timing.dt_s)
            except Exception:
                default_horizon = int(self.options.get("horizon", const.DEFAULT_HORIZON))
                default_dt = float(
                    self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL)
                )
        use_horizon = int(horizon if horizon is not None else default_horizon)
        use_dt = float(dt_s if dt_s is not None else default_dt)
        weather_tag = self.options.get("weather_tag") or "weather_forecast"
        if not isinstance(weather_tag, str) or not weather_tag:
            weather_tag = "weather_forecast"
        price_tag = self.options.get("price_tag") or "energy_price"
        if not isinstance(price_tag, str) or not price_tag:
            price_tag = "energy_price"
        price_now = now if now is not None else datetime.now(timezone.utc)
        solar_tag = self.options.get("solar_radiation_tag")
        solar_value = None
        solar_attrs = None
        if isinstance(solar_tag, str) and solar_tag.strip():
            # Only a configured irradiance entity may drive GHI. A leftover
            # ``solar_radiation`` tag (SWD-271 cleared the Environment field)
            # must not zero or spike the cloud-scaled model.
            if self.tag_statuses.get(solar_tag) != "BAD":
                solar_value = self._coerce_number(self.tag_values.get(solar_tag))
                solar_attrs = self.tag_attributes.get(solar_tag)
        net = float(
            self.options.get(const.CONF_PRICE_NET_TARIFF, const.DEFAULT_PRICE_NET_TARIFF) or 0.0
        )
        surcharge = float(
            self.options.get(
                const.CONF_PRICE_SPOT_SURCHARGE, const.DEFAULT_PRICE_SPOT_SURCHARGE
            )
            or 0.0
        )
        return build_mpc_disturbance_inputs(
            outdoor_temp=outdoor_temp,
            weather_attrs=self._attrs_for_disturbance(weather_tag),
            price_value=self._planner_price_value(price_tag, price_now),
            price_attrs=self._planner_price_attrs(price_tag, price_now),
            solar_value=solar_value,
            solar_attrs=solar_attrs if solar_attrs else self._attrs_for_disturbance(
                solar_tag if isinstance(solar_tag, str) else ""
            ),
            horizon=use_horizon,
            dt_s=use_dt,
            now=now,
            price_adder=net + surcharge,
        )

    def datasets(self, room_slug: str | None = None) -> list[dict[str, Any]]:
        """Return persisted system-identification dataset metadata."""

        metas = self.dataset_store.list_meta(room_slug)
        return sysid_services.annotate_datasets_with_coverage(self, metas)

    def dataset(self, dataset_id: str) -> dict[str, Any] | None:
        """Return one persisted system-identification dataset when present."""

        return self.dataset_store.get(dataset_id)

    def experiments(self) -> list[dict[str, Any]]:
        """Return persisted experiments when configured, otherwise an empty list."""

        source = self.options.get("experiments", [])
        if not isinstance(source, list):
            return []
        return [dict(item) for item in source if isinstance(item, Mapping)]

    def state_snapshot(self) -> dict[str, Any]:
        """Return persisted runtime state plus current derived fields."""

        return {
            **dict(self.state),
            "tag_values": dict(self.tag_values),
            "tag_statuses": dict(self.tag_statuses),
            "room_temperatures": dict(self.room_temperatures),
            "actuator_outputs": dict(self.actuator_outputs),
            "control": self._control_status(),
            "mqtt_connected": self._mqtt_connected(),
            "mqtt_broker": self.mqtt_broker,
            "mqtt_source": self.options.get("mqtt_source") or "options",
            "mqtt_ssl": bool(self.options.get("mqtt_ssl", False)),
            "mqtt_username": self.options.get("mqtt_username") or "",
            "mqtt_last_error": self._mqtt_last_error(),
            "mqtt_discovery_error": self._mqtt_discovery_error_for_health(),
            "supervisor_token_present": bool(os.environ.get("SUPERVISOR_TOKEN")),
            "hass_states": self.hass_states(),
            "pe_job": sysid_services.pe_job_snapshot(self),
        }

    def _mqtt_discovery_error_for_health(self) -> str | None:
        """Supervisor discovery failure that still matters, or None.

        A failed ``/services/mqtt`` lookup at start-up is only a problem while
        the broker connection is down. With a live connection (stored or
        option credentials) the old failure is stale: Supervisor answers
        ``HTTP 400: Service not enabled`` for a moment while Core or Mosquitto
        restarts, the retry loop stops once connected, and nothing ever clears
        the process-wide error. ``system_health`` (the /api/health payload) must
        use this filter, not the raw error: a connected session never gets a
        reconnect event that would clear it, so the stale note would remain.
        """

        error = get_last_discovery_error()
        if error and self._mqtt_connected():
            return None
        return error

    @property
    def history_buffer(self) -> deque[dict[str, Any]]:
        """Identification observation ring restored from / persisted to JSONL."""

        return self._history_buffer

    def history(
        self,
        *,
        entity_ids: Iterable[str] | None = None,
        start_ts: float | None = None,
        end_ts: float | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Return entity history in HA ``history_during_period`` shape.

        Samples are kept in memory for Ingress plots and durably mirrored under
        ``<data_dir>/plot_history/`` so App updates do not clear room charts.
        """

        wanted = {eid for eid in (entity_ids or []) if isinstance(eid, str) and eid}
        start = float(start_ts) if start_ts is not None else None
        end = float(end_ts) if end_ts is not None else None
        result: dict[str, list[dict[str, Any]]] = {}
        with self._history_lock:
            items = list(self._history.items())
            snapshots = {
                entity_id: [dict(sample) for sample in samples]
                for entity_id, samples in items
            }
        for entity_id, samples in snapshots.items():
            if wanted and entity_id not in wanted:
                continue
            filtered: list[dict[str, Any]] = []
            for sample in samples:
                lu = float(sample["lu"])
                if start is not None and lu < start:
                    continue
                if end is not None and lu > end:
                    continue
                filtered.append({"s": sample["s"], "lu": lu})
            if filtered:
                result[entity_id] = filtered

        # SWD-284: backfill Price history from day-ahead attrs when the ring is
        # empty/sparse so the room plot shows historical Price immediately.
        if not wanted or _ELECTRICITY_PRICE_ENTITY in wanted:
            synthesized = self._synthesize_price_history(start_ts=start, end_ts=end)
            if synthesized:
                ring = result.get(_ELECTRICITY_PRICE_ENTITY, [])
                first_syn = float(synthesized[0]["lu"])
                last_syn = float(synthesized[-1]["lu"])
                before = [
                    sample
                    for sample in ring
                    if float(sample["lu"]) < first_syn - 1e-6
                ]
                after = [
                    sample
                    for sample in ring
                    if float(sample["lu"]) > last_syn + 1e-6
                ]
                result[_ELECTRICITY_PRICE_ENTITY] = before + synthesized + after
        return result

    def status(self) -> dict[str, Any]:
        """Expose a compact health/status snapshot for HTTP and MQTT."""

        health = self.system_health()
        return {
            "instance_id": self.instance_id,
            "mqtt_broker": self.mqtt_broker,
            "mqtt_port": self.options.get("mqtt_port", 1883),
            "mqtt_username": self.options.get("mqtt_username") or "",
            "mqtt_ssl": bool(self.options.get("mqtt_ssl", False)),
            "mqtt_source": self.options.get("mqtt_source") or "options",
            "mqtt_connected": self._mqtt_connected(),
            "mqtt_last_error": self._mqtt_last_error(),
            "mqtt_discovery_error": self._mqtt_discovery_error_for_health(),
            "supervisor_token_present": bool(os.environ.get("SUPERVISOR_TOKEN")),
            "bindings_count": len(self.bindings),
            "control": self._control_status(),
            "actuator_outputs": dict(self.actuator_outputs),
            "rooms": [
                {
                    "name": room.get("name"),
                    "temp_tags": self._room_temp_tags(room),
                    "temperature": self.room_temperatures.get(str(room.get("name"))),
                }
                for room in self._rooms()
                if room.get("name") is not None
            ],
            "started": self._started,
            "status": "ok",
            "quality": health["quality"],
            "issue_summary": health.get("issue_summary"),
            "system_health": health,
            "ts": time.time(),
        }

    def system_health(self) -> dict[str, Any]:
        """Compute overall SystemQuality and module breakdown for Ingress."""

        uptime_s = None
        if self._started and self._started_monotonic is not None:
            uptime_s = max(0.0, time.monotonic() - self._started_monotonic)
        update_interval = float(
            self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL)
        )
        self._refresh_configured_sensor_quality()
        configured = self._configured_sensor_tags()
        return evaluate_system_health(
            mqtt_connected=self._mqtt_connected(),
            mqtt_last_error=self._mqtt_last_error(),
            mqtt_discovery_error=self._mqtt_discovery_error_for_health(),
            api_reachable=True,
            tag_statuses={
                tag: status
                for tag, status in self.tag_statuses.items()
                if tag in configured
            },
            control_mode=self.control_engine.mode,
            fallback_reason=self.control_engine.fallback_reason,
            bindings_count=len(self.bindings),
            entity_catalog_count=len(self._ha_entity_catalog),
            started=self._started,
            uptime_s=uptime_s,
            last_control_duration_s=self._last_control_duration_s,
            last_control_ts=(
                self._last_control_ran_ts
                if self._last_control_ran_ts is not None
                else self._last_control_ts
            ),
            update_interval_s=update_interval,
        )

    def id_history_health(self, now_ts: float | None = None) -> dict[str, Any]:
        """Card-only ID history health (does not affect overall system_health)."""

        update_interval = float(
            self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL)
        )
        return evaluate_id_history_health(
            now_ts=float(now_ts if now_ts is not None else time.time()),
            update_interval_s=update_interval,
            buffer_last_ts=float(self._id_history_last_ts or 0.0),
            disk_last_ts=float(self._id_history_disk_last_ts or 0.0),
            append_failure_streak=int(self._id_history_append_failure_streak),
            last_append_ok=self._id_history_last_append_ok,
        )

    def _mqtt_connected(self) -> bool:
        mqtt_connected = getattr(self.bus, "connected", None)
        if callable(mqtt_connected):
            mqtt_connected = mqtt_connected()
        elif mqtt_connected is None:
            # In-memory bus is always "connected" for local/dev.
            mqtt_connected = True
        return bool(mqtt_connected)

    def _mqtt_last_error(self) -> str | None:
        last_error = getattr(self.bus, "last_error", None)
        if callable(last_error):
            last_error = last_error()
        if isinstance(last_error, str) and last_error.strip():
            return last_error
        return None

    def _control_status(self) -> dict[str, Any]:
        return {
            "mode": self.control_engine.mode,
            "fallback_reason": self.control_engine.fallback_reason,
            "last_run_ts": self._last_nmpc_ts,
            "last_nmpc_ts": self._last_nmpc_ts,
            "last_duration_s": self._last_control_duration_s,
            "last_nmpc_duration_s": self._last_nmpc_duration_s,
            "last_planner_duration_s": self._last_planner_duration_s(),
            "mpc_mode": self._mpc_mode(),
            "nmpc_computing": bool(self._nmpc_computing),
            "control_computing": bool(self._control_computing),
            "nmpc_result_ts": self._nmpc_result_ts,
            "last_control_ran_ts": self._last_control_ran_ts,
            "price_latch_ignored": int(self._price_latch.ignored),
            "price_latch_awaiting_valid": bool(self._price_latch.awaiting_valid),
            "price_latch_live_fallback": bool(self._price_latch.live_fallback),
            "climate_offset_hold_writes": int(self._climate_offset_hold_writes),
        }
    def _load_bindings(self) -> list[Binding]:
        source = self.options.get("bindings", self.state.get("bindings", []))
        if isinstance(source, Mapping):
            source = source.get("bindings", [])
        if not isinstance(source, Iterable) or isinstance(source, (str, bytes)):
            raise ValueError("bindings must be a list or {'bindings': list}")
        return [Binding.from_mapping(item) for item in source if isinstance(item, Mapping)]

    def _rooms(self) -> list[Mapping[str, Any]]:
        rooms = self.options.get("rooms", [])
        if not isinstance(rooms, list):
            return []
        return [room for room in rooms if isinstance(room, Mapping)]

    def _heat_sources(self) -> list[Mapping[str, Any]]:
        sources = self.options.get("heat_sources", [])
        if not isinstance(sources, list):
            return []
        return [source for source in sources if isinstance(source, Mapping)]

    def _room_temp_tags(self, room: Mapping[str, Any]) -> list[str]:
        tags = self._explicit_temp_tags(room)
        if tags:
            return tags
        # Resolve from configured HA entity IDs via the bindings map.
        entity_to_tag = {
            binding.entity_id: binding.tag
            for binding in self.bindings
            if binding.direction == "in"
        }
        return [
            entity_to_tag[entity_id]
            for entity_id in self._room_temp_sensor_entities(room)
            if entity_id in entity_to_tag
        ]

    @staticmethod
    def _explicit_temp_tags(room: Mapping[str, Any]) -> list[str]:
        temp_tags = room.get("temp_tags")
        if isinstance(temp_tags, list):
            tags = [tag for tag in temp_tags if isinstance(tag, str) and tag]
            if tags:
                return tags
        temp_tag = room.get("temp_tag")
        if isinstance(temp_tag, str) and temp_tag:
            return [temp_tag]
        return []

    @staticmethod
    def _room_temp_sensor_entities(room: Mapping[str, Any]) -> list[str]:
        sensors = HeatingRuntime._string_list(room.get("temp_sensors"))
        single = room.get("temp_sensor")
        if isinstance(single, str) and single.strip() and single.strip() not in sensors:
            sensors.insert(0, single.strip())
        return sensors

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        if not isinstance(value, list):
            return []
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]

    @staticmethod
    def _entity_tag(entity_id: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", entity_id.strip().lower()).strip("_")

    def _outdoor_temperature(self) -> float | None:
        """Return outdoor °C from the dedicated sensor, else weather fallback.

        Mirrors classic ``read_outdoor_temp``: prefer ``outdoor_temp_*``, then
        the weather entity's published temperature on ``weather_tag``.
        """

        tag = self.options.get("outdoor_temp_tag") or self.options.get("outdoor_tag")
        if not isinstance(tag, str) or not tag:
            outdoor_entity = self.options.get(const.CONF_OUTDOOR_TEMP_ENTITY)
            if isinstance(outdoor_entity, str) and outdoor_entity:
                for binding in self.bindings:
                    if binding.direction == "in" and binding.entity_id == outdoor_entity:
                        tag = binding.tag
                        break
        if isinstance(tag, str) and tag:
            outdoor = self._temperature_from_tag(tag)
            if outdoor is not None:
                return outdoor

        weather_tag = self.options.get("weather_tag")
        if isinstance(weather_tag, str) and weather_tag:
            outdoor = self._temperature_from_tag(weather_tag)
            if outdoor is not None:
                return outdoor
        weather_entity = self.options.get(const.CONF_WEATHER_ENTITY)
        if isinstance(weather_entity, str) and weather_entity:
            for binding in self.bindings:
                if binding.direction == "in" and binding.entity_id == weather_entity:
                    return self._temperature_from_tag(binding.tag)
        return None

    def _temperature_from_tag(self, tag: str) -> float | None:
        """Return °C from the tag value, else weather ``temperature`` attr."""

        outdoor = self._coerce_number(self.tag_values.get(tag))
        if outdoor is not None:
            return outdoor
        attrs = self.tag_attributes.get(tag)
        if not isinstance(attrs, Mapping):
            return None
        return self._coerce_number(attrs.get("temperature"))

    def _note_price_latch(self, decision: Any) -> None:
        if decision.event == PRICE_LATCH_AWAITING and decision.warn:
            _logger.warning(
                "Price update failed validation (%s). No day is latched, so the "
                "solver runs without an electricity price until a valid load arrives.",
                decision.reason,
            )
        elif decision.event == PRICE_LATCH_IGNORED and decision.warn:
            _logger.warning(
                "Price update failed validation (%s). Keeping the latched series "
                "(ignored %s).",
                decision.reason,
                self._price_latch.ignored,
            )

    def _sensor_price(self, price_tag: str) -> float | None:
        raw = self._coerce_number(self.tag_values.get(price_tag))
        if raw is None and price_tag != "energy_price":
            raw = self._coerce_number(self.tag_values.get("energy_price"))
        return raw

    def _planner_price_value(self, price_tag: str, now: datetime) -> float | None:
        """Latched quarter, live price only when that series does not cover now."""

        if not self._price_latch.eds:
            return self._sensor_price(price_tag)
        if self._price_latch.awaiting_valid:
            return None
        attrs = self._price_latch.compose(now)
        held = live_price_from_series(attrs, now)
        if held is not None:
            self._price_latch.live_fallback = False
            self._price_live_fallback_logged = False
            return held
        self._price_latch.live_fallback = True
        if not self._price_live_fallback_logged:
            _logger.warning(
                "Latched price series does not cover now; using the live price"
            )
            self._price_live_fallback_logged = True
        return self._sensor_price(price_tag)

    def _planner_price_attrs(self, price_tag: str, now: datetime) -> dict[str, Any] | None:
        if self._price_latch.eds and not self._price_latch.awaiting_valid:
            composed = self._price_latch.compose(now)
            return composed or None
        return self._attrs_for_disturbance(price_tag)

    def _price_tag(self) -> str:
        """Return the configured electricity price tag (defaults to energy_price)."""

        price_tag = self.options.get("price_tag") or "energy_price"
        if not isinstance(price_tag, str) or not price_tag:
            return "energy_price"
        return price_tag

    def _price_adder(self) -> float:
        """Net tariff + spot surcharge applied to raw spot for display / MPC."""

        net = float(
            self.options.get(const.CONF_PRICE_NET_TARIFF, const.DEFAULT_PRICE_NET_TARIFF)
            or 0.0
        )
        surcharge = float(
            self.options.get(
                const.CONF_PRICE_SPOT_SURCHARGE, const.DEFAULT_PRICE_SPOT_SURCHARGE
            )
            or 0.0
        )
        return net + surcharge

    def _electricity_price_value(self) -> float | None:
        """Current electricity price for the synthetic sensor / live chart extend.

        Prefers day-ahead series at ``now`` (with tariff adder) so Price matches
        the first Price Forecast step; falls back to the scalar tag value.
        """

        price_tag = self._price_tag()
        now = datetime.now(timezone.utc)
        raw = self._planner_price_value(price_tag, now)
        attrs = dict(self._planner_price_attrs(price_tag, now) or {})
        adder = self._price_adder()
        series = collect_price_series(attrs, now)
        if series:
            aligned = align_prices_to_horizon(
                series, now, 1, 900.0, adder, current_price=raw
            )
            if aligned:
                return float(aligned[0])
        if raw is None:
            return None
        # Match build_price_forecast scalar fallback (adder + non-negative clamp).
        return max(0.0, float(raw) + adder)

    def _electricity_price_state_attrs(self) -> dict[str, Any]:
        """Attributes for the synthetic electricity price sensor."""

        price_tag = self._price_tag()
        src = dict(self.tag_attributes.get(price_tag) or {})
        attrs: dict[str, Any] = {}
        unit = src.get("unit_of_measurement") or src.get("unit")
        if isinstance(unit, str) and unit:
            attrs["unit_of_measurement"] = unit
        attrs["price_tag"] = price_tag
        return attrs

    def _synthesize_price_history(
        self, *, start_ts: float | None, end_ts: float | None
    ) -> list[dict[str, Any]]:
        """Build stepped Price samples from day-ahead attrs for the plot window.

        Used when the history ring has never recorded ``electricity_price``
        (SWD-284) so historical Price appears immediately left of NOW.
        """

        price_tag = self._price_tag()
        attrs = dict(self.tag_attributes.get(price_tag) or {})
        now = datetime.now(timezone.utc)
        series = collect_price_series(attrs, now)
        if not series:
            return []

        adder = self._price_adder()
        now_ts = now.timestamp()
        end = now_ts if end_ts is None else min(float(end_ts), now_ts)
        start = float(start_ts) if start_ts is not None else end - 12 * 3600.0
        if end < start:
            return []

        # Collapse same-instant duplicates by priority, then prefer known
        # day-ahead (today/tomorrow) over Carnot forecast — matches MPC lookup.
        by_start: dict[float, tuple[Any, ...]] = {}
        for timed in series:
            key = timed[0].timestamp()
            prev = by_start.get(key)
            if prev is None or timed[2] > prev[2]:
                by_start[key] = timed
        collapsed = list(by_start.values())
        known = [timed for timed in collapsed if timed[3] in {"today", "tomorrow"}]
        sorted_series = sorted(known or collapsed, key=lambda timed: timed[0])
        samples: list[dict[str, Any]] = []

        # Zero-order hold at the window start so stepped charts fill from the left.
        active: float | None = None
        for start_dt, price, _priority, _source in sorted_series:
            if start_dt.timestamp() <= start:
                active = max(0.0, float(price) + adder)
            else:
                break
        if active is not None:
            samples.append({"s": str(round(active, 5)), "lu": float(start)})

        for start_dt, price, _priority, _source in sorted_series:
            ts = start_dt.timestamp()
            if ts <= start or ts > end:
                continue
            display = max(0.0, float(price) + adder)
            point = {"s": str(round(display, 5)), "lu": float(ts)}
            if samples and abs(float(samples[-1]["lu"]) - ts) < 1e-6:
                samples[-1] = point
            else:
                samples.append(point)
        return samples

    def _setpoints(self) -> dict[str, float]:
        setpoints: dict[str, float] = {}
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            setpoint_tag = room.get("setpoint_tag")
            value = (
                self._coerce_number(self.tag_values.get(setpoint_tag))
                if isinstance(setpoint_tag, str)
                else None
            )
            if value is None:
                value = self._coerce_number(room.get("setpoint"))
            if value is not None:
                setpoints[name] = value
        return setpoints

    def _schedule_now_local(self) -> datetime:
        """Wall-clock local time for schedule window matching."""

        return datetime.now().astimezone()

    def _resolve_effective_params(
        self, *, now_local: datetime | None = None
    ) -> dict[str, EffectiveControlParams]:
        """Resolve schedule-aware setpoint / comfort for every configured room."""

        now_local = now_local or self._schedule_now_local()
        schedules = self.schedules()
        base_setpoints = self._setpoints()
        default_global = float(
            self.options.get("comfort_offset", const.DEFAULT_COMFORT_OFFSET)
        )
        result: dict[str, EffectiveControlParams] = {}
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            slug = self._room_slug(name)
            base = base_setpoints.get(
                name, self._coerce_number(room.get("setpoint")) or const.DEFAULT_SETPOINT
            )
            room_offset = self._coerce_number(room.get("comfort_offset"))
            default_offset = (
                float(room_offset) if room_offset is not None else default_global
            )
            result[name] = resolve_room_effective_params(
                schedule_payload=schedules.get(slug),
                base_setpoint=float(base),
                measured_temp=self.room_temperatures.get(name),
                now=now_local,
                default_comfort_offset=default_offset,
            )
        return result

    def _build_control_trajectory(
        self,
        *,
        n_steps: int,
        dt_seconds: float,
        now_local: datetime | None = None,
        current_effective: Mapping[str, EffectiveControlParams] | None = None,
    ) -> ControlTrajectory:
        """Project schedule setpoints / comfort corridors over ``n_steps``."""

        now_local = now_local or self._schedule_now_local()
        effective = current_effective or self._resolve_effective_params(
            now_local=now_local
        )
        base_setpoints = self._setpoints()
        default_global = float(
            self.options.get("comfort_offset", const.DEFAULT_COMFORT_OFFSET)
        )
        default_offsets: dict[str, float] = {}
        room_enabled: dict[str, bool] = {}
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            room_offset = self._coerce_number(room.get("comfort_offset"))
            default_offsets[name] = (
                float(room_offset) if room_offset is not None else default_global
            )
            room_enabled[name] = self._room_enabled(room)
            base_setpoints.setdefault(
                name,
                float(self._coerce_number(room.get("setpoint")) or const.DEFAULT_SETPOINT),
            )
        return compute_control_trajectory(
            rooms=self._rooms(),
            schedules_by_slug=self.schedules(),
            room_slug_fn=self._room_slug,
            base_setpoints=base_setpoints,
            default_comfort_offsets=default_offsets,
            room_enabled=room_enabled,
            now_local=now_local,
            n_steps=n_steps,
            dt_seconds=dt_seconds,
            current_effective=effective,
        )

    def _mpc_horizon_grid(self) -> tuple[int, float]:
        """NMPC/linear sample count and ``dt`` for schedule trajectory alignment."""

        try:
            timing = self.control_engine._nmpc_timing(self.options)
            return int(timing.n_fast), float(timing.dt_s)
        except Exception:
            return (
                int(self.options.get("horizon", const.DEFAULT_HORIZON)),
                float(self._derived_update_interval()),
            )

    def _schedule_control_context(self) -> dict[str, Any]:
        """Build setpoints, comfort offsets, trajectory, and disabled sources."""

        now_local = self._schedule_now_local()
        now_utc = now_local.astimezone(timezone.utc)
        effective = self._resolve_effective_params(now_local=now_local)
        n_steps, dt = self._mpc_horizon_grid()
        # Sample 0 is now. The OCP penalises air at now+(k+1)·dt, so live
        # control needs one extra schedule sample, matching Tuning preview.
        trajectory = self._build_control_trajectory(
            n_steps=max(n_steps, 1) + 1,
            dt_seconds=dt,
            now_local=now_local,
            current_effective=effective,
        )
        setpoints = {
            name: float(params.setpoint) for name, params in effective.items()
        }
        comfort_offsets = {
            name: float(params.comfort_offset) for name, params in effective.items()
        }
        disabled_rooms: set[str] = set()
        for room in self._rooms():
            name = room.get("name")
            if isinstance(name, str) and name and not self._room_enabled(room):
                disabled_rooms.add(name)
        for name, params in effective.items():
            if schedule_off_zeros_live_actuation(
                trajectory.enabled_steps.get(name),
                currently_on=bool(params.enabled),
            ):
                disabled_rooms.add(name)
        disabled_sources: set[str] = set()
        for source in self.control_engine.heat_sources:
            if source.room in disabled_rooms:
                disabled_sources.add(source.name)
            elif self.is_window_override_active(source.room):
                disabled_sources.add(source.name)
        return {
            "now_local": now_local,
            "now_utc": now_utc,
            "effective": effective,
            "setpoints": setpoints,
            "comfort_offsets": comfort_offsets,
            "trajectory": trajectory,
            "disabled_sources": disabled_sources,
        }

    def _controller_tuning_payload(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """House penalties plus per-room overrides from the Tuning panel.

        A null room penalty is removed so that room inherits the house value.
        The legacy ``smoothing_weight`` key is renamed before it is stored.
        """

        data = normalize_rate_penalty_overrides(payload)
        room_weights = data.pop("room_controller_weights", None)
        if room_weights is not None:
            data["rooms"] = apply_room_controller_weights(self._rooms(), room_weights)
        return data

    async def _update_room_value(
        self, payload: Mapping[str, Any], field: str
    ) -> dict[str, Any]:
        room_name = str(payload.get("room_name") or "")
        if field not in payload:
            raise ValueError(f"{field} is required")
        value = float(payload[field])
        rooms = [dict(room) for room in self._rooms()]
        updated = False
        for room in rooms:
            if self._room_slug(str(room.get("name") or "")) == self._room_slug(room_name):
                room[field] = value
                updated = True
                break
        if not updated:
            raise ValueError(f"unknown room {room_name!r}")
        return await self.update_config({"rooms": rooms})

    async def _set_room_enabled(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        room_name = str(payload.get("room_name") or "")
        enabled = bool(payload.get("enabled"))
        rooms = [dict(room) for room in self._rooms()]
        updated = False
        for room in rooms:
            if self._room_slug(str(room.get("name") or "")) == self._room_slug(room_name):
                room["enabled"] = enabled
                updated = True
                break
        if not updated:
            raise ValueError(f"unknown room {room_name!r}")
        return await self.update_config({"rooms": rooms})

    async def _apply_climate_service(
        self, service: str, payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Map HA climate entity services onto room setpoint / enablement config.

        The Ingress panel climate cards historically call ``climate.set_temperature``
        / ``turn_on`` / ``turn_off``. After the App rewrite those were accepted as
        no-ops, so UI edits snapped back on the next state refresh (SWD-288).
        """

        entity_ids = self._climate_entity_ids(payload.get("entity_id"))
        if not entity_ids:
            raise ValueError("entity_id is required")

        config: dict[str, Any] | None = None
        for entity_id in entity_ids:
            room_name = self._climate_entity_room_name(entity_id)
            if service == "set_temperature":
                if "temperature" not in payload:
                    raise ValueError("temperature is required")
                config = await self._update_room_value(
                    {"room_name": room_name, "setpoint": payload["temperature"]},
                    "setpoint",
                )
            elif service == "turn_on":
                config = await self._set_room_enabled(
                    {"room_name": room_name, "enabled": True}
                )
            else:  # turn_off
                config = await self._set_room_enabled(
                    {"room_name": room_name, "enabled": False}
                )
        return {"config": config}

    @staticmethod
    def _climate_entity_ids(entity_id: Any) -> list[str]:
        if isinstance(entity_id, str) and entity_id:
            return [entity_id]
        if isinstance(entity_id, list):
            return [str(item) for item in entity_id if item]
        return []

    @classmethod
    def _climate_entity_room_name(cls, entity_id: str) -> str:
        prefix = "climate.heating_assistant_"
        if not entity_id.startswith(prefix):
            raise ValueError(f"unsupported climate entity {entity_id!r}")
        slug = entity_id[len(prefix) :]
        if not slug:
            raise ValueError(f"unsupported climate entity {entity_id!r}")
        return slug

    def _room_power(self, room_name: str) -> float:
        """Return commanded thermal power [W] for a room (not raw fraction)."""

        outdoor = self._outdoor_temperature()
        outdoor_f = float(outdoor) if outdoor is not None else 0.0
        sources_by_name = {src.name: src for src in self.control_engine.heat_sources}
        total = 0.0
        for source_cfg in self._heat_sources():
            if source_cfg.get("room") != room_name:
                continue
            tag = source_cfg.get("output_tag")
            if not isinstance(tag, str):
                continue
            fraction = self._coerce_number(self.actuator_outputs.get(tag))
            if fraction is None:
                continue
            name = source_cfg.get("name")
            source = sources_by_name.get(name) if isinstance(name, str) else None
            if source is None:
                continue
            total += self._source_display_power(source, float(fraction), outdoor_f)
        return total

    def _applied_solar_gains(self) -> dict[str, float]:
        """Return applied current-step solar gains [W] per room (SWD-297)."""

        disturbances = self._mpc_disturbance_inputs(self._outdoor_temperature())
        return self.control_engine.applied_solar_gains(
            now=datetime.now(timezone.utc),
            cloud_cover_now=disturbances.get("cloud_cover_now"),
            ghi_now=disturbances.get("ghi_now"),
        )

    @staticmethod
    def _source_display_power(
        source: HeatSource, fraction: float, outdoor_temp: float
    ) -> float:
        return float(source.configured_display_power(fraction, outdoor_temp))

    def _actuator_write_value(self, tag: str, fraction: float) -> Any:
        """Map an MPC fraction to the HA write payload for ``tag``."""

        binding = next(
            (b for b in self.bindings if b.tag == tag and b.direction == "out"),
            None,
        )
        if binding is None:
            return fraction
        domain = binding.entity_id.split(".", 1)[0]
        source_cfg = self._source_cfg_for_output_tag(tag)
        enabled = self._source_actuation_enabled(source_cfg)
        if domain == "number":
            return number_write_payload(fraction, enabled=enabled)
        if domain == "switch":
            return switch_write_payload(fraction, enabled=enabled)
        if domain == "climate":
            return self._climate_write_value(source_cfg, fraction, enabled=enabled)
        return fraction

    def _source_cfg_for_output_tag(self, tag: str) -> Mapping[str, Any] | None:
        for source in self._heat_sources():
            if source.get("output_tag") == tag:
                return source
        return None

    def _output_tag_is_watch_only(self, tag: str) -> bool:
        """True when this heat-source tag belongs to a watch-only room.

        Only a real boolean ``True`` counts. A missing flag publishes as today.
        """

        source = self._source_cfg_for_output_tag(tag)
        if source is None:
            return False
        room_name = source.get("room")
        if not isinstance(room_name, str) or not room_name:
            return False
        for room in self._rooms():
            if room.get("name") == room_name:
                return room.get(const.CONF_ROOM_WATCH_ONLY) is True
        return False

    def _is_heater_state_feedback_tag(self, tag: str) -> bool:
        for source in self._heat_sources():
            if source.get("state_tag") == tag:
                return True
        return False

    def _is_window_tag(self, tag: str) -> bool:
        return tag in self._window_tag_to_room

    def get_window_state(self, room_name: str) -> str:
        """Return the window override state for a room."""

        return window_ov.get_window_state(self._window_state, room_name)

    def is_window_override_active(self, room_name: str) -> bool:
        """Return True while heaters for ``room_name`` must stay off."""

        return window_ov.is_window_override_active(self._window_state, room_name)

    def _rebuild_window_maps(self) -> None:
        """Refresh room↔window-tag maps after config / wiring changes."""

        self._window_tags = window_ov.build_window_tag_map(self._rooms())
        self._window_tag_to_room = window_ov.build_tag_to_room(self._window_tags)
        # Drop state for rooms that no longer have sensors; keep others.
        known = set(self._window_tags)
        for room_name in list(self._window_state):
            if room_name not in known:
                self._window_state.pop(room_name, None)
                self._window_state_since.pop(room_name, None)
                self._cancel_window_timer(room_name)
        for room_name in known:
            self._window_state.setdefault(room_name, "closed")

    def _window_debounce_s(self) -> float:
        return float(
            self.options.get(
                "window_open_debounce", const.DEFAULT_WINDOW_OPEN_DEBOUNCE
            )
        )

    def _window_settle_s(self) -> float:
        return float(
            self.options.get(
                "window_open_close_settle", const.DEFAULT_WINDOW_OPEN_CLOSE_SETTLE
            )
        )

    def _window_q_inflation(self) -> float:
        return float(
            self.options.get(
                "window_open_q_inflation", const.DEFAULT_WINDOW_OPEN_Q_INFLATION
            )
        )

    def _cancel_window_timer(self, room_name: str) -> None:
        task = self._window_pending.pop(room_name, None)
        if task is not None and not task.done():
            task.cancel()

    def _cancel_all_window_timers(self) -> None:
        for room_name in list(self._window_pending):
            self._cancel_window_timer(room_name)

    def _schedule_window_timer(
        self, room_name: str, delay_s: float, coro_factory: Any
    ) -> None:
        """Schedule a one-shot debounce/settle callback for ``room_name``."""

        self._cancel_window_timer(room_name)

        async def _runner() -> None:
            try:
                await asyncio.sleep(max(0.0, float(delay_s)))
                await coro_factory()
            except asyncio.CancelledError:
                raise
            finally:
                current = self._window_pending.get(room_name)
                if current is asyncio.current_task():
                    self._window_pending.pop(room_name, None)

        self._window_pending[room_name] = asyncio.create_task(
            _runner(), name=f"window-override-{room_name}"
        )

    async def _on_window_tag_changed(
        self, tag: str, previous_value: Any, new_value: Any
    ) -> None:
        """Advance the window state machine from a contact tag edge."""

        room_name = self._window_tag_to_room.get(tag)
        if room_name is None:
            return
        new_open = window_ov.tag_is_open(new_value)
        old_open = window_ov.tag_is_open(previous_value)
        if new_open == old_open:
            return

        now_utc = window_ov.utcnow()
        tags = self._window_tags.get(room_name, [])
        any_open_now = window_ov.any_tag_open(self.tag_values, tags)
        current = self.get_window_state(room_name)

        if new_open:
            if current in ("open", "pending_open"):
                return
            if current == "pending_closed":
                self._cancel_window_timer(room_name)
                window_ov.set_window_state(
                    self._window_state, self._window_state_since, room_name, "open", now_utc
                )
                await self.push_window_override()
                return
            # closed → pending_open + debounce
            self._cancel_window_timer(room_name)
            window_ov.set_window_state(
                self._window_state,
                self._window_state_since,
                room_name,
                "pending_open",
                now_utc,
            )

            async def _advance_open(_rn: str = room_name) -> None:
                if self.get_window_state(_rn) != "pending_open":
                    return
                tags_in = self._window_tags.get(_rn, [])
                if window_ov.any_tag_open(self.tag_values, tags_in):
                    window_ov.set_window_state(
                        self._window_state,
                        self._window_state_since,
                        _rn,
                        "open",
                        window_ov.utcnow(),
                    )
                    _logger.info(
                        "Window debounce elapsed for %s — heater override active",
                        _rn,
                    )
                await self.push_window_override()

            self._schedule_window_timer(
                room_name, self._window_debounce_s(), _advance_open
            )
            return

        # Sensor closed
        if any_open_now:
            return
        if current == "pending_open":
            self._cancel_window_timer(room_name)
            window_ov.set_window_state(
                self._window_state,
                self._window_state_since,
                room_name,
                "closed",
                now_utc,
            )
            await self.push_window_override()
            return
        if current == "open":
            self._cancel_window_timer(room_name)
            window_ov.set_window_state(
                self._window_state,
                self._window_state_since,
                room_name,
                "pending_closed",
                now_utc,
            )

            async def _advance_closed(_rn: str = room_name) -> None:
                if self.get_window_state(_rn) != "pending_closed":
                    return
                tags_in = self._window_tags.get(_rn, [])
                if not window_ov.any_tag_open(self.tag_values, tags_in):
                    window_ov.set_window_state(
                        self._window_state,
                        self._window_state_since,
                        _rn,
                        "closed",
                        window_ov.utcnow(),
                    )
                    _logger.info(
                        "Window settle elapsed for %s — heater override cleared",
                        _rn,
                    )
                await self.push_window_override()

            self._schedule_window_timer(
                room_name, self._window_settle_s(), _advance_closed
            )

    async def push_window_override(self) -> None:
        """Clamp / restore actuators for window override without an MPC solve."""

        shadow = self.control_engine.mpc_actions_by_tag()
        source_tags = getattr(self.control_engine, "_source_output_tags", {}) or {}
        for source in self.control_engine.heat_sources:
            tag = source_tags.get(source.name, source.name)
            if self.is_window_override_active(source.room):
                self.actuator_outputs[tag] = 0.0
                continue
            # Resume closed rooms at the unconstrained MPC shadow when available.
            if tag in shadow:
                room_ok = True
                for room in self._rooms():
                    name = room.get("name")
                    if isinstance(name, str) and name == source.room:
                        room_ok = self._room_enabled(room)
                        break
                if room_ok and bool(self.options.get("system_enabled", False)):
                    self.actuator_outputs[tag] = float(shadow[tag])
        self._save_runtime_state()
        await self._best_effort_mqtt(self.publish_actuator_outputs(), "window override")

    def _clamp_window_override_actuators(self) -> None:
        """Force override rooms to 0 in the latest actuator map."""

        source_tags = getattr(self.control_engine, "_source_output_tags", {}) or {}
        for source in self.control_engine.heat_sources:
            if not self.is_window_override_active(source.room):
                continue
            tag = source_tags.get(source.name, source.name)
            self.actuator_outputs[tag] = 0.0

    def _apply_window_q_inflation(self) -> None:
        """Inflate EKF process noise for rooms under window override."""

        controller = getattr(self.control_engine, "_controller", None)
        if controller is None:
            return
        setter = getattr(controller, "set_room_process_noise_covariance_scales", None)
        if not callable(setter):
            return
        inflation = self._window_q_inflation()
        scales = {
            room_name: (
                inflation if self.is_window_override_active(room_name) else 1.0
            )
            for room_name in self.control_engine.model.room_names
        }
        setter(scales)
        window_setter = getattr(controller, "set_window_open", None)
        if callable(window_setter):
            flags = {
                room_name: self.is_window_override_active(room_name)
                for room_name in self.control_engine.model.room_names
            }
            window_setter(flags)

    def _source_actuation_enabled(self, source_cfg: Mapping[str, Any] | None) -> bool:
        if not bool(self.options.get("system_enabled", False)):
            return False
        if source_cfg is None:
            return True
        room_name = source_cfg.get("room")
        if not isinstance(room_name, str) or not room_name:
            return True
        if self.is_window_override_active(room_name):
            return False
        for room in self._rooms():
            name = room.get("name")
            if isinstance(name, str) and name == room_name:
                return self._room_enabled(room)
        return True

    def _climate_offset_hold_enabled(self) -> bool:
        raw = self.options.get(
            const.CONF_CLIMATE_OFFSET_HOLD, const.DEFAULT_CLIMATE_OFFSET_HOLD
        )
        if isinstance(raw, str):
            return raw.strip().lower() not in {"0", "false", "off", "no"}
        return bool(raw)

    def _sample_period_s(self) -> float:
        raw = self.options.get(
            const.CONF_NMPC_PERIOD,
            self.options.get(const.CONF_UPDATE_INTERVAL, const.DEFAULT_UPDATE_INTERVAL),
        )
        try:
            return max(1.0, float(raw))
        except (TypeError, ValueError):
            return float(const.DEFAULT_UPDATE_INTERVAL)

    def _controller_in_fallback(self) -> bool:
        if self.control_engine.fallback_reason:
            return True
        controller = getattr(self.control_engine, "_controller", None)
        return bool(getattr(controller, "_watchdog_tripped", False))

    def _remember_climate_command(self, tag: str, command: Any, now: float) -> None:
        """Store the planner offset a later hold is allowed to restore."""

        source_cfg = self._source_cfg_for_output_tag(tag)
        if source_cfg is None:
            return
        state_tag = source_cfg.get("state_tag")
        if not isinstance(state_tag, str):
            return
        if not isinstance(command, Mapping) or command.get("temperature") is None:
            self._climate_offset_holds.pop(tag, None)
            return
        attrs = coerce_climate_attrs(self.tag_attributes.get(state_tag))
        internal = self._coerce_number(attrs.get("current_temperature"))
        if internal is None:
            return
        source = self._heat_source_object(source_cfg)
        delta = getattr(source, "delta_sat", const.DEFAULT_DELTA_SAT) if source else const.DEFAULT_DELTA_SAT
        try:
            target = float(command["temperature"])
            gap = target - float(internal)
            # Heat pumps saturate at delta_sat. A pure offset or an idle
            # command can sit further from the sensor. The hold restores the
            # gap that was written and must not shrink it.
            limit = max(abs(float(delta)), abs(gap))
            offset = commanded_climate_offset(target, float(internal), limit)
        except (TypeError, ValueError):
            return
        zone = source_cfg.get("room")
        previous = self._climate_offset_holds.get(tag, {})
        self._climate_offset_holds[tag] = {
            "zone": zone if isinstance(zone, str) else tag,
            "state_tag": state_tag,
            "commanded_offset": offset,
            "command_ts": float(now),
            "last_internal": float(internal),
            "last_written_target": target,
            "last_hold_ts": previous.get("last_hold_ts"),
        }

    async def reapply_climate_setpoints(self, *, now: float, tag: str | None = None) -> int:
        """Restore climate offsets after an internal-temperature change.

        Returns how many hold writes were published. Does not step the
        estimator and does not solve. Each write is logged and counted on
        ``climate_offset_hold_writes``.
        """

        tags = [tag] if isinstance(tag, str) else [
            str(source.get("state_tag"))
            for source in self._heat_sources()
            if isinstance(source.get("state_tag"), str)
        ]
        written = 0
        for state_tag in tags:
            written += await self._reapply_one_climate_setpoint(state_tag, now)
        return written

    async def _reapply_one_climate_setpoint(self, state_tag: str, now: float) -> int:
        output_tag = None
        source_cfg = None
        for source in self._heat_sources():
            if source.get("state_tag") == state_tag:
                source_cfg = source
                output_tag = source.get("output_tag")
                break
        if not isinstance(output_tag, str) or source_cfg is None:
            return 0
        if self._output_tag_is_watch_only(output_tag):
            return 0
        if output_tag in self.step_tests.held_output_tags():
            return 0
        room_enabled = self._source_actuation_enabled(source_cfg)
        attrs = coerce_climate_attrs(self.tag_attributes.get(state_tag))
        internal = self._coerce_number(attrs.get("current_temperature"))
        decision = climate_offset_hold_decision(
            enabled_flag=self._climate_offset_hold_enabled(),
            system_enabled=bool(self.options.get("system_enabled", False)) and room_enabled,
            in_fallback=self._controller_in_fallback(),
            now=float(now),
            period_s=self._sample_period_s(),
            entity_state=self.tag_values.get(state_tag),
            entity_status=str(self.tag_statuses.get(state_tag, "GOOD")),
            internal_temp=internal,
            hold=self._climate_offset_holds.get(output_tag),
        )
        if not decision.write or decision.target is None or decision.offset is None:
            return 0
        if decision.internal_temp is None:
            return 0
        target = clamp_to_entity_limits(
            float(decision.target), attrs.get("min_temp"), attrs.get("max_temp")
        )
        offset = float(decision.offset)
        gap = target - float(decision.internal_temp)
        if offset >= 0.0 and gap > offset + 1e-9:
            return 0
        if offset < 0.0 and gap < offset - 1e-9:
            return 0
        await self.bus.publish(
            tag_out(self.instance_id, output_tag),
            MqttTagPayload(value={"temperature": target}, status="GOOD").encode(),
            qos=DEFAULT_QOS,
            retain=True,
        )
        record = dict(self._climate_offset_holds.get(output_tag) or {})
        record["last_internal"] = decision.internal_temp
        record["last_written_target"] = target
        record["last_hold_ts"] = float(now)
        self._climate_offset_holds[output_tag] = record
        self._climate_offset_hold_writes += 1
        _logger.info(
            "climate offset hold write t=%s zone=%s internal=%s offset=%s target=%s reason=%s",
            now,
            decision.zone,
            decision.internal_temp,
            decision.offset,
            decision.target,
            decision.reason,
        )
        return 1

    def _climate_write_value(
        self,
        source_cfg: Mapping[str, Any] | None,
        fraction: float,
        *,
        enabled: bool,
    ) -> dict[str, Any]:
        outdoor = self._outdoor_temperature()
        outdoor_f = float(outdoor) if outdoor is not None else 0.0
        source = self._heat_source_object(source_cfg)
        room_name = source_cfg.get("room") if source_cfg else None
        room_temp = (
            self.room_temperatures.get(room_name)
            if isinstance(room_name, str)
            else None
        )
        setpoints = self._setpoints()
        room_setpoint = setpoints.get(room_name) if isinstance(room_name, str) else None

        state_tag = source_cfg.get("state_tag") if source_cfg else None
        attrs = coerce_climate_attrs(
            self.tag_attributes.get(state_tag) if isinstance(state_tag, str) else None
        )
        internal_temp = self._coerce_number(attrs.get("current_temperature"))
        supported = attrs.get("hvac_modes")
        if not isinstance(supported, (list, tuple)):
            supported = None

        if source is None:
            # Config present but engine has not built the source yet — still
            # turn climate off when disabled; otherwise pass a simple offset.
            if not enabled:
                return {"hvac_mode": "off"}
            base = (
                internal_temp
                if internal_temp is not None
                else (float(room_temp) if room_temp is not None else 21.0)
            )
            return {
                "hvac_mode": "heat_cool" if fraction < 0.0 else "heat",
                "temperature": base + (3.0 * float(fraction)),
            }

        payload = climate_write_payload(
            source,
            fraction,
            enabled=enabled,
            internal_temp=internal_temp,
            outdoor_temp=outdoor_f,
            room_temp=float(room_temp) if room_temp is not None else None,
            room_setpoint=float(room_setpoint) if room_setpoint is not None else None,
            supported_modes=supported,
            min_temp=attrs.get("min_temp"),
            max_temp=attrs.get("max_temp"),
        )
        key = ""
        if source_cfg is not None:
            tag = source_cfg.get("output_tag") or source_cfg.get("name")
            key = str(tag) if tag else ""
        held = getattr(self, "_hvac_hold", None)
        if held is None:
            held = {}
            self._hvac_hold = held
        previous, since = held.get(key, (None, 0.0))
        now = getattr(self, "_active_tick_now", None)
        if now is None:
            now = self._clock()
        payload, mode, since = hold_hvac_mode(
            payload, previous_mode=previous, since=float(since), now=float(now)
        )
        if mode is not None:
            held[key] = (mode, since)
        return payload

    def _heat_source_object(
        self, source_cfg: Mapping[str, Any] | None
    ) -> HeatSource | None:
        if source_cfg is None:
            return None
        name = source_cfg.get("name")
        if not isinstance(name, str) or not name:
            return None
        for source in self.control_engine.heat_sources:
            if source.name == name:
                return source
        return None

    def _room_comfort_offsets(self) -> dict[str, float]:
        offsets: dict[str, float] = {}
        default = float(self.options.get("comfort_offset", const.DEFAULT_COMFORT_OFFSET))
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            value = self._coerce_number(room.get("comfort_offset"))
            offsets[self._room_slug(name)] = value if value is not None else default
        return offsets

    def _room_enabled_map(self) -> dict[str, bool]:
        enabled: dict[str, bool] = {}
        for room in self._rooms():
            name = room.get("name")
            if isinstance(name, str) and name:
                enabled[self._room_slug(name)] = self._room_enabled(room)
        return enabled

    @staticmethod
    def _room_enabled(room: Mapping[str, Any]) -> bool:
        return bool(room.get("enabled", True))

    @staticmethod
    def _room_slug(name: str) -> str:
        return room_slug(name)

    def _restore_estimated_parameters(self) -> None:
        """Re-apply persisted estimated params after ControlEngine rebuilds."""

        snapshot = estimated_params_snapshot(self.options)
        if not snapshot:
            return
        restore_estimated_parameters(
            self.control_engine.model,
            self.control_engine.heat_sources,
            snapshot,
        )

    def _live_room_thermal_attrs(self, room_name: str) -> dict[str, Any]:
        """Return live thermal-model attrs for the sysid form / filtered sensor."""

        rooms = getattr(getattr(self.control_engine, "model", None), "rooms", {}) or {}
        room = rooms.get(room_name)
        if room is None:
            return {}
        attrs: dict[str, Any] = {}
        for key in (
            "thermal_mass",
            "r_external",
            "internal_gain",
            "solar_scale",
            "c_air_fraction",
            "r_aw_fraction",
        ):
            value = getattr(room, key, None)
            if value is None:
                continue
            try:
                attrs[key] = float(value)
            except (TypeError, ValueError):
                continue
        return attrs

    @staticmethod
    def _normalise_schedule(value: Any) -> dict[str, Any]:
        if isinstance(value, list):
            return {"enabled": True, "periods": [dict(p) for p in value if isinstance(p, Mapping)]}
        if isinstance(value, Mapping):
            periods = value.get("periods", [])
            if not isinstance(periods, list):
                periods = []
            return {
                "enabled": bool(value.get("enabled", True)),
                "periods": [dict(p) for p in periods if isinstance(p, Mapping)],
            }
        return {"enabled": True, "periods": []}

    @staticmethod
    def _ha_state(
        entity_id: str,
        state: Any,
        attributes: Mapping[str, Any],
        now: str,
    ) -> dict[str, Any]:
        return {
            "entity_id": entity_id,
            "state": str(state),
            "attributes": dict(attributes),
            "last_changed": now,
            "last_updated": now,
            "context": {"id": "app-runtime", "parent_id": None, "user_id": None},
        }

    def _recompute_room_temperatures(self) -> None:
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            temp_tags = self._room_temp_tags(room)
            values = {tag: self._coerce_number(self.tag_values.get(tag)) for tag in temp_tags}
            statuses = {tag: self.tag_statuses.get(tag) for tag in temp_tags}
            self.room_temperatures[name] = average_numeric_tags(values, statuses)

    @staticmethod
    def _coerce_number(value: Any) -> float | None:
        if isinstance(value, bool) or value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return None
            try:
                return float(text)
            except ValueError:
                return None
        return None

    def _configured_sensor_tags(self) -> set[str]:
        """Return inbound tags named in this cycle's room and environment config."""

        tags: set[str] = set()
        for room in self._rooms():
            tags.update(self._room_temp_tags(room))
            tags.update(self._string_list(room.get("window_tags")))
        for key in (
            "outdoor_temp_tag",
            "weather_tag",
            "solar_radiation_tag",
            "price_tag",
        ):
            value = self.options.get(key)
            if isinstance(value, str) and value:
                tags.add(value)
        return tags

    def _inbound_tag_names(self) -> set[str]:
        """Return tags that represent live inbound HA telemetry."""

        return self._configured_sensor_tags()

    def _configured_tag_is_usable(self, tag: str) -> bool:
        """Return True when this cycle has a usable live value for the tag.

        Catalog overlay already copied usable HA states into ``tag_values``
        when they should win. Do not re-read the catalog here — a later live
        BAD must stay BAD even if the catalog snapshot is still a number.
        """

        value = self.tag_values.get(tag)
        if isinstance(value, bool):
            return True
        return self._usable_catalog_value(value) is not None

    def _refresh_configured_sensor_quality(self) -> None:
        """Rebuild tag quality from the current config and live values.

        Historical BAD rows for tags that are not configured this cycle are
        dropped. Configured tags with no usable value become BAD. Catalog
        overlay may mark a newer HA snapshot GOOD via update_tag. Do not
        promote a live MQTT BAD/UNCERTAIN just because a number is stored —
        averaging and health must keep skipping that sensor.
        """

        self._apply_catalog_to_inbound_tags()
        self._prune_unbound_tag_quality()
        for tag in self._configured_sensor_tags():
            if self._configured_tag_is_usable(tag):
                if self.tag_statuses.get(tag) not in {"BAD", "UNCERTAIN"}:
                    self.tag_statuses[tag] = "GOOD"
            else:
                self.tag_statuses[tag] = "BAD"
                # Do not invent a wall-clock timestamp for a missing value.
                # A synthetic now() would outrank a later catalog snapshot
                # whose HA timestamp is older than wall clock.

    def _prune_unbound_tag_quality(self) -> None:
        """Drop quality rows for tags that are not in the current config."""

        keep = self._configured_sensor_tags()
        self.tag_statuses = {
            tag: status for tag, status in self.tag_statuses.items() if tag in keep
        }
        self.tag_timestamps = {
            tag: ts for tag, ts in self.tag_timestamps.items() if tag in keep
        }

    def _catalog_item(self, entity_id: str) -> dict[str, str] | None:
        for item in self._ha_entity_catalog:
            if item.get("entity_id") == entity_id:
                return item
        return None

    def _inbound_entity_for_tag(self, tag: str) -> str | None:
        for binding in self.bindings:
            if binding.tag == tag and binding.direction == "in":
                return binding.entity_id
        return None

    @staticmethod
    def _usable_catalog_value(raw: Any) -> Any | None:
        if raw is None:
            return None
        text = str(raw).strip()
        if not text or text.lower() in {"unknown", "unavailable", "none"}:
            return None
        lower = text.lower()
        if lower == "on":
            return True
        if lower == "off":
            return False
        try:
            return float(text)
        except ValueError:
            return None

    def _is_stale_unavailable_payload(
        self,
        tag: str,
        payload: MqttTagPayload,
        *,
        retain: bool,
    ) -> bool:
        """Return True for bind-time BAD that the catalog already superseded.

        Live (non-retained) ``BAD`` without a timestamp still applies. Retained
        null-``ts`` payloads and ``entity_unavailable`` stamps at or before the
        catalog snapshot are ignored when that catalog row is usable.
        """

        if payload.status != "BAD":
            return False
        if payload.reason not in (None, "entity_unavailable"):
            return False
        catalog_ts = self._ha_entity_catalog_ts
        if catalog_ts is None:
            return False
        entity_id = self._inbound_entity_for_tag(tag)
        if entity_id is None:
            return False
        item = self._catalog_item(entity_id)
        if item is None or self._usable_catalog_value(item.get("state")) is None:
            return False
        if payload.ts is None:
            return bool(retain)
        return float(payload.ts) <= float(catalog_ts)

    def _apply_catalog_to_inbound_tags(self) -> None:
        """Adopt usable catalog states when they are newer than stored tag quality."""

        catalog_ts = self._ha_entity_catalog_ts
        if catalog_ts is None or not self._ha_entity_catalog:
            return
        for binding in self.bindings:
            if binding.direction != "in":
                continue
            item = self._catalog_item(binding.entity_id)
            if item is None:
                continue
            value = self._usable_catalog_value(item.get("state"))
            if value is None:
                continue
            tag_ts = self.tag_timestamps.get(binding.tag)
            if tag_ts is not None and tag_ts > catalog_ts:
                continue
            status = self.tag_statuses.get(binding.tag)
            if status == "GOOD" and tag_ts is not None and tag_ts >= catalog_ts:
                continue
            # Catalog rows are scalars only. Re-attach stored forecast attrs so
            # a newer picker snapshot does not wipe weather/price series
            # (MQTT scalar-only still clears via update_tag).
            self.update_tag(
                binding.tag,
                MqttTagPayload(
                    value=value,
                    status="GOOD",
                    ts=catalog_ts,
                    attributes=self.tag_attributes.get(binding.tag),
                ),
            )

    def _save_runtime_state(self) -> None:
        with self._state_lock:
            self._write_runtime_state_locked()

    def _write_runtime_state_locked(self) -> None:
        self.state["bindings"] = self.binding_dicts()
        self.state["tag_values"] = dict(self.tag_values)
        self._prune_unbound_tag_quality()
        self.state["tag_statuses"] = dict(self.tag_statuses)
        self.state["tag_timestamps"] = dict(self.tag_timestamps)
        self.state["tag_attributes"] = {
            key: dict(value) for key, value in self.tag_attributes.items()
        }
        self.state["room_temperatures"] = dict(self.room_temperatures)
        self.state["actuator_outputs"] = dict(self.actuator_outputs)
        self.state["last_control_ts"] = self._last_control_ts
        self.state["last_nmpc_ts"] = self._last_nmpc_ts
        self.state["last_control_ran_ts"] = self._last_control_ran_ts
        self.state["ekf_last_t"] = self._ekf_last_t
        self.state["last_nmpc_attempt_ts"] = self._last_nmpc_attempt_ts
        self.state["last_nmpc_slow_slot"] = self._last_nmpc_slow_slot
        self.state["last_control_duration_s"] = self._last_control_duration_s
        self.state["last_nmpc_duration_s"] = self._last_nmpc_duration_s
        self.state["energy_total_wh"] = dict(self._energy_total_wh)
        self.state["energy_last_ts"] = self._energy_last_ts
        self.state["config"] = dict(self.options)
        self.state[const.STATE_SOLAR_GAIN_FILT] = (
            self.control_engine.solar_gain_filter_state()
        )
        self.state[const.STATE_SOLAR_FORECAST] = (
            self.control_engine.solar_forecast_cache()
        )
        self.state[PRICE_LATCH_STATE_KEY] = self._price_latch.to_dict()
        save_state(self.data_dir, self.state)

    def _accumulate_energy(self, now: float) -> None:
        """Integrate room heating power into cumulative energy totals."""

        previous = self._energy_last_ts
        self._energy_last_ts = now
        if previous is None or now <= previous:
            return
        # Cap gaps so a stalled loop / clock jump cannot invent kWh.
        max_dt_s = max(
            2.0 * float(self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL)),
            60.0,
        )
        dt_s = min(now - previous, max_dt_s)
        dt_h = dt_s / 3600.0
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            slug = self._room_slug(name)
            power_w = self._room_power(name)
            self._energy_total_wh[slug] = float(self._energy_total_wh.get(slug, 0.0)) + (
                power_w * dt_h
            )

    def _mean_tracking_error(self) -> float | None:
        errors: list[float] = []
        setpoints = self._setpoints()
        for room in self._rooms():
            name = room.get("name")
            if not isinstance(name, str) or not name:
                continue
            temperature = self.room_temperatures.get(name)
            if temperature is None:
                continue
            setpoint = setpoints.get(name)
            if setpoint is None:
                continue
            errors.append(abs(float(temperature) - float(setpoint)))
        if not errors:
            return None
        return sum(errors) / len(errors)

async def publish_tag_in(
    runtime: HeatingRuntime,
    tag: str,
    value: Any,
    *,
    status: str = "GOOD",
    reason: str | None = None,
    ts: float | None = None,
    retain: bool = False,
) -> None:
    """Test helper that publishes a tag/in payload through the runtime bus."""

    await runtime.bus.publish(
        tag_in(runtime.instance_id, tag),
        MqttTagPayload(value=value, status=status, reason=reason, ts=ts).encode(),
        qos=DEFAULT_QOS,
        retain=retain,
    )
