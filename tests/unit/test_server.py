"""Server lifetime, protocol routing and sink delivery."""

from __future__ import annotations

import asyncio
import json
import shutil
import ssl
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import websockets
from structlog.testing import capture_logs
from websockets.exceptions import InvalidMessage

from mcbe_ws_sdk.config import DispatchSettings, GatewaySettings, WebsocketTransportConfig
from mcbe_ws_sdk.errors import ServerLifecycleError
from mcbe_ws_sdk.gateway.connection import ConnectionState
from mcbe_ws_sdk.gateway.events import WsEventType
from mcbe_ws_sdk.gateway.messages import OutboundText, SystemNotification
from mcbe_ws_sdk.gateway.sink import DefaultResponseSink, ResponseKind, RouteEnvelope
from mcbe_ws_sdk.protocol.minecraft import (
    MinecraftCommandResponse,
    MinecraftErrorFrame,
    PlayerMessageEvent,
)
from mcbe_ws_sdk.server import McbeServer

from .test_reliable_facade import (
    QueueWebSocket,
    RecordingHook,
    _command_response_frame,
    _error_frame,
    _player_frame,
    _stop,
    _wait_until,
)


class RecordingSink(DefaultResponseSink):
    def __init__(self) -> None:
        self.envelopes: list[tuple[UUID, RouteEnvelope]] = []

    async def on_outbound_text(self, state: ConnectionState, message: OutboundText) -> None:
        self.envelopes.append((state.id, RouteEnvelope(ResponseKind.OUTBOUND_TEXT, message)))

    async def on_system_notification(
        self,
        state: ConnectionState,
        note: SystemNotification,
    ) -> None:
        self.envelopes.append((state.id, RouteEnvelope(ResponseKind.SYSTEM_NOTIFICATION, note)))


async def _send_noop(payload: str) -> None:
    return None


@pytest.mark.parametrize(
    ("raw", "warning"),
    [
        (_player_frame("Alice", "hello"), None),
        (b'{"missing":', "invalid_json"),
        (b"null", "non_object_frame_dropped"),
    ],
)
async def test_inbound_parses_once_and_observers_get_original_frame(
    monkeypatch: pytest.MonkeyPatch, raw: str | bytes, warning: str | None
) -> None:
    server = McbeServer()
    state = ConnectionState(ready=True)
    observed: list[tuple[ConnectionState, str | bytes]] = []
    decoded: list[str | bytes] = []

    def loads(value: str | bytes) -> Any:
        decoded.append(value)
        return json.loads(value)

    server.manager.event_bus.subscribe(
        WsEventType.RAW_INBOUND, lambda state, raw: observed.append((state, raw)), weak=False
    )
    monkeypatch.setattr("mcbe_ws_sdk.server.json", SimpleNamespace(loads=loads))
    with capture_logs() as logs:
        await server._handle_raw(state, raw)

    assert decoded == [raw]
    assert observed == [(state, raw)]
    assert [log["event"] for log in logs] == ([] if warning is None else [warning])


@pytest.mark.asyncio
async def test_run_lifetime_stop_unwinds_and_clears_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered = asyncio.Event()

    class FakeServerContext:
        async def __aenter__(self) -> FakeServerContext:
            entered.set()
            return self

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

    def fake_serve(handler: object, host: str, port: int, **kwargs: object) -> FakeServerContext:
        return FakeServerContext()

    monkeypatch.setattr("mcbe_ws_sdk.server.websockets.serve", fake_serve)
    server = McbeServer(hook=RecordingHook(), sink=RecordingSink())
    task = asyncio.create_task(server.run_lifetime(host="127.0.0.1", port=0))
    await asyncio.wait_for(entered.wait(), timeout=2.0)
    assert server._server is not None

    await server.stop()
    await asyncio.wait_for(task, timeout=2.0)
    assert server._server is None
    assert server.manager.connection_count == 0


