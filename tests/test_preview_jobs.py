"""Asynchronous Tuning preview: start returns a job id, GET reports status.

The synchronous POST /api/forecasts/preview stays. The NLP is the real solver.
"""

from __future__ import annotations

from contextlib import contextmanager
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Event, Thread
import time
from typing import Iterator
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from heatingassistant.app.__main__ import _Handler
from heatingassistant.app.runtime import HeatingRuntime
from heatingassistant.engine.controller.facade import HeatingMPCController
from heatingassistant.mqtt.bridge import InMemoryMqttBus
from heatingassistant.mqtt.topics import MqttTagPayload

pytestmark = pytest.mark.unit


def _runtime(tmp_path: Path) -> HeatingRuntime:
    runtime = HeatingRuntime(
        tmp_path,
        bus=InMemoryMqttBus(),
        options={
            "instance_id": "haos",
            "update_interval": 900,
            "horizon": 4,
            "tracking_weight": 0.0,
            "energy_weight": 0.01,
            "latitude": 55.7,
            "longitude": 12.6,
            "comfort_offset": 1.0,
            "rooms": [
                {
                    "name": "Living Room",
                    "setpoint": 22.0,
                    "comfort_offset": 1.0,
                    "temp_tags": ["living_temp"],
                }
            ],
            "heat_sources": [
                {
                    "name": "living_heater",
                    "type": "electric_heater",
                    "room": "Living Room",
                    "max_power": 1500.0,
                }
            ],
        },
    )
    runtime.update_tag("living_temp", MqttTagPayload(value=21.0, status="GOOD"))
    runtime.update_tag("outdoor_temp", MqttTagPayload(value=5.0, status="GOOD"))
    runtime.options["outdoor_temp_tag"] = "outdoor_temp"
    return runtime


@contextmanager
def _server(runtime: HeatingRuntime) -> Iterator[str]:
    handler = type("PreviewJobHandler", (_Handler,), {"runtime": runtime})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _request(base: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    method = "GET" if payload is None else "POST"
    request = Request(
        f"{base}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8")
        return exc.code, json.loads(body)


def _poll(base: str, job_id: str, timeout_s: float = 20.0) -> dict:
    deadline = time.perf_counter() + timeout_s
    last: dict = {}
    while time.perf_counter() < deadline:
        status, last = _request(base, f"/api/forecasts/preview/jobs/{job_id}")
        assert status == 200
        if last["status"] != "running":
            return last
        time.sleep(0.05)
    raise AssertionError(f"preview job still running: {last}")


def test_preview_job_runs_real_solver_and_rejects_a_second_start(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    if runtime.control_engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")

    entered = Event()
    release = Event()
    real_solve = HeatingMPCController.solve_nmpc

    def _hold_during_real_solve(self, *args, **kwargs):
        entered.set()
        assert release.wait(timeout=15)
        return real_solve(self, *args, **kwargs)

    draft = {"tracking_weight": 4.0, "horizon": 2, "update_interval": 900}
    with patch.object(HeatingMPCController, "solve_nmpc", _hold_during_real_solve):
        with _server(runtime) as base:
            started = time.perf_counter()
            status, body = _request(base, "/api/forecasts/preview/jobs", draft)
            elapsed = time.perf_counter() - started
            assert status == 200
            assert elapsed < 1.0
            assert body["status"] == "running"
            job_id = body["job_id"]
            assert entered.wait(timeout=10)

            conflict_status, conflict = _request(
                base, "/api/forecasts/preview/jobs", draft
            )
            assert conflict_status == 409
            assert conflict == {
                "error": "preview_in_progress",
                "job_id": job_id,
                "status": "running",
            }
            running_status, running = _request(
                base, f"/api/forecasts/preview/jobs/{job_id}"
            )
            assert running_status == 200
            assert running == {"job_id": job_id, "status": "running"}

            release.set()
            done = _poll(base, job_id)

    assert done["status"] == "done"
    assert done["job_id"] == job_id
    assert "error" not in done
    assert "living_room" in done["result"]["rooms"]


def test_preview_job_fails_fast_when_controller_is_busy(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    assert runtime._control_lock.acquire(blocking=False)
    try:
        with _server(runtime) as base:
            started = time.perf_counter()
            status, body = _request(
                base,
                "/api/forecasts/preview/jobs",
                {"tracking_weight": 4.0},
            )
            assert status == 200
            assert body["status"] == "running"
            failed = _poll(base, body["job_id"], timeout_s=5.0)
            elapsed = time.perf_counter() - started
    finally:
        runtime._control_lock.release()
    assert elapsed < 2.0
    assert failed["status"] == "failed"
    assert failed["error"] == "controller_busy"
    assert "result" not in failed


def test_unknown_preview_job_is_json_404(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    with _server(runtime) as base:
        status, body = _request(base, "/api/forecasts/preview/jobs/missing")
    assert status == 404
    assert body == {"error": "preview_job_not_found"}


def test_synchronous_preview_endpoint_still_solves(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    if runtime.control_engine._controller is None:
        pytest.skip("MPC controller unavailable in this environment")
    with _server(runtime) as base:
        status, body = _request(
            base,
            "/api/forecasts/preview",
            {"tracking_weight": 4.0, "horizon": 2, "update_interval": 900},
        )
    assert status == 200
    assert "error" not in body
    assert "living_room" in body["rooms"]
