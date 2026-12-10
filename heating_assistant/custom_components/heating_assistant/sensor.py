"""Step-test status sensors, one per room the App reports."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DATA_MANAGERS, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create a sensor for each room as soon as the App publishes its status."""

    manager = hass.data[DOMAIN][DATA_MANAGERS][entry.entry_id]
    added: dict[str, StepTestSensor] = {}

    @callback
    def _on_status(payload: dict[str, Any]) -> None:
        rooms = payload.get("rooms") if isinstance(payload, dict) else None
        if not isinstance(rooms, dict):
            return
        fresh: list[StepTestSensor] = []
        for slug, row in rooms.items():
            if not isinstance(slug, str) or not isinstance(row, dict):
                continue
            sensor = added.get(slug)
            if sensor is None:
                sensor = StepTestSensor(manager.instance_id, slug, row)
                added[slug] = sensor
                fresh.append(sensor)
            else:
                sensor.apply(row)
                sensor.async_write_ha_state()
        if fresh:
            async_add_entities(fresh)

    entry.async_on_unload(manager.listen_step_test(_on_status))


class StepTestSensor(SensorEntity):
    """Current block, time left, and state for one room's step test."""

    _attr_should_poll = False
    _attr_icon = "mdi:thermometer-chevron-up"
    _attr_has_entity_name = False

    def __init__(self, instance_id: str, slug: str, row: dict[str, Any]) -> None:
        self._attr_unique_id = f"{instance_id}_step_test_{slug}"
        room = str(row.get("room") or slug)
        self._attr_name = f"{room} step test"
        self.entity_id = f"sensor.heating_assistant_step_test_{slug}"
        self._row = dict(row)

    @property
    def native_value(self) -> str:
        state = self._row.get("state")
        return str(state) if state else "idle"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = self._row
        return {
            "room": row.get("room"),
            "block_index": row.get("block_index"),
            "block_number": row.get("block_number"),
            "block_count": row.get("block_count"),
            "commanded_setpoint_c": row.get("commanded_setpoint_c"),
            "baseline_c": row.get("baseline_c"),
            "time_left_s": row.get("time_left_s"),
            "block_time_left_s": row.get("block_time_left_s"),
            "abort_reason": row.get("abort_reason"),
            "csv_path": row.get("csv_path"),
            "metadata_path": row.get("metadata_path"),
            "start": row.get("start"),
            "end": row.get("end"),
            "heater_entity": row.get("heater_entity"),
        }

    def apply(self, row: dict[str, Any]) -> None:
        self._row = dict(row)
        room = row.get("room")
        if isinstance(room, str) and room:
            self._attr_name = f"{room} step test"