@pytest.mark.asyncio
async def test_run_lifetime_enter_failure_cleans_manager_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enter_error = LookupError("serve enter failed")

    class FailingServerContext:
        async def __aenter__(self) -> object:
            raise enter_error

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

    monkeypatch.setattr(
        "mcbe_ws_sdk.server.websockets.serve",
        lambda handler, host, port, **kwargs: FailingServerContext(),
    )
    server = McbeServer(hook=RecordingHook(), sink=RecordingSink())
    connection_id = UUID(int=10)
    await server.manager.create_connection(connection_id=connection_id, send_payload=_send_noop)
    assert server.manager._sender_tasks[connection_id].done() is False

    try:
        with pytest.raises(LookupError, match="serve enter failed") as exc_info:
            await server.run_lifetime(host="127.0.0.1", port=0)
        assert exc_info.value is enter_error
        assert server.manager.connection_count == 0
        assert server.manager._sender_tasks == {}
        assert server._server is None
    finally:
        await server.manager.shutdown_all()


@pytest.mark.asyncio
async def test_run_lifetime_passes_transport_options_to_serve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = GatewaySettings(
        websocket=WebsocketTransportConfig(
            host="127.0.0.1",
            port=8765,
            ping_interval=11.0,
            ping_timeout=7.0,
            close_timeout=5.0,
            max_size=4096,
            max_queue=9,
        )
    )
    server = McbeServer(settings=settings, hook=RecordingHook(), sink=RecordingSink())
    captured: dict[str, Any] = {}

    class FakeServerContext:
        sockets = [object()]

        async def __aenter__(self) -> FakeServerContext:
            return self

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

    def fake_serve(handler: Any, host: str, port: int, **kwargs: Any) -> FakeServerContext:
        captured["handler"] = handler
        captured["host"] = host
        captured["port"] = port
        captured["kwargs"] = kwargs
        return FakeServerContext()

    monkeypatch.setattr("mcbe_ws_sdk.server.websockets.serve", fake_serve)
    task = asyncio.create_task(server.run_lifetime())
    await asyncio.sleep(0)
    await server.stop()
    await asyncio.wait_for(task, timeout=2.0)

    assert captured["handler"] == server._on_connection
    assert captured["host"] == "127.0.0.1"
    assert captured["port"] == 8765
    assert captured["kwargs"] == {
        "ping_interval": 11.0,
        "ping_timeout": 7.0,
        "close_timeout": 5.0,
        "max_size": 4096,
        "max_queue": 9,
        "ssl": None,
    }


@pytest.fixture
def tls_certificate(tmp_path: Path) -> tuple[Path, Path]:
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("openssl CLI is needed to generate a throwaway TLS certificate")
    cert = tmp_path / "server.pem"
    key = tmp_path / "server.key"
    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=DNS:localhost",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
        timeout=10,
    )
    return cert, key


@pytest.mark.parametrize("tls", [False, True], ids=["ws-default", "wss"])
async def test_listener_uses_configured_transport(
    tls: bool, request: pytest.FixtureRequest
) -> None:
    if tls:
        cert, key = request.getfixturevalue("tls_certificate")
        tls_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls_context.load_cert_chain(cert, key)
        server = McbeServer(
            settings=GatewaySettings(websocket=WebsocketTransportConfig(ssl_context=tls_context))
        )
    else:
        server = McbeServer()

    task = asyncio.create_task(server.run_lifetime(host="127.0.0.1", port=0))
    try:
        await _wait_until(lambda: server._server is not None or task.done())
        if task.done():
            await task
        port = server._server.sockets[0].getsockname()[1]
        address = f"127.0.0.1:{port}"

        if tls:
            with pytest.raises((OSError, InvalidMessage)):
                async with websockets.connect(f"ws://{address}", open_timeout=2):
                    pytest.fail("TLS listener accepted a plaintext connection")
            with pytest.raises(ssl.SSLCertVerificationError):
                async with websockets.connect(f"wss://{address}", open_timeout=2):
                    pytest.fail("client accepted an untrusted certificate")
            client_config = {
                "ssl": ssl.create_default_context(cafile=str(cert)),
                "server_hostname": "localhost",
            }
        else:
            client_config = {}

        scheme = "wss" if tls else "ws"
        async with websockets.connect(
            f"{scheme}://{address}", open_timeout=2, **client_config
        ) as peer:
            assert await asyncio.wait_for(peer.recv(), timeout=2) == '{"Result":"true"}'
    finally:
        await server.stop()
        await asyncio.wait_for(task, timeout=2)
    assert server.manager.connection_count == 0


