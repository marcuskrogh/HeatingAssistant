"""Wall-clock heating step tests.

A step test replaces published heater commands for one room with an ordered
list of setpoint blocks. An offset is measured once from the heater's own
room-temperature reading and that same target is written again on a fixed
interval. Blocks follow wall-clock time: a gap while the heater is
unavailable does not stretch the schedule.

The engine below is pure. It does not sleep, and it does not import Home
Assistant. ``StepTestController`` turns decisions into files and write
effects. The App runtime applies those effects.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import csv
import json
import logging
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from heatingassistant.engine.naming import room_slug
from heatingassistant.persistence import load_json, save_json

_LOGGER = logging.getLogger(__name__)

STATE_SCHEDULED = "scheduled"
STATE_RUNNING = "running"
STATE_PAUSED = "paused"
STATE_FINISHED = "finished"
STATE_ABORTED = "aborted"
_ACTIVE = frozenset({STATE_RUNNING, STATE_PAUSED})
_TERMINAL = frozenset({STATE_FINISHED, STATE_ABORTED})

DEFAULT_REAPPLY_S = 300.0
DEFAULT_UNAVAILABLE_LIMIT_S = 1800.0
DEFAULT_MIN_TEMP_C = 17.0
DEFAULT_MAX_TEMP_C = 26.0
DEFAULT_LOG_INTERVAL_S = 900.0
_HOLD_MODES = frozenset({"heat", "cool", "heat_cool", "auto", "dry"})
_STATE_FILENAME = "step_tests.json"

CSV_COLUMNS = (
    "timestamp",
    "state",
    "event",
    "block_index",
    "block_count",
    "block_offset_k",
    "block_setpoint_c",
    "commanded_setpoint_c",
    "commanded_offset_k",
    "baseline_c",
    "unit_temperature_c",
    "room_temperature_c",
    "room_sensors_json",
    "outdoor_temperature_c",
    "electrical_power_w",
    "electrical_power_unit",
    "energy_kwh",
    "actuator_available",
    "abort_reason",
)


def round_tenth(value: float) -> float:
    """Round a temperature to 0.1 °C, half away from zero."""

    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def to_watts(value: float | None, unit: str | None) -> float | None:
    """Convert a power reading to watts. Unknown units are left unchanged."""

    if value is None:
        return None
    text = (unit or "").strip().lower().replace(" ", "")
    if text in {"kw", "kilowatt", "kilowatts"}:
        return float(value) * 1000.0
    return float(value)


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("timestamp must include a timezone")
    return value


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return _aware(value).isoformat()


def _parse_iso(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(
            "time must be an ISO-8601 timestamp with a timezone offset, "
            "for example 2026-12-07T21:00:00+01:00"
        ) from exc
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise ValueError(
            "time must include a timezone offset, for example "
            "2026-12-07T21:00:00+01:00"
        )
    return parsed


def parse_duration(value: Any) -> float:
    """Return seconds from a number, ``HH:MM:SS``, or a short form such as ``90m``."""

    if isinstance(value, bool) or value is None:
        raise ValueError("duration is required")
    if isinstance(value, (int, float)):
        seconds = float(value)
    elif isinstance(value, str):
        text = value.strip().lower()
        if not text:
            raise ValueError("duration is required")
        if ":" in text:
            parts = text.split(":")
            if len(parts) == 3:
                hours, minutes, secs = parts
                seconds = int(hours) * 3600 + int(minutes) * 60 + float(secs)
            elif len(parts) == 2:
                hours, minutes = parts
                seconds = int(hours) * 3600 + float(minutes) * 60
            else:
                raise ValueError(f"duration {value!r} is not HH:MM:SS")
        elif text.startswith("pt"):
            seconds = _parse_iso_duration(text)
        else:
            match = re.fullmatch(
                r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m)?(?:(\d+(?:\.\d+)?)s)?",
                text,
            )
            if match is None or match.group(0) == "":
                seconds = float(text)
            else:
                hours = float(match.group(1) or 0)
                minutes = float(match.group(2) or 0)
                secs = float(match.group(3) or 0)
                if hours == 0 and minutes == 0 and secs == 0 and not any(match.groups()):
                    seconds = float(text)
                else:
                    seconds = hours * 3600 + minutes * 60 + secs
    else:
        raise ValueError("duration must be seconds or a text duration")
    if seconds <= 0 or seconds != seconds:
        raise ValueError("duration must be a positive number of seconds")
    return seconds


def _parse_iso_duration(text: str) -> float:
    match = re.fullmatch(
        r"pt(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m)?(?:(\d+(?:\.\d+)?)s)?",
        text,
    )
    if match is None or match.group(0) == "pt":
        raise ValueError(f"duration {text!r} is not an ISO-8601 duration")
    hours = float(match.group(1) or 0)
    minutes = float(match.group(2) or 0)
    secs = float(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + secs


def _optional_float(value: Any, name: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if number != number:
        raise ValueError(f"{name} must be a number")
    return number


@dataclass(frozen=True)
class Block:
    """One slice of a step test.

    Exactly one of ``offset_k`` or ``setpoint_c`` is set. ``offset_k`` is
    kelvin relative to the heater reading locked at the start of the test.
    """

    duration_s: float
    offset_k: float | None = None
    setpoint_c: float | None = None

    def __post_init__(self) -> None:
        if self.duration_s <= 0:
            raise ValueError("block duration must be positive")
        has_offset = self.offset_k is not None
        has_setpoint = self.setpoint_c is not None
        if has_offset == has_setpoint:
            raise ValueError("each block needs an offset or an absolute setpoint, not both")

    @property
    def uses_offset(self) -> bool:
        return self.offset_k is not None

    def to_dict(self) -> dict[str, float]:
        payload: dict[str, float] = {"duration_s": self.duration_s}
        if self.offset_k is not None:
            payload["offset_k"] = self.offset_k
        if self.setpoint_c is not None:
            payload["setpoint_c"] = self.setpoint_c
        return payload

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Block":
        if not isinstance(data, Mapping):
            raise ValueError("each block must be an object")
        duration = data.get("duration_s", data.get("duration", data.get("seconds")))
        offset = data.get("offset_k", data.get("offset"))
        setpoint = data.get("setpoint_c", data.get("setpoint", data.get("temperature")))
        return cls(
            duration_s=parse_duration(duration),
            offset_k=_optional_float(offset, "offset"),
            setpoint_c=_optional_float(setpoint, "setpoint"),
        )


@dataclass(frozen=True)
class StepTestSpec:
    """Definition of one room's step test."""

    room: str
    start: datetime
    end: datetime
    blocks: tuple[Block, ...]
    reapply_s: float = DEFAULT_REAPPLY_S
    unavailable_limit_s: float = DEFAULT_UNAVAILABLE_LIMIT_S
    min_temp_c: float = DEFAULT_MIN_TEMP_C
    max_temp_c: float = DEFAULT_MAX_TEMP_C
    log_interval_s: float = DEFAULT_LOG_INTERVAL_S
    hvac_mode: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.room, str) or not self.room.strip():
            raise ValueError("room is required")
        object.__setattr__(self, "room", self.room.strip())
        _aware(self.start)
        _aware(self.end)
        if self.end <= self.start:
            raise ValueError("end must be after start")
        if not self.blocks:
            raise ValueError("at least one block is required")
        if self.reapply_s < 30 or self.reapply_s > 3600:
            raise ValueError("reapply interval must be between 30 and 3600 seconds")
        if self.unavailable_limit_s < 60:
            raise ValueError("unavailable limit must be at least 60 seconds")
        if self.min_temp_c >= self.max_temp_c:
            raise ValueError("minimum room temperature must be below the maximum")
        if self.log_interval_s < 30:
            raise ValueError("log interval must be at least 30 seconds")
        if self.hvac_mode is not None and self.hvac_mode not in _HOLD_MODES:
            raise ValueError(
                "hvac_mode must be one of heat, cool, heat_cool, auto, dry"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "room": self.room,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "blocks": [block.to_dict() for block in self.blocks],
            "reapply_s": self.reapply_s,
            "unavailable_limit_s": self.unavailable_limit_s,
            "min_temp_c": self.min_temp_c,
            "max_temp_c": self.max_temp_c,
            "log_interval_s": self.log_interval_s,
            "hvac_mode": self.hvac_mode,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "StepTestSpec":
        blocks = data.get("blocks")
        if not isinstance(blocks, list):
            raise ValueError("blocks must be a list")
        hvac = data.get("hvac_mode")
        return cls(
            room=str(data.get("room") or ""),
            start=_parse_iso(str(data.get("start"))),
            end=_parse_iso(str(data.get("end") or data.get("hard_end") or "")),
            blocks=tuple(Block.from_dict(item) for item in blocks),
            reapply_s=float(data.get("reapply_s", DEFAULT_REAPPLY_S)),
            unavailable_limit_s=float(
                data.get("unavailable_limit_s", DEFAULT_UNAVAILABLE_LIMIT_S)
            ),
            min_temp_c=float(data.get("min_temp_c", DEFAULT_MIN_TEMP_C)),
            max_temp_c=float(data.get("max_temp_c", DEFAULT_MAX_TEMP_C)),
            log_interval_s=float(data.get("log_interval_s", DEFAULT_LOG_INTERVAL_S)),
            hvac_mode=str(hvac).strip().lower() if isinstance(hvac, str) and hvac.strip() else None,
        )


def parse_step_test(
    payload: Mapping[str, Any],
    *,
    now: datetime,
    log_interval_s: float = DEFAULT_LOG_INTERVAL_S,
) -> StepTestSpec:
    """Build a spec from a service payload. A missing start means ``now``."""

    if not isinstance(payload, Mapping):
        raise ValueError("step test payload must be an object")
    start_raw = payload.get("start")
    if start_raw in (None, ""):
        start = _aware(now)
    elif isinstance(start_raw, (int, float)) and not isinstance(start_raw, bool):
        start = datetime.fromtimestamp(float(start_raw), timezone.utc)
    else:
        start = _parse_iso(str(start_raw))
    end_raw = payload.get("end", payload.get("hard_end"))
    if isinstance(end_raw, (int, float)) and not isinstance(end_raw, bool):
        end = datetime.fromtimestamp(float(end_raw), timezone.utc)
    else:
        end = _parse_iso(str(end_raw or ""))
    data = dict(payload)
    data["start"] = start.isoformat()
    data["end"] = end.isoformat()
    data.setdefault("log_interval_s", log_interval_s)
    return StepTestSpec.from_dict(data)


@dataclass
class Sample:
    """One observation of the heater and the room."""

    actuator_available: bool
    unit_temperature_c: float | None = None
    current_hvac_mode: str | None = None
    actuator_min_c: float | None = None
    actuator_max_c: float | None = None
    room_temperature_c: float | None = None
    room_sensors_c: dict[str, float | None] = field(default_factory=dict)
    outdoor_c: float | None = None
    power_w: float | None = None
    power_unit: str | None = None
    energy_kwh: float | None = None


@dataclass
class Decision:
    """What the engine wants done at this instant. It does not perform it."""

    state: str
    event: str
    should_write: bool = False
    should_log: bool = False
    suspend: bool = False
    restore: bool = False
    block_index: int | None = None
    commanded_setpoint_c: float | None = None
    commanded_offset_k: float | None = None
    baseline_c: float | None = None
    abort_reason: str | None = None
    time_left_s: float | None = None
    block_time_left_s: float | None = None
    row: dict[str, Any] = field(default_factory=dict)

    @property
    def changed(self) -> bool:
        return self.should_write or self.should_log or self.suspend or self.restore


class StepTestEngine:
    """Advance one step test from wall-clock time and a sample."""

    def __init__(self, spec: StepTestSpec) -> None:
        self.spec = spec
        self.state = STATE_SCHEDULED
        self.baseline_c: float | None = None
        self.baseline_locked_at: datetime | None = None
        self.unavailable_since: datetime | None = None
        self.waiting_since: datetime | None = None
        self.last_write_slot: int | None = None
        self.last_log_slot: int | None = None
        self.watch_only_latched = False
        self.abort_reason: str | None = None
        self._announced_schedule = False
        self._gap_open = False

    def advance(self, now: datetime, sample: Sample) -> Decision:
        """Move the test to ``now``. Safe to call often; writes follow the grid."""

        now = _aware(now)
        if self.state in _TERMINAL:
            return self._decision(now, sample, event="idle")

        if now < self.spec.start:
            self.state = STATE_SCHEDULED
            event = "scheduled"
            log = not self._announced_schedule
            self._announced_schedule = True
            return self._decision(now, sample, event=event, should_log=log)

        if now >= self.spec.end:
            return self._finish(now, sample)

        violation = _bounds_violation(self.spec, sample)
        if violation is not None:
            return self._abort(now, sample, violation)

        block_index, block, block_end = self._block_at(now)
        if not sample.actuator_available:
            return self._unavailable(now, sample, block_index, block, block_end)

        # Keep the gap flag until a command is actually written, so a sample
        # that returns before the unit temperature does not skip the retry.
        resumed = self._gap_open or self.unavailable_since is not None
        command, offset = self._command(now, sample, block)
        if command is None:
            return self._waiting(now, sample, block_index, block, block_end)

        self.waiting_since = None
        command = _clamp(command, sample)
        self.state = STATE_RUNNING
        slot = self._slot(now, self.spec.reapply_s)
        block_changed = block_index != self._last_commanded_block()
        should_write = (
            self.last_write_slot is None
            or slot > self.last_write_slot
            or block_changed
            or resumed
        )
        if should_write:
            self.last_write_slot = slot
            self._commanded_block = block_index
            self.unavailable_since = None
            self._gap_open = False
        event = "resume" if resumed else ("block" if block_changed else ("write" if should_write else "sample"))
        should_log = should_write or self._log_due(now)
        if should_log:
            self._mark_logged(now)
        return self._decision(
            now,
            sample,
            event=event,
            should_write=should_write,
            should_log=should_log,
            block_index=block_index,
            block=block,
            block_end=block_end,
            commanded=command,
            offset=offset,
        )

    def stop(self, now: datetime, reason: str = "stopped") -> Decision:
        """Abort and ask the caller to restore normal control."""

        now = _aware(now)
        if self.state in _TERMINAL:
            return self._decision(now, Sample(False), event="idle")
        self.abort_reason = reason
        self.state = STATE_ABORTED
        restore = self.watch_only_latched
        self.watch_only_latched = False
        return self._decision(
            now,
            Sample(False),
            event="abort",
            should_log=True,
            restore=restore,
        )

    def next_delay_s(self, now: datetime) -> float:
        """Seconds until the next wall-clock boundary, capped so gaps are noticed."""

        now = _aware(now)
        if self.state in _TERMINAL:
            return 60.0
        if now < self.spec.start:
            return max(0.2, min(30.0, (self.spec.start - now).total_seconds()))
        if now >= self.spec.end:
            return 0.2
        waits = [5.0, max(0.2, (self.spec.end - now).total_seconds())]
        elapsed = (now - self.spec.start).total_seconds()
        for period in (self.spec.reapply_s, self.spec.log_interval_s):
            slot = int(elapsed // period)
            nxt = self.spec.start + timedelta(seconds=(slot + 1) * period)
            waits.append(max(0.2, (nxt - now).total_seconds()))
        cursor = 0.0
        for block in self.spec.blocks:
            cursor += block.duration_s
            boundary = self.spec.start + timedelta(seconds=cursor)
            if boundary > now and boundary < self.spec.end:
                waits.append(max(0.2, (boundary - now).total_seconds()))
                break
        return max(0.2, min(waits))

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": self.spec.to_dict(),
            "state": self.state,
            "baseline_c": self.baseline_c,
            "baseline_locked_at": _iso(self.baseline_locked_at),
            "unavailable_since": _iso(self.unavailable_since),
            "waiting_since": _iso(self.waiting_since),
            "last_write_slot": self.last_write_slot,
            "last_log_slot": self.last_log_slot,
            "commanded_block": getattr(self, "_commanded_block", None),
            "watch_only_latched": self.watch_only_latched,
            "abort_reason": self.abort_reason,
            "announced_schedule": self._announced_schedule,
            "gap_open": self._gap_open,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "StepTestEngine":
        engine = cls(StepTestSpec.from_dict(data["spec"]))
        engine.state = str(data.get("state") or STATE_SCHEDULED)
        engine.baseline_c = _optional_stored_float(data.get("baseline_c"))
        engine.baseline_locked_at = _optional_stored_time(data.get("baseline_locked_at"))
        engine.unavailable_since = _optional_stored_time(data.get("unavailable_since"))
        engine.waiting_since = _optional_stored_time(data.get("waiting_since"))
        engine.last_write_slot = _optional_stored_int(data.get("last_write_slot"))
        engine.last_log_slot = _optional_stored_int(data.get("last_log_slot"))
        commanded = data.get("commanded_block")
        if commanded is not None:
            engine._commanded_block = int(commanded)
        engine.watch_only_latched = bool(data.get("watch_only_latched"))
        reason = data.get("abort_reason")
        engine.abort_reason = str(reason) if isinstance(reason, str) and reason else None
        engine._announced_schedule = bool(data.get("announced_schedule"))
        engine._gap_open = bool(data.get("gap_open"))
        return engine

    def _finish(self, now: datetime, sample: Sample) -> Decision:
        self.state = STATE_FINISHED
        restore = self.watch_only_latched
        self.watch_only_latched = False
        self.unavailable_since = None
        self._gap_open = False
        return self._decision(now, sample, event="finish", should_log=True, restore=restore)

    def _abort(self, now: datetime, sample: Sample, reason: str) -> Decision:
        self.abort_reason = reason
        self.state = STATE_ABORTED
        restore = self.watch_only_latched
        self.watch_only_latched = False
        return self._decision(
            now, sample, event="abort", should_log=True, restore=restore
        )

    def _unavailable(
        self,
        now: datetime,
        sample: Sample,
        block_index: int,
        block: Block,
        block_end: datetime,
    ) -> Decision:
        opened = not self._gap_open
        if self.unavailable_since is None:
            self.unavailable_since = now
        self._gap_open = True
        limit = self.spec.unavailable_limit_s
        if (now - self.unavailable_since).total_seconds() > limit:
            return self._abort(now, sample, "unavailable")
        self.state = STATE_PAUSED
        should_log = opened or self._log_due(now)
        if should_log:
            self._mark_logged(now)
        return self._decision(
            now,
            sample,
            event="gap_start" if opened else "sample",
            should_log=should_log,
            block_index=block_index,
            block=block,
            block_end=block_end,
        )

    def _waiting(
        self,
        now: datetime,
        sample: Sample,
        block_index: int,
        block: Block,
        block_end: datetime,
    ) -> Decision:
        if self.waiting_since is None:
            self.waiting_since = now
        if (now - self.waiting_since).total_seconds() > self.spec.unavailable_limit_s:
            return self._abort(now, sample, "no_unit_temperature")
        self.state = STATE_PAUSED
        should_log = self._log_due(now) or self.waiting_since == now
        if should_log:
            self._mark_logged(now)
        return self._decision(
            now,
            sample,
            event="waiting_for_unit",
            should_log=should_log,
            block_index=block_index,
            block=block,
            block_end=block_end,
        )

    def _command(
        self, now: datetime, sample: Sample, block: Block
    ) -> tuple[float | None, float | None]:
        if block.uses_offset:
            if self.baseline_c is None:
                if sample.unit_temperature_c is None:
                    return None, None
                self.baseline_c = float(sample.unit_temperature_c)
                self.baseline_locked_at = now
            command = self.baseline_c + float(block.offset_k or 0.0)
            return command, float(block.offset_k or 0.0)
        command = float(block.setpoint_c or 0.0)
        offset = None if self.baseline_c is None else command - self.baseline_c
        return command, offset

    def _block_at(self, now: datetime) -> tuple[int, Block, datetime]:
        elapsed = (now - self.spec.start).total_seconds()
        cursor = 0.0
        last_index = len(self.spec.blocks) - 1
        for index, block in enumerate(self.spec.blocks):
            end_s = cursor + block.duration_s
            if elapsed < end_s:
                block_end = min(
                    self.spec.start + timedelta(seconds=end_s),
                    self.spec.end,
                )
                return index, block, block_end
            if index == last_index:
                # Blocks finished early: hold the last command until the hard end.
                return index, block, self.spec.end
            cursor = end_s
        block = self.spec.blocks[-1]
        return last_index, block, self.spec.end

    def _slot(self, now: datetime, period: float) -> int:
        elapsed = (now - self.spec.start).total_seconds()
        if elapsed < 0:
            return -1
        return int(elapsed // period)

    def _log_due(self, now: datetime) -> bool:
        if now < self.spec.start:
            return False
        slot = self._slot(now, self.spec.log_interval_s)
        return self.last_log_slot is None or slot > self.last_log_slot

    def _mark_logged(self, now: datetime) -> None:
        if now >= self.spec.start:
            self.last_log_slot = self._slot(now, self.spec.log_interval_s)

    def _last_commanded_block(self) -> int | None:
        return getattr(self, "_commanded_block", None)

    def _decision(
        self,
        now: datetime,
        sample: Sample,
        *,
        event: str,
        should_write: bool = False,
        should_log: bool = False,
        restore: bool = False,
        block_index: int | None = None,
        block: Block | None = None,
        block_end: datetime | None = None,
        commanded: float | None = None,
        offset: float | None = None,
    ) -> Decision:
        suspend = self.state in _ACTIVE and not self.watch_only_latched
        if suspend:
            self.watch_only_latched = True
        if self.state in _ACTIVE and block_index is None:
            block_index, block, block_end = self._block_at(now)
        time_left = None
        block_left = None
        if self.state in {STATE_SCHEDULED, *tuple(_ACTIVE)}:
            time_left = max(0.0, (self.spec.end - now).total_seconds())
        if block_end is not None and self.state in _ACTIVE:
            block_left = max(0.0, (block_end - now).total_seconds())
        if commanded is not None:
            commanded = round_tenth(commanded)
        row = _row(
            now=now,
            state=self.state,
            event=event,
            spec=self.spec,
            block_index=block_index,
            block=block,
            commanded=commanded,
            offset=offset,
            baseline=self.baseline_c,
            sample=sample,
            abort_reason=self.abort_reason,
        )
        return Decision(
            state=self.state,
            event=event,
            should_write=should_write and commanded is not None,
            should_log=should_log,
            suspend=suspend,
            restore=restore,
            block_index=block_index,
            commanded_setpoint_c=commanded if should_write else commanded,
            commanded_offset_k=offset,
            baseline_c=self.baseline_c,
            abort_reason=self.abort_reason,
            time_left_s=time_left,
            block_time_left_s=block_left,
            row=row,
        )


def _clamp(command: float, sample: Sample) -> float:
    if sample.actuator_min_c is not None:
        command = max(command, float(sample.actuator_min_c))
    if sample.actuator_max_c is not None:
        command = min(command, float(sample.actuator_max_c))
    return command


def _bounds_violation(spec: StepTestSpec, sample: Sample) -> str | None:
    readings: list[float] = []
    if sample.room_temperature_c is not None:
        readings.append(float(sample.room_temperature_c))
    for value in sample.room_sensors_c.values():
        if value is not None:
            readings.append(float(value))
    if not readings and sample.unit_temperature_c is not None and sample.actuator_available:
        readings.append(float(sample.unit_temperature_c))
    for reading in readings:
        if reading < spec.min_temp_c:
            return "temperature_low"
        if reading > spec.max_temp_c:
            return "temperature_high"
    return None


def _row(
    *,
    now: datetime,
    state: str,
    event: str,
    spec: StepTestSpec,
    block_index: int | None,
    block: Block | None,
    commanded: float | None,
    offset: float | None,
    baseline: float | None,
    sample: Sample,
    abort_reason: str | None,
) -> dict[str, Any]:
    sensors = {
        key: value
        for key, value in sorted(sample.room_sensors_c.items())
        if value is not None
    }
    return {
        "timestamp": now.astimezone(timezone.utc).isoformat(),
        "state": state,
        "event": event,
        "block_index": block_index,
        "block_count": len(spec.blocks),
        "block_offset_k": None if block is None else block.offset_k,
        "block_setpoint_c": None if block is None else block.setpoint_c,
        "commanded_setpoint_c": None if commanded is None else round_tenth(commanded),
        "commanded_offset_k": offset,
        "baseline_c": baseline,
        "unit_temperature_c": sample.unit_temperature_c,
        "room_temperature_c": sample.room_temperature_c,
        "room_sensors_json": json.dumps(sensors, sort_keys=True),
        "outdoor_temperature_c": sample.outdoor_c,
        "electrical_power_w": sample.power_w,
        "electrical_power_unit": sample.power_unit or "",
        "energy_kwh": sample.energy_kwh,
        "actuator_available": bool(sample.actuator_available),
        "abort_reason": abort_reason or "",
    }


def _optional_stored_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _optional_stored_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _optional_stored_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    return _parse_iso(value)


def command_hvac_mode(
    requested: str | None,
    observed: str | None,
    configured: str | None,
) -> str:
    """Mode to send with a step-test setpoint. Do not turn the heater off."""

    if requested in _HOLD_MODES:
        return requested
    if isinstance(observed, str) and observed.strip().lower() in _HOLD_MODES:
        return observed.strip().lower()
    if isinstance(configured, str) and configured.strip().lower() in _HOLD_MODES:
        return configured.strip().lower()
    return "heat"


@dataclass(frozen=True)
class ActuatorBinding:
    """The climate heater a step test commands."""

    room: str
    output_tag: str
    heater_entity: str
    state_tag: str | None = None
    configured_hvac_mode: str | None = None
    temp_sensor_entities: tuple[str, ...] = ()
    power_entity: str | None = None
    energy_entity: str | None = None
    output_tags: tuple[str, ...] = ()

    def command_tags(self) -> tuple[str, ...]:
        tags = [tag for tag in self.output_tags if tag]
        if self.output_tag and self.output_tag not in tags:
            tags.insert(0, self.output_tag)
        return tuple(tags)

    def to_dict(self) -> dict[str, Any]:
        return {
            "room": self.room,
            "output_tag": self.output_tag,
            "heater_entity": self.heater_entity,
            "state_tag": self.state_tag,
            "configured_hvac_mode": self.configured_hvac_mode,
            "temp_sensor_entities": list(self.temp_sensor_entities),
            "power_entity": self.power_entity,
            "energy_entity": self.energy_entity,
            "output_tags": list(self.output_tags),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ActuatorBinding":
        sensors = data.get("temp_sensor_entities") or []
        return cls(
            room=str(data.get("room") or ""),
            output_tag=str(data.get("output_tag") or ""),
            heater_entity=str(data.get("heater_entity") or ""),
            state_tag=data.get("state_tag") if isinstance(data.get("state_tag"), str) else None,
            configured_hvac_mode=(
                data.get("configured_hvac_mode")
                if isinstance(data.get("configured_hvac_mode"), str)
                else None
            ),
            temp_sensor_entities=tuple(str(item) for item in sensors if item),
            power_entity=data.get("power_entity") if isinstance(data.get("power_entity"), str) else None,
            energy_entity=data.get("energy_entity") if isinstance(data.get("energy_entity"), str) else None,
            output_tags=tuple(
                str(item) for item in (data.get("output_tags") or []) if item
            ),
        )


@dataclass
class Effect:
    """A side effect the runtime must apply after ``advance``."""

    kind: str
    room: str
    output_tag: str | None = None
    temperature: float | None = None
    hvac_mode: str | None = None


def _file_stamp(when: datetime) -> str:
    return _aware(when).strftime("%Y%m%dT%H%M%S%z")


def display_config_path(path: Path, ha_config_dir: Path | None) -> str:
    """Path as Home Assistant shows it (``/config/...``) when the App uses the mount."""

    if ha_config_dir is not None:
        try:
            relative = path.resolve().relative_to(ha_config_dir.resolve())
        except ValueError:
            relative = None
        if relative is not None:
            return str(Path("/config") / relative)
    text = str(path)
    if text.startswith("/homeassistant/"):
        return "/config/" + text[len("/homeassistant/") :]
    return text


class RunningTest:
    """One room's engine plus the files it writes."""

    def __init__(
        self,
        engine: StepTestEngine,
        binding: ActuatorBinding,
        *,
        csv_path: Path,
        meta_path: Path,
        ha_config_dir: Path | None,
    ) -> None:
        self.engine = engine
        self.binding = binding
        self.csv_path = csv_path
        self.meta_path = meta_path
        self.ha_config_dir = ha_config_dir

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine": self.engine.to_dict(),
            "binding": self.binding.to_dict(),
            "csv_path": str(self.csv_path),
            "meta_path": str(self.meta_path),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], ha_config_dir: Path | None) -> "RunningTest":
        return cls(
            StepTestEngine.from_dict(data["engine"]),
            ActuatorBinding.from_dict(data["binding"]),
            csv_path=Path(str(data["csv_path"])),
            meta_path=Path(str(data["meta_path"])),
            ha_config_dir=ha_config_dir,
        )

    def status(self, now: datetime | None = None) -> dict[str, Any]:
        engine = self.engine
        spec = engine.spec
        index = engine._last_commanded_block()
        commanded = None
        if engine.state in _ACTIVE and now is not None and spec.start <= now < spec.end:
            index, block, _ = engine._block_at(now)
            if block.uses_offset and engine.baseline_c is not None:
                commanded = round_tenth(engine.baseline_c + float(block.offset_k or 0.0))
            elif block.setpoint_c is not None:
                commanded = round_tenth(block.setpoint_c)
        elif engine.state in _ACTIVE and index is None and now is not None and now >= spec.start:
            index, _, _ = engine._block_at(now)
        time_left = None
        block_left = None
        if now is not None and engine.state not in _TERMINAL:
            time_left = max(0.0, (spec.end - now).total_seconds())
            if engine.state in _ACTIVE and now >= spec.start:
                _, _, block_end = engine._block_at(now)
                block_left = max(0.0, (block_end - now).total_seconds())
        slug = room_slug(spec.room)
        return {
            "room": spec.room,
            "room_slug": slug,
            "state": engine.state,
            "block_index": index,
            "block_count": len(spec.blocks),
            "block_number": None if index is None else index + 1,
            "commanded_setpoint_c": commanded,
            "baseline_c": engine.baseline_c,
            "time_left_s": time_left,
            "block_time_left_s": block_left,
            "abort_reason": engine.abort_reason,
            "start": spec.start.isoformat(),
            "end": spec.end.isoformat(),
            "reapply_s": spec.reapply_s,
            "min_temp_c": spec.min_temp_c,
            "max_temp_c": spec.max_temp_c,
            "csv_path": display_config_path(self.csv_path, self.ha_config_dir),
            "metadata_path": display_config_path(self.meta_path, self.ha_config_dir),
            "csv_file": str(self.csv_path),
            "metadata_file": str(self.meta_path),
            "heater_entity": self.binding.heater_entity,
            "suspends_planning": engine.state in _ACTIVE,
        }


class StepTestController:
    """Own the step tests for one App data directory."""

    def __init__(self, data_dir: Path, ha_config_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.ha_config_dir = Path(ha_config_dir) if ha_config_dir is not None else None
        self._tests: dict[str, RunningTest] = {}
        self.lock = threading.RLock()
        self.load()

    def load(self) -> None:
        try:
            raw = load_json(self.data_dir, _STATE_FILENAME, default={"tests": []})
        except (OSError, ValueError, json.JSONDecodeError):
            _LOGGER.exception("Could not load step tests; starting with none")
            self._tests = {}
            return
        loaded: dict[str, RunningTest] = {}
        for item in raw.get("tests") or []:
            if not isinstance(item, Mapping):
                continue
            try:
                test = RunningTest.from_dict(item, self.ha_config_dir)
            except (KeyError, TypeError, ValueError):
                _LOGGER.exception("Skipping a stored step test that could not be read")
                continue
            loaded[test.engine.spec.room] = test
        self._tests = loaded

    def save(self) -> None:
        save_json(
            self.data_dir,
            _STATE_FILENAME,
            {"version": 1, "tests": [test.to_dict() for test in self._tests.values()]},
        )

    def get(self, room: str) -> RunningTest | None:
        if room in self._tests:
            return self._tests[room]
        slug = room_slug(room)
        for test in self._tests.values():
            if room_slug(test.engine.spec.room) == slug:
                return test
        return None

    def held_output_tags(self) -> set[str]:
        """Output tags whose normal commands must not be published."""

        with self.lock:
            tags: set[str] = set()
            for test in self._tests.values():
                if test.engine.state not in _ACTIVE:
                    continue
                tags.update(test.binding.command_tags())
            return tags

    def held_rooms(self) -> set[str]:
        return {
            test.engine.spec.room
            for test in self._tests.values()
            if test.engine.state in _ACTIVE
        }

    def has_pending(self) -> bool:
        with self.lock:
            return any(test.engine.state not in _TERMINAL for test in self._tests.values())

    def open_tests(self) -> list[RunningTest]:
        with self.lock:
            return [
                test
                for test in self._tests.values()
                if test.engine.state not in _TERMINAL
            ]

    def next_delay_s(self, now: datetime) -> float:
        if not self.has_pending():
            return 30.0
        return min(test.engine.next_delay_s(now) for test in self._tests.values())

    def start(self, spec: StepTestSpec, binding: ActuatorBinding, now: datetime) -> list[Effect]:
        """Install ``spec``, aborting a test already running for that room."""

        with self.lock:
            effects: list[Effect] = []
            existing = self.get(spec.room)
            if existing is not None and existing.engine.state not in _TERMINAL:
                effects.extend(
                    self._apply_decision(
                        existing, existing.engine.stop(now, "replaced"), Sample(False)
                    )
                )
            test = self._open(spec, binding)
            self._tests[spec.room] = test
            self._write_meta(test)
            self._ensure_csv(test)
            self.save()
            return effects

    def stop(self, room: str, now: datetime) -> list[Effect]:
        with self.lock:
            test = self.get(room)
            if test is None:
                raise ValueError(f"no step test is stored for {room}")
            effects = self._apply_decision(
                test, test.engine.stop(now, "stopped"), Sample(False)
            )
            self.save()
            return effects

    def advance(self, now: datetime, samples: Mapping[str, Sample]) -> list[Effect]:
        """Advance every test that is not finished. ``samples`` is keyed by room name."""

        now = _aware(now)
        with self.lock:
            effects: list[Effect] = []
            dirty = False
            for test in list(self._tests.values()):
                if test.engine.state in _TERMINAL:
                    continue
                sample = samples.get(test.engine.spec.room, Sample(actuator_available=False))
                decision = test.engine.advance(now, sample)
                if decision.changed:
                    dirty = True
                effects.extend(self._apply_decision(test, decision, sample))
            if dirty:
                self.save()
            return effects

    def status(self, now: datetime | None = None) -> dict[str, Any]:
        rooms: dict[str, Any] = {}
        for test in self._tests.values():
            payload = test.status(now)
            rooms[payload["room_slug"]] = payload
        return {"rooms": rooms}

    def _open(self, spec: StepTestSpec, binding: ActuatorBinding) -> RunningTest:
        root = self._root()
        directory = root / "heating_assistant" / "experiments" / room_slug(spec.room)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = _file_stamp(spec.start)
        return RunningTest(
            StepTestEngine(spec),
            binding,
            csv_path=directory / f"{stamp}.csv",
            meta_path=directory / f"{stamp}.json",
            ha_config_dir=self.ha_config_dir if self._using_ha_config() else None,
        )

    def _root(self) -> Path:
        if self.ha_config_dir is not None and _writable_dir(self.ha_config_dir):
            return self.ha_config_dir
        return self.data_dir

    def _using_ha_config(self) -> bool:
        return self.ha_config_dir is not None and self._root() == self.ha_config_dir

    def _apply_decision(
        self, test: RunningTest, decision: Decision, sample: Sample
    ) -> list[Effect]:
        if decision.should_log:
            _append_csv(test.csv_path, decision.row)
            self._write_meta(test)
        elif decision.should_write or decision.restore or decision.suspend:
            self._write_meta(test)
        effects: list[Effect] = []
        if decision.should_write and decision.commanded_setpoint_c is not None:
            mode = command_hvac_mode(
                test.engine.spec.hvac_mode,
                sample.current_hvac_mode,
                test.binding.configured_hvac_mode,
            )
            for tag in test.binding.command_tags():
                effects.append(
                    Effect(
                        kind="write",
                        room=test.engine.spec.room,
                        output_tag=tag,
                        temperature=decision.commanded_setpoint_c,
                        hvac_mode=mode,
                    )
                )
        if decision.restore:
            effects.append(Effect(kind="republish_plan", room=test.engine.spec.room))
        return effects

    def _ensure_csv(self, test: RunningTest) -> None:
        if test.csv_path.exists() and test.csv_path.stat().st_size > 0:
            return
        test.csv_path.parent.mkdir(parents=True, exist_ok=True)
        with test.csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            handle.flush()

    def _write_meta(self, test: RunningTest) -> None:
        engine = test.engine
        spec = engine.spec
        payload = {
            "room": spec.room,
            "start": spec.start.isoformat(),
            "end": spec.end.isoformat(),
            "blocks": [block.to_dict() for block in spec.blocks],
            "reapply_s": spec.reapply_s,
            "unavailable_limit_s": spec.unavailable_limit_s,
            "min_temp_c": spec.min_temp_c,
            "max_temp_c": spec.max_temp_c,
            "log_interval_s": spec.log_interval_s,
            "hvac_mode": spec.hvac_mode,
            "state": engine.state,
            "baseline_c": engine.baseline_c,
            "baseline_locked_at": _iso(engine.baseline_locked_at),
            "abort_reason": engine.abort_reason,
            "heater_entity": test.binding.heater_entity,
            "temp_sensor_entities": list(test.binding.temp_sensor_entities),
            "power_entity": test.binding.power_entity,
            "energy_entity": test.binding.energy_entity,
            "csv_path": display_config_path(test.csv_path, test.ha_config_dir),
            "metadata_path": display_config_path(test.meta_path, test.ha_config_dir),
        }
        _write_json(test.meta_path, payload)


def _append_csv(path: Path, row: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerow(
            {
                key: "" if row.get(key) is None else row.get(key)
                for key in CSV_COLUMNS
            }
        )
        handle.flush()


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        tmp_path.replace(path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _writable_dir(path: Path) -> bool:
    try:
        return path.is_dir() and os.access(path, os.W_OK)
    except OSError:
        return False
