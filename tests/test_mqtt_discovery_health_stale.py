"""A stale Supervisor MQTT discovery failure must not warn once MQTT is connected."""

from __future__ import annotations

from types import SimpleNamespace

from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.mqtt.supervisor import set_last_discovery_error


def _stub(connected: bool) -> SimpleNamespace:
    return SimpleNamespace(_mqtt_connected=lambda: connected)


def test_connected_clears_stale_discovery_error() -> None:
    set_last_discovery_error("HTTP 400: Service not enabled")
    try:
        assert HeatingRuntime._mqtt_discovery_error_for_health(_stub(True)) is None
    finally:
        set_last_discovery_error(None)


def test_disconnected_keeps_discovery_error() -> None:
    set_last_discovery_error("HTTP 400: Service not enabled")
    try:
        assert (
            HeatingRuntime._mqtt_discovery_error_for_health(_stub(False))
            == "HTTP 400: Service not enabled"
        )
    finally:
        set_last_discovery_error(None)


def test_no_error_stays_none() -> None:
    set_last_discovery_error(None)
    assert HeatingRuntime._mqtt_discovery_error_for_health(_stub(True)) is None
    assert HeatingRuntime._mqtt_discovery_error_for_health(_stub(False)) is None


def test_settings_services_are_app_services_not_core_services() -> None:
    """update_controller_tuning and update_system_config belong to the App.

    The thin integration registers no Home Assistant services; the Tuning panel
    and any script call POST /api/services on the App (``apply_service``).
    Calling them as ``heating_assistant.<name>`` in Core is HTTP 400 by design.
    """

    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "custom_components" / "heating_assistant"
    text = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("*.py"))
    assert "async_register" not in text
    runtime = (Path(__file__).resolve().parents[1] / "heatingassistant" / "app" / "runtime.py").read_text(encoding="utf-8")
    for name in ("update_controller_tuning", "update_system_config"):
        assert f'"{name}"' in runtime