@pytest.mark.asyncio
async def test_lifetime_is_single_use(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeServerContext:
        async def __aenter__(self) -> object:
            return object()

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

    monkeypatch.setattr(
        "mcbe_ws_sdk.server.websockets.serve",
        lambda handler, host, port, **kwargs: FakeServerContext(),
    )
    server = McbeServer()
    await server.stop()
    await server.run_lifetime(host="127.0.0.1", port=0)
    with pytest.raises(ServerLifecycleError, match="single-use"):
        await server.run_lifetime(host="127.0.0.1", port=0)


@pytest.mark.asyncio
async def test_connection_emits_connected_after_handshake_and_disconnects() -> None:
    hook = RecordingHook()
    server = McbeServer(hook=hook, sink=RecordingSink())
    connected: list[UUID] = []
    disconnected: list[UUID] = []
    server.manager.event_bus.subscribe(
        WsEventType.CONNECTED, lambda state: connected.append(state.id), weak=False
    )
    server.manager.event_bus.subscribe(
        WsEventType.DISCONNECTED, lambda state: disconnected.append(state.id), weak=False
    )

    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    await _stop(websocket, task)

    assert hook.state is not None
    assert connected == [hook.state.id]
    assert disconnected == [hook.state.id]
    assert hook.connected.is_set()
    assert hook.disconnected.is_set()
    assert server.manager.connection_count == 0
    assert websocket.sent[0] == '{"Result":"true"}'
    assert json.loads(websocket.sent[1])["header"]["messagePurpose"] == "subscribe"


@pytest.mark.asyncio
async def test_command_response_and_error_call_hooks() -> None:
    hook = RecordingHook()
    seen_errors: list[tuple[ConnectionState, MinecraftErrorFrame]] = []
    seen_responses: list[tuple[ConnectionState, MinecraftCommandResponse]] = []

    async def on_error(state: ConnectionState, event: MinecraftErrorFrame) -> None:
        seen_errors.append((state, event))

    async def on_response(state: ConnectionState, event: MinecraftCommandResponse) -> None:
        seen_responses.append((state, event))

    server = McbeServer(hook=hook, sink=RecordingSink())
    server.manager.event_bus.subscribe(WsEventType.ERROR, on_error, weak=False)
    server.manager.event_bus.subscribe(WsEventType.COMMAND_RESPONSE, on_response, weak=False)

    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    try:
        await websocket.push(_error_frame("err-1"))
        await websocket.push(_command_response_frame("req-1"))
        await asyncio.wait_for(hook.error_seen.wait(), 2)
        for _ in range(100):
            if seen_responses:
                break
            await asyncio.sleep(0.01)
        assert seen_errors[0][1].request_id == "err-1"
        assert seen_responses[0][1].request_id == "req-1"
    finally:
        await _stop(websocket, task)


@pytest.mark.asyncio
async def test_player_message_reaches_hook_with_parsed_command() -> None:
    from mcbe_ws_sdk.command import CommandRegistry

    hook = RecordingHook()
    server = McbeServer(
        hook=hook,
        sink=RecordingSink(),
        registry=CommandRegistry({"#x": "demo"}),
    )
    parsed: list[object | None] = []
    original = hook.on_player

    async def record(state: ConnectionState, event: PlayerMessageEvent) -> None:
        parsed.append(server.handler.parse_typed_command(event.message))
        if original is not None:
            await original(state, event)

    hook.on_player = record
    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    try:
        await websocket.push(_player_frame("Alice", "hello world"))
        await websocket.push(_player_frame("Alice", "#x payload"))
        for _ in range(100):
            if len(hook.messages) == 2:
                break
            await asyncio.sleep(0.01)
        assert [event.message for event in hook.messages] == ["hello world", "#x payload"]
        assert parsed[0] is None
        assert parsed[1] is not None
    finally:
        await _stop(websocket, task)


@pytest.mark.asyncio
async def test_raw_outbound_event_includes_state() -> None:
    seen: list[tuple[ConnectionState, str]] = []

    async def on_outbound(state: ConnectionState, payload: str) -> None:
        seen.append((state, payload))

    hook = RecordingHook()
    server = McbeServer(hook=hook, sink=RecordingSink())
    server.manager.event_bus.subscribe(WsEventType.RAW_OUTBOUND, on_outbound, weak=False)
    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    await _stop(websocket, task)

    assert seen
    assert any(payload == '{"Result":"true"}' for _, payload in seen)
    assert all(state is not None for state, _ in seen)


@pytest.mark.asyncio
async def test_sink_receives_outbound_text() -> None:
    sink = RecordingSink()
    server = McbeServer(hook=RecordingHook(), sink=sink)
    state = await server.manager.create_connection(
        connection_id=uuid4(),
        send_payload=_send_noop,
    )
    assert state.response_queue is not None

    message = OutboundText(content="hello world", sequence=1)
    await state.response_queue.put(message)
    for _ in range(30):
        await asyncio.sleep(0.01)
        if len(sink.envelopes) == 1:
            break

    assert len(sink.envelopes) == 1
    envelope = sink.envelopes[0][1]
    assert envelope.kind is ResponseKind.OUTBOUND_TEXT
    assert isinstance(envelope.payload, OutboundText)
    assert envelope.payload.content == "hello world"

    await server.manager.drop_connection(state.id)
    assert state.id not in server.manager._sender_tasks


def test_default_wiring() -> None:
    server = McbeServer()
    assert isinstance(server.manager.sink, DefaultResponseSink)
    assert server.handler.command_registry.list_all_commands() == []
    assert server.v2 is not None


@pytest.mark.asyncio
async def test_observation_lane_skips_events_without_subscribers() -> None:
    """A host that subscribes to nothing must not load the observation lane.

    Every inbound and outbound frame reaches ``_emit_event``. Submitting no-op
    work for each of them filled the serialised lane's queue during a frame
    burst, so the overflow warnings appeared even though no subscriber existed.
    """
    server = McbeServer(hook=RecordingHook(), sink=RecordingSink())
    state = await server.manager.create_connection(send_payload=_send_noop)
    server._install_tracking(state, _send_noop)
    state.ready = True
    assert state.runtime is not None
    events = state.runtime.events

    for _ in range(600):
        await server._emit_event(state, WsEventType.RAW_INBOUND, state, "{}")
        await server._emit_event(state, WsEventType.COMMAND_RESPONSE, state, "{}")

    assert events.pending_count == 0
    assert events.rejected_count == 0
    assert events.active_count == 0

    await server.manager.drop_connection(state.id)


@pytest.mark.asyncio
async def test_observation_lane_still_delivers_to_subscribers() -> None:
    """The subscriber guard must not suppress events that someone awaits."""
    seen: list[str] = []

    async def on_inbound(state: ConnectionState, raw: str) -> None:
        seen.append(raw)

    server = McbeServer(hook=RecordingHook(), sink=RecordingSink())
    server.manager.event_bus.subscribe(WsEventType.RAW_INBOUND, on_inbound, weak=False)
    state = await server.manager.create_connection(send_payload=_send_noop)
    server._install_tracking(state, _send_noop)
    state.ready = True
    assert state.runtime is not None

    await server._emit_event(state, WsEventType.RAW_INBOUND, state, "frame-1")
    for _ in range(200):
        await asyncio.sleep(0)
        if seen:
            break

    assert seen == ["frame-1"]

    await server.manager.drop_connection(state.id)


@pytest.mark.asyncio
async def test_native_event_without_listeners_skips_observer_lane() -> None:
    """``notify`` cannot reach anyone without a registration, so skip the submit."""
    server = McbeServer(hook=RecordingHook(), sink=RecordingSink())
    state = await server.manager.create_connection(send_payload=_send_noop)
    server._install_tracking(state, _send_noop)
    state.ready = True
    assert state.runtime is not None
    events = state.runtime.events

    packet = {
        "header": {"messagePurpose": "event", "eventName": "ItemUse"},
        "body": {"item": "minecraft:stone"},
    }
    for _ in range(600):
        await server._dispatch_native_event(state, packet)

    assert events.pending_count == 0
    assert events.rejected_count == 0

    await server.manager.drop_connection(state.id)


def test_event_queue_absorbs_a_frame_burst() -> None:
    """The serialised lane needs room for a whole burst, not a steady trickle."""
    assert DispatchSettings().event_queue_maxsize == 1024
