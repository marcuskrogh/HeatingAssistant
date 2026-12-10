"""Connect step tests to the App runtime.

The runtime builds samples from MQTT tags, publishes climate setpoints, and
keeps normal heater commands off the wire while a test is in its window.
Timing is a thread that wakes at the next wall-clock boundary. It does not
sleep for the length of a block.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from heatingassistant.app.runtime_const import _logger
from heatingassistant.app.step_test import (
    ActuatorBinding,
    Effect,
    Sample,
    StepTestController,
    parse_step_test,
    to_watts,
)
from heatingassistant.engine import const
from heatingassistant.engine.naming import room_slug
from heatingassistant.mqtt.topics import (
    DEFAULT_QOS,
    MqttTagPayload,
    step_test_cmd,
    step_test_status,
    tag_out,
)
from heatingassistant.persistence import save_config

_METER_KEY = "step_test_meter_entities"


class StepTestMixin:
    """Step-test services, files, and the wall-clock worker."""

    def _init_step_tests(self) -> None:
        self.step_tests = StepTestController(self.data_dir, _ha_config_dir())
        self._step_test_stop = threading.Event()
        self._step_test_wake = threading.Event()
        self._step_test_thread: threading.Thread | None = None
        self._step_test_reply: dict[str, Any] | None = None

    def _start_step_test_worker(self) -> None:
        if self._step_test_thread is not None and self._step_test_thread.is_alive():
            return
        self._step_test_stop.clear()
        self._step_test_thread = threading.Thread(
            target=self._step_test_loop,
            name="heatingassistant-step-test",
            daemon=True,
        )
        self._step_test_thread.start()

    def _stop_step_test_worker(self) -> None:
        self._step_test_stop.set()
        self._step_test_wake.set()
        thread = self._step_test_thread
        if thread is not None:
            thread.join(timeout=2)
            self._step_test_thread = None

    def _step_test_loop(self) -> None:
        while not self._step_test_stop.is_set():
            if self.step_tests.has_pending():
                try:
                    asyncio.run(self._step_test_tick())
                except Exception:
                    _logger.exception("Step test tick failed")
            delay = self.step_tests.next_delay_s(datetime.now(timezone.utc))
            if self._step_test_wake.wait(timeout=delay):
                self._step_test_wake.clear()

    def _wake_step_test(self) -> None:
        self._step_test_wake.set()

    async def _handle_step_test_command(
        self,
        topic: str,
        payload: str | bytes,
        qos: int,
        retain: bool,
    ) -> None:
        del topic, qos, retain
        text = payload.decode() if isinstance(payload, (bytes, bytearray)) else payload
        try:
            data = json.loads(text or "{}")
        except json.JSONDecodeError:
            _logger.warning("Ignoring step-test command that is not JSON")
            return
        if not isinstance(data, dict):
            return
        await self._run_step_test_command(data)

    async def _run_step_test_command(self, data: dict[str, Any]) -> dict[str, Any]:
        request_id = data.get("request_id")
        action = str(data.get("action") or "start").strip().lower()
        try:
            if action == "start":
                result = await self._start_step_test(data)
            elif action == "stop":
                result = await self._stop_step_test(data)
            elif action == "export":
                result = self._export_step_test(data)
            elif action == "status":
                result = {"ok": True, **self.step_tests.status(datetime.now(timezone.utc))}
            else:
                raise ValueError(f"unknown step-test action {action!r}")
        except (ValueError, KeyError, OSError) as exc:
            result = {"ok": False, "error": str(exc)}
        if isinstance(request_id, str) and request_id:
            result = {**result, "request_id": request_id}
        self._step_test_reply = result
        self._start_step_test_worker()
        await self._publish_step_test_status()
        self._wake_step_test()
        return result

    async def _start_step_test(self, data: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        spec = parse_step_test(
            data,
            now=now,
            log_interval_s=self._step_test_log_interval_s(),
        )
        room = self._canonical_room_name(spec.room)
        if room is None:
            raise ValueError(f"no room named {spec.room!r} is configured")
        if room != spec.room:
            spec = parse_step_test(
                {**data, "room": room},
                now=now,
                log_interval_s=spec.log_interval_s,
            )
        power = _text(data.get("power_entity"))
        energy = _text(data.get("energy_entity")) or _text(
            self.options.get("heat_pump_energy_entity")
        ) or const.HEAT_PUMP_ENERGY_ENTITY
        await self._ensure_step_test_meters([item for item in (power, energy) if item])
        binding = self._step_test_binding(room, power_entity=power or None, energy_entity=energy)
        replaced = self.step_tests.start(spec, binding, now)
        await self._apply_step_test_effects(replaced)
        await self._step_test_tick(now)
        status = self._room_step_status(room, now)
        _logger.info(
            "Step test for %s is %s. Data file: %s",
            room,
            status.get("state"),
            status.get("csv_path"),
        )
        return {"ok": True, **status}

    async def _stop_step_test(self, data: dict[str, Any]) -> dict[str, Any]:
        room_raw = _text(data.get("room"))
        if not room_raw:
            raise ValueError("room is required")
        room = self._canonical_room_name(room_raw)
        if room is None:
            raise ValueError(f"no room named {room_raw!r} is configured")
        now = datetime.now(timezone.utc)
        effects = self.step_tests.stop(room, now)
        await self._apply_step_test_effects(effects)
        status = self._room_step_status(room, now)
        return {"ok": True, **status}

    def _export_step_test(self, data: dict[str, Any]) -> dict[str, Any]:
        room_raw = _text(data.get("room"))
        if not room_raw:
            raise ValueError("room is required")
        room = self._canonical_room_name(room_raw) or room_raw
        test = self.step_tests.get(room)
        if test is None:
            raise ValueError(f"no step test is stored for {room_raw}")
        now = datetime.now(timezone.utc)
        return {"ok": True, **test.status(now)}

    async def _step_test_tick(self, now: datetime | None = None) -> None:
        stamp = now or datetime.now(timezone.utc)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        samples = {
            test.engine.spec.room: self._step_test_sample(test)
            for test in self.step_tests.open_tests()
        }
        effects = self.step_tests.advance(stamp, samples)
        await self._apply_step_test_effects(effects)
        await self._publish_step_test_status()

    async def _apply_step_test_effects(self, effects: list[Effect]) -> None:
        restore = False
        for effect in effects:
            if effect.kind == "write" and effect.output_tag and effect.temperature is not None:
                await self._publish_step_test_setpoint(
                    effect.output_tag,
                    effect.temperature,
                    effect.hvac_mode or "heat",
                )
            elif effect.kind == "republish_plan":
                restore = True
        if restore:
            await self._best_effort_mqtt(
                self.publish_actuator_outputs(),
                "step test restore",
            )

    async def _publish_step_test_setpoint(
        self, tag: str, temperature: float, hvac_mode: str
    ) -> None:
        payload = MqttTagPayload(
            value={"hvac_mode": hvac_mode, "temperature": float(temperature)},
            status="GOOD",
        )
        # Hold the step-test lock across the publish so a normal control
        # cycle cannot replace the retained command in between.
        with self.step_tests.lock:
            await self.bus.publish(
                tag_out(self.instance_id, tag),
                payload.encode(),
                qos=DEFAULT_QOS,
                retain=True,
            )

    async def _publish_step_test_status(self) -> None:
        body = self.step_tests.status(datetime.now(timezone.utc))
        if self._step_test_reply is not None:
            body = {**body, "reply": self._step_test_reply}
        if not body.get("rooms") and "reply" not in body:
            return
        try:
            await self.bus.publish(
                step_test_status(self.instance_id),
                json.dumps(body, sort_keys=True),
                qos=DEFAULT_QOS,
                retain=True,
            )
        except Exception:
            _logger.exception("Failed to publish step-test status")

    def _step_test_sample(self, test: Any) -> Sample:
        binding: ActuatorBinding = test.binding
        status = self.tag_statuses.get(binding.state_tag) if binding.state_tag else None
        available = status == "GOOD"
        attrs = {}
        if binding.state_tag and isinstance(self.tag_attributes.get(binding.state_tag), dict):
            attrs = self.tag_attributes[binding.state_tag]
        unit = _finite(attrs.get("current_temperature")) if available else None
        mode = self.tag_values.get(binding.state_tag) if available else None
        if not isinstance(mode, str):
            mode = None
        sensors: dict[str, float | None] = {}
        room = self._room_mapping(binding.room)
        fused = None
        if room is not None:
            fused = _finite(self.room_temperatures.get(binding.room))
            for tag in self._room_temp_tags(room):
                if self.tag_statuses.get(tag) == "BAD":
                    sensors[tag] = None
                else:
                    sensors[tag] = _finite(self.tag_values.get(tag))
        power, power_unit = self._reading_for_entity(binding.power_entity)
        energy, _energy_unit = self._reading_for_entity(binding.energy_entity)
        watts, watts_unit = _power_sample(power, power_unit)
        return Sample(
            actuator_available=available,
            unit_temperature_c=unit,
            current_hvac_mode=mode,
            actuator_min_c=_finite(attrs.get("min_temp")) if available else None,
            actuator_max_c=_finite(attrs.get("max_temp")) if available else None,
            room_temperature_c=fused,
            room_sensors_c=sensors,
            outdoor_c=self._outdoor_temperature(),
            power_w=watts,
            power_unit=watts_unit,
            energy_kwh=energy,
        )

    def _reading_for_entity(self, entity_id: str | None) -> tuple[float | None, str | None]:
        if not entity_id:
            return None, None
        for binding in self.bindings:
            if binding.direction == "in" and binding.entity_id == entity_id:
                if self.tag_statuses.get(binding.tag) == "BAD":
                    return None, None
                attrs = self.tag_attributes.get(binding.tag) or {}
                unit = attrs.get("unit_of_measurement") if isinstance(attrs, dict) else None
                return _finite(self.tag_values.get(binding.tag)), unit if isinstance(unit, str) else None
        return None, None

    def _canonical_room_name(self, name: str) -> str | None:
        slug = room_slug(name)
        for room in self._rooms():
            room_name = room.get("name")
            if isinstance(room_name, str) and (room_name == name or room_slug(room_name) == slug):
                return room_name
        return None

    def _room_mapping(self, name: str) -> dict[str, Any] | None:
        for room in self._rooms():
            if room.get("name") == name:
                return dict(room)
        return None

    def _step_test_binding(
        self,
        room_name: str,
        *,
        power_entity: str | None,
        energy_entity: str | None,
    ) -> ActuatorBinding:
        tags: list[str] = []
        heater = ""
        state_tag = None
        configured = None
        for source in self._heat_sources():
            room = source.get("room")
            if not isinstance(room, str):
                continue
            if room != room_name and room_slug(room) != room_slug(room_name):
                continue
            entity = source.get("heater_entity")
            tag = source.get("output_tag")
            if not isinstance(entity, str) or not entity.startswith("climate."):
                continue
            if not isinstance(tag, str) or not tag:
                continue
            tags.append(tag)
            if not heater:
                heater = entity
                state = source.get("state_tag")
                state_tag = state if isinstance(state, str) and state else None
                mode = source.get("hvac_mode")
                configured = mode if isinstance(mode, str) and mode else None
        if not tags or not heater:
            raise ValueError(f"no climate heater is configured for {room_name}")
        room = self._room_mapping(room_name) or {}
        sensors = tuple(self._room_temp_sensor_entities(room))
        return ActuatorBinding(
            room=room_name,
            output_tag=tags[0],
            output_tags=tuple(tags),
            heater_entity=heater,
            state_tag=state_tag,
            configured_hvac_mode=configured,
            temp_sensor_entities=sensors,
            power_entity=power_entity,
            energy_entity=energy_entity,
        )

    async def _ensure_step_test_meters(self, entities: list[str]) -> None:
        clean = [item.strip() for item in entities if isinstance(item, str) and item.strip()]
        current = [
            item
            for item in (self.options.get(_METER_KEY) or [])
            if isinstance(item, str) and item.strip()
        ]
        merged = list(dict.fromkeys([*current, *clean]))
        if merged == current:
            return
        self.options[_METER_KEY] = merged
        self._apply_entity_wiring()
        self.bindings = self._load_bindings()
        save_config(self.data_dir, self.options)
        await self._best_effort_mqtt(self.publish_bindings(), "step test meter bindings")

    def _step_test_log_interval_s(self) -> float:
        try:
            interval = float(self.options.get("update_interval", const.DEFAULT_UPDATE_INTERVAL))
        except (TypeError, ValueError):
            interval = float(const.DEFAULT_UPDATE_INTERVAL)
        return max(30.0, interval)

    def _room_step_status(self, room: str, now: datetime) -> dict[str, Any]:
        test = self.step_tests.get(room)
        if test is None:
            return {"room": room, "state": "idle"}
        return test.status(now)

    def _rooms_for_forecast(self) -> list[Any]:
        held = {room_slug(name) for name in self.step_tests.held_rooms()}
        if not held:
            return self._rooms()
        rooms = []
        for room in self._rooms():
            name = room.get("name")
            if isinstance(name, str) and room_slug(name) in held:
                copied = dict(room)
                copied[const.CONF_ROOM_WATCH_ONLY] = True
                rooms.append(copied)
            else:
                rooms.append(room)
        return rooms

    def _step_test_owns_output(self, tag: str) -> bool:
        return tag in self.step_tests.held_output_tags()


def _ha_config_dir() -> Path | None:
    raw = os.environ.get("HEATINGASSISTANT_HA_CONFIG", "/homeassistant")
    path = Path(raw)
    try:
        if path.is_dir() and os.access(path, os.W_OK):
            return path
    except OSError:
        return None
    return None


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def _power_sample(value: float | None, unit: str | None) -> tuple[float | None, str | None]:
    if value is None:
        return None, None
    text = (unit or "").strip().lower().replace(" ", "")
    if text in {"", "w", "watt", "watts"}:
        return value, "W"
    if text in {"kw", "kilowatt", "kilowatts"}:
        return to_watts(value, unit), "W"
    return value, unit
