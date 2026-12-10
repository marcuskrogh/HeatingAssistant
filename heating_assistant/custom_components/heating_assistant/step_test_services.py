"""Home Assistant services that forward step tests to the App."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall

from .const import (
    DATA_MANAGERS,
    DOMAIN,
    SERVICE_EXPORT_STEP_TEST,
    SERVICE_START_STEP_TEST,
    SERVICE_STOP_STEP_TEST,
)

_LOGGER = logging.getLogger(__name__)

_SERVICES = (
    (SERVICE_START_STEP_TEST, "start"),
    (SERVICE_STOP_STEP_TEST, "stop"),
    (SERVICE_EXPORT_STEP_TEST, "export"),
)


async def async_register_step_test_services(hass: HomeAssistant) -> None:
    """Register start, stop, and export once for the domain."""

    if hass.services.has_service(DOMAIN, SERVICE_START_STEP_TEST):
        return
    supports = None
    try:
        from homeassistant.core import SupportsResponse

        supports = SupportsResponse.OPTIONAL
    except ImportError:
        supports = None
    for name, action in _SERVICES:
        hass.services.async_register(
            DOMAIN,
            name,
            _handler(hass, action),
            supports_response=supports,
        )


async def async_unregister_step_test_services(hass: HomeAssistant) -> None:
    """Remove the services when the last config entry unloads."""

    managers = hass.data.get(DOMAIN, {}).get(DATA_MANAGERS, {})
    if managers:
        return
    for name, _action in _SERVICES:
        if hass.services.has_service(DOMAIN, name):
            hass.services.async_remove(DOMAIN, name)


def _handler(hass: HomeAssistant, action: str):
    async def _call(call: ServiceCall) -> dict[str, Any] | None:
        result = await _forward(hass, action, call)
        if getattr(call, "return_response", False):
            return result
        if not result.get("ok", True):
            _LOGGER.error("Step test %s failed: %s", action, result.get("error"))
        return None

    return _call


async def _forward(hass: HomeAssistant, action: str, call: ServiceCall) -> dict[str, Any]:
    managers = list(hass.data.get(DOMAIN, {}).get(DATA_MANAGERS, {}).values())
    if not managers:
        return {"ok": False, "error": "Heating Assistant is not set up"}
    requested = call.data.get("instance_id")
    manager = managers[0]
    if isinstance(requested, str) and requested:
        for item in managers:
            if getattr(item, "instance_id", None) == requested:
                manager = item
                break
    body = {key: value for key, value in call.data.items() if key != "instance_id"}
    body["action"] = action
    return await manager.async_call_step_test(body)
