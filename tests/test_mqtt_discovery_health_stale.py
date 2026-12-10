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

    The thin integration registers step-test services, which forward to the
    App. Tuning and system config stay on POST /api/services (``apply_service``).
    Calling those as ``heating_assistant.<name>`` in Core is HTTP 400 by design.
    """

    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "custom_components" / "heating_assistant"
    text = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("*.py"))
    for name in ("update_controller_tuning", "update_system_config"):
        assert name not in text
    assert "start_step_test" in text
    runtime = (Path(__file__).resolve().parents[1] / "heatingassistant" / "app" / "runtime.py").read_text(encoding="utf-8")
    for name in ("update_controller_tuning", "update_system_config"):
        assert f'"{name}"' in runtime


def test_system_health_uses_the_connected_filter() -> None:
    """/api/health must drop a stale discovery error once MQTT is connected.

    ``evaluate_system_health`` itself will warn if it is given a discovery
    error while connected. The 2026.12.3 wiring passed the raw process-wide
    error, so the note survived a Core restart that left the App (and MQTT)
    connected. The method has to pass the filtered value.
    """

    from pathlib import Path

    from heatingassistant.app.system_health import SystemQuality, evaluate_system_health

    runtime = Path(__file__).resolve().parents[1] / "heatingassistant" / "app" / "runtime.py"
    text = runtime.read_text(encoding="utf-8")
    fn = text.split("def system_health", 1)[1].split("def ", 1)[0]
    assert "mqtt_discovery_error=self._mqtt_discovery_error_for_health()" in fn
    assert "mqtt_discovery_error=get_last_discovery_error()" not in fn

    # The filter itself: a connected broker must not keep the stale 400.
    from types import SimpleNamespace
    from heatingassistant.app.runtime import HeatingRuntime
    from heatingassistant.mqtt.supervisor import set_last_discovery_error

    set_last_discovery_error("HTTP 400: Service not enabled")
    try:
        stub = SimpleNamespace(_mqtt_connected=lambda: True)
        filtered = HeatingRuntime._mqtt_discovery_error_for_health(stub)
        health = evaluate_system_health(
            mqtt_connected=True,
            mqtt_last_error=None,
            mqtt_discovery_error=filtered,
            tag_statuses={},
            control_mode="mpc",
            fallback_reason=None,
            bindings_count=2,
            entity_catalog_count=10,
            started=True,
            uptime_s=12.0,
        )
        mqtt = next(m for m in health["modules"] if m["id"] == "mqtt")
        assert mqtt["quality"] == SystemQuality.HEALTHY.value
        assert mqtt["detail"] == "connected"
    finally:
        set_last_discovery_error(None)
