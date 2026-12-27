"""Exercise native admission and explicit world changes on queue transports."""

import asyncio
import json
from pathlib import Path
from runpy import run_path

import pytest

from mcbe_ws_sdk import (
    DispatchSettings,
    GatewaySettings,
    McbeServer,
    RequestClosedError,
    V2Bridge,
    WsEventType,
)
from mcbe_ws_sdk.profiles.mcbews_v2.runtime import _NEGOTIATION
from mcbe_ws_sdk.profiles.mcbews_v2.transport import fragment

from .test_admission import CountingHook, _negotiation_command
from .test_reliable_facade import (
    QueueWebSocket,
    _command_response_frame,
    _player_frame,
    _stop,
    _wait_until,
)


def test_invalid_policy_cannot_relax_admission() -> None:
    with pytest.raises(ValueError, match="v2_policy"):
        GatewaySettings(v2_policy="prefer")


async def test_required_stops_business_before_close(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(_NEGOTIATION, "refresh_ms", 10)
    closing, release = asyncio.Event(), asyncio.Event()

    class SlowClose(QueueWebSocket):
        async def close(self, code=None, reason=""):
            closing.set()
            await release.wait()
            await super().close(code, reason)

    ws, hook = SlowClose(), CountingHook()
    server = McbeServer(hook=hook)
    disconnected = []
    server.manager.event_bus.subscribe(WsEventType.DISCONNECTED, disconnected.append, weak=False)
    task = asyncio.create_task(server._on_connection(ws))
    await asyncio.wait_for(closing.wait(), 2)
    state = hook.state
    assert state and not state.ready
    await server._handle_raw(state, _player_frame("Alex", "late"))
    await server._handle_raw(state, _command_response_frame("late"))
    assert state.runtime.business.pending_count == state.pre_ready_dropped == 0
    release.set()
    await asyncio.wait_for(task, 2)
    assert disconnected == [state]
    assert hook.disconnected_count == 1 and not hook.messages
    assert (ws.close_code, ws.close_reason) == (1008, "SESSION_INVALID")


@pytest.mark.parametrize("native", [True, False])
async def test_probe_modes(tmp_path: Path, native: bool) -> None:
    module = run_path(str(Path(__file__).parents[2] / "tools/probe_native_events.py"))
    args = ["--only", "PlayerMessage,BlockBroken", "--output", str(tmp_path)]
    if native:
        args.append("--native-only")
    probe = module["Probe"](module["options"](args))
    server = probe.server()
    ws = QueueWebSocket(auto_negotiate=not native)
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await _wait_until(lambda: any(s.ready for s in probe.sessions.values()))
        session = next(iter(probe.sessions.values()))
        state = session.state
        assert state.ready and bool(state.v2_epoch) is not native
        await ws.push(_player_frame("Alex", "MCBEWS2N|old|lease"))
        await ws.push(_player_frame("MCBEWS_BRIDGE", "MCBEWS2|a.old.1|1/1|{}"))
        await ws.push(_player_frame("Alex", "hello"))
        await _wait_until(lambda: session.rows["PlayerMessage"]["count"] == 1)
        assert state.pre_ready_dropped == 0
    finally:
        await _stop(ws, task)
    assert sum("PlayerMessage" in payload for payload in ws.sent) == 1
    if native:
        assert len(ws.sent) == 3 and all("mcbews:" not in frame for frame in ws.sent)
    assert not probe.sessions and state.runtime.business.task_count == 0


async def test_optional_failure_and_disconnect_during_shared_retry() -> None:
    ws, hook = QueueWebSocket(auto_negotiate=False), CountingHook()
    server = McbeServer(
        settings=GatewaySettings(v2_policy="optional"),
        hook=hook,
        v2=V2Bridge(negotiation_timeout_seconds=0.1),
    )
    failures = []
    server.manager.event_bus.subscribe(
        WsEventType.V2_UNAVAILABLE, lambda *args: failures.append(args), weak=False
    )
    task = asyncio.create_task(server._on_connection(ws))
    await asyncio.wait_for(hook.connected.wait(), 2)
    state = hook.state
    assert state and state.ready
    for call in (server.v2.request, server.v2.notify, server.v2.stream):
        with pytest.raises(RequestClosedError, match="unavailable"):
            await call(state.id, "demo.echo", {})
    await _wait_until(lambda: bool(failures))
    assert failures == [(state, None, "NEGOTIATION_TIMEOUT")]
    assert state.ready and not ws.close_code
    retry = asyncio.create_task(server.retry_v2(state.id))
    await _wait_until(lambda: sum("MCBEWS2H" in frame for frame in ws.sent) == 2)
    await _stop(ws, task)
    with pytest.raises(RequestClosedError):
        await retry
    assert not server.v2._negotiations and not server._admissions
    assert not state.requests.pending_count


async def test_optional_new_epoch_preserves_native_work(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(_NEGOTIATION, "refresh_ms", 50)
    ws, hook = QueueWebSocket(), CountingHook()
    server = McbeServer(settings=GatewaySettings(v2_policy="optional"), hook=hook)
    epochs = []
    server.manager.event_bus.subscribe(
        WsEventType.V2_READY, lambda state, epoch: epochs.append(epoch), weak=False
    )
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await asyncio.wait_for(hook.connected.wait(), 2)
        state = hook.state
        assert state
        await _wait_until(lambda: len(epochs) == 1)
        first = server.v2.connection(state.id)
        assert first
        observed = asyncio.Event()
        await state.native_events.subscribe("BlockBroken", lambda event: observed.set())
        old = asyncio.create_task(first.request("demo.echo", {}))
        native = asyncio.create_task(state.command_client.run("list"))
        await _wait_until(lambda: any("MCBEWS2R" in p for p in ws.sent))
        with pytest.raises(RequestClosedError):
            await asyncio.wait_for(old, 1)
        assert state.ready and state.v2_epoch is None
        assert not native.done()
        second, joined = await asyncio.gather(server.retry_v2(state.id), server.retry_v2(state.id))
        assert second is joined and second.epoch != first.epoch
        server._on_session_invalid(state.id, first, "renew_ack_timeout")
        await _wait_until(lambda: state.id in server.v2._lease_acks)
        ack = server.v2._lease_acks[state.id]
        await server._handle_raw(
            state, _player_frame("MCBEWS_BRIDGE", f"MCBEWS2N|{first.epoch}|lease")
        )
        assert not ack.done()
        await ws.push(_player_frame("MCBEWS_BRIDGE", f"MCBEWS2N|{second.epoch}|lease"))
        await ws.push(json.dumps({"header": {"eventName": "BlockBroken"}, "body": {}}))
        command = next(
            json.loads(p)
            for p in ws.sent
            if json.loads(p).get("body", {}).get("commandLine") == "list"
        )
        await ws.push(_command_response_frame(command["header"]["requestId"]))
        await asyncio.wait_for(native, 1)
        await asyncio.wait_for(observed.wait(), 1)
        assert epochs == [first.epoch, second.epoch]
        assert server.v2.connection(state.id) is second
        with pytest.raises(RequestClosedError):
            await first.request("demo.echo", {})
        assert sum("BlockBroken" in p for p in ws.sent) == 1
        assert sum("mcbews:packet_v2" in p for p in ws.sent) == 1
        assert sum(_negotiation_command(p) is not None and "MCBEWS2H" in p for p in ws.sent) == 2
    finally:
        await _stop(ws, task)
    assert hook.connected_count == hook.disconnected_count == 1


async def test_disabled_command_can_await_reply_while_events_arrive() -> None:
    ws, hook = QueueWebSocket(auto_negotiate=False), CountingHook()
    server = McbeServer(settings=GatewaySettings(v2_policy="disabled"), hook=hook)
    seen, replied = asyncio.Event(), asyncio.Event()

    async def command(state, event):
        response = await state.command_client.run("list")
        assert response.body["statusCode"] == 0
        replied.set()

    hook.on_player = command
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await asyncio.wait_for(hook.connected.wait(), 2)
        state = hook.state
        await state.native_events.subscribe("BlockBroken", lambda event: seen.set())
        await ws.push(_player_frame("Alex", "list"))
        await _wait_until(lambda: len(ws.sent) == 4)
        request_id = json.loads(ws.sent[-1])["header"]["requestId"]
        await ws.push(json.dumps({"header": {"eventName": "BlockBroken"}, "body": {}}))
        await asyncio.wait_for(seen.wait(), 1)
        await ws.push(_command_response_frame(request_id))
        await asyncio.wait_for(replied.wait(), 1)
    finally:
        await _stop(ws, task)
    assert state.requests.pending_count == 0


async def test_optional_retry_is_connection_local() -> None:
    server = McbeServer(settings=GatewaySettings(v2_policy="optional"))
    left, right = QueueWebSocket(), QueueWebSocket(auto_negotiate=False)
    one = asyncio.create_task(server._on_connection(left))
    await _wait_until(lambda: any(s.v2_epoch for s in server.manager.all_connections()))
    first = server.manager.all_connections()[0]
    active = server.v2.connection(first.id)
    two = asyncio.create_task(server._on_connection(right))
    try:
        await _wait_until(lambda: any("MCBEWS2H" in p for p in right.sent))
        other = next(s for s in server.manager.all_connections() if s is not first)
        parts = _negotiation_command(right.sent[-1])
        await right.push(_player_frame("MCBEWS_BRIDGE", f"MCBEWS2N|{parts[1]}|-|busy"))
        await _wait_until(lambda: server._admissions[other.id].done())
        right.auto_negotiate = True
        assert await server.retry_v2(other.id) is not active
        assert await server.retry_v2(first.id) is active
        assert sum("MCBEWS2H" in p for p in left.sent) == 1
    finally:
        await asyncio.gather(_stop(left, one), _stop(right, two))


async def test_raw_backpressure_does_not_drop_lifecycle_events() -> None:
    hook, ws = CountingHook(), QueueWebSocket()
    settings = GatewaySettings(dispatch=DispatchSettings(event_queue_maxsize=1))
    server = McbeServer(settings=settings, hook=hook)
    events = []

    async def blocked(*args):
        await asyncio.Event().wait()

    bus = server.manager.event_bus
    bus.subscribe(WsEventType.RAW_OUTBOUND, blocked)
    for event in (WsEventType.CONNECTED, WsEventType.V2_READY, WsEventType.DISCONNECTED):
        bus.subscribe(event, lambda *args, e=event: events.append(e), weak=False)
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await asyncio.wait_for(hook.connected.wait(), 2)
        await _wait_until(lambda: len(events) == 2)
    finally:
        await _stop(ws, task)
    assert events == [WsEventType.CONNECTED, WsEventType.V2_READY, WsEventType.DISCONNECTED]


async def test_optional_ready_reply_cannot_bypass_blocked_confirmation() -> None:
    hook, ws = CountingHook(), QueueWebSocket()
    server = McbeServer(
        settings=GatewaySettings(v2_policy="optional"),
        hook=hook,
        v2=V2Bridge(negotiation_timeout_seconds=0.1),
    )
    blocked, release = asyncio.Event(), asyncio.Event()

    async def hold_confirm(payload):
        if "MCBEWS2C" in payload:
            blocked.set()
            await release.wait()

    ws.on_send = hold_confirm
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await asyncio.wait_for(blocked.wait(), 1)
        state = hook.state
        await _wait_until(lambda: not state.requests.pending_count)
        assert server.v2.connection(state.id) is None
        with pytest.raises(RequestClosedError, match="unavailable"):
            await server.v2.request(state.id, "demo.echo", {})
        await _wait_until(lambda: server._admissions[state.id].done())
        assert state.ready and state.v2_epoch is None
    finally:
        release.set()
        await _stop(ws, task)


async def test_retirement_cancels_old_handlers_and_notification_fragments() -> None:
    hook, ws = CountingHook(), QueueWebSocket()
    server = McbeServer(settings=GatewaySettings(v2_policy="optional"), hook=hook)
    started, cleaned = asyncio.Event(), asyncio.Event()
    sending, release = asyncio.Event(), asyncio.Event()
    authorized = set()
    calls = []

    async def handler(name, params, context):
        # Authorize the endpoint, not just the transport ID.
        if context.client in authorized:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cleaned.set()
        calls.append(context.client)
        return {}

    async def block_first(payload):
        if "mcbews:packet_v2" in payload:
            sending.set()
            await release.wait()

    async def incoming(endpoint):
        message = {"v": "MCBEWS/2", "kind": "notification", "method": "notice", "params": {}}
        for frame in fragment(message, f"a.{endpoint.epoch}.1", "up"):
            await ws.push(_player_frame("MCBEWS_BRIDGE", frame))

    server.v2.registry.register("notice", handler)
    ws.on_send = block_first
    task = asyncio.create_task(server._on_connection(ws))
    try:
        await asyncio.wait_for(hook.connected.wait(), 2)
        state = hook.state
        first = await server.retry_v2(state.id)
        authorized.add(first)
        await incoming(first)
        await asyncio.wait_for(started.wait(), 1)
        notification = asyncio.create_task(first.notify("demo.echo", {"data": "x" * 2000}))
        await asyncio.wait_for(sending.wait(), 1)
        first.close()
        assert state.ready and state.v2_epoch is None
        with pytest.raises(RequestClosedError):
            await asyncio.wait_for(notification, 1)
        release.set()
        second = await server.retry_v2(state.id)
        assert cleaned.is_set() and second not in authorized
        await incoming(second)
        await _wait_until(lambda: bool(calls))
        assert calls == [second]
        assert sum("mcbews:packet_v2" in p for p in ws.sent) == 1
    finally:
        release.set()
        await _stop(ws, task)
