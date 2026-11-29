"""MCBEWS/2 messages cross the server's live connection boundary."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest

from mcbe_ws_sdk.capability import CapabilityRegistry
from mcbe_ws_sdk.config import GatewaySettings
from mcbe_ws_sdk.errors import (
    RemoteCallError,
    RequestClosedError,
    RequestTimeoutError,
    SendClosedError,
)
from mcbe_ws_sdk.gateway.connection import ConnectionState
from mcbe_ws_sdk.profiles.mcbews_v2.runtime import NegotiationError, V2Bridge
from mcbe_ws_sdk.profiles.mcbews_v2.streams import StreamRegistry
from mcbe_ws_sdk.profiles.mcbews_v2.transport import COMMAND_PREFIX, ReassemblyPool, fragment
from mcbe_ws_sdk.protocol.minecraft import PlayerMessageEvent
from mcbe_ws_sdk.server import McbeServer
from mcbe_ws_sdk.tracing import current_trace

from .test_reliable_facade import QueueWebSocket, RecordingHook, _player_frame, _stop
from .v2_live_runner import baseline_peer, start_live_router


@pytest.mark.parametrize("metadata_selected", [False, True])
@pytest.mark.asyncio
async def test_managed_player_calls_inherit_trace_only_when_selected(
    metadata_selected: bool,
) -> None:
    features = "notifications/1,stream/1" + (",metadata/1" if metadata_selected else "")
    bridge = V2Bridge()
    hook = RecordingHook()
    websocket = QueueWebSocket(features=features)
    server = McbeServer(v2=bridge, hook=hook)
    completion: asyncio.Future[tuple[str | None, list[str]]] = (
        asyncio.get_running_loop().create_future()
    )
    downlink = ReassemblyPool()
    carrier_frames = 0
    received: list[dict[str, Any]] = []

    async def send(payload: str) -> None:
        nonlocal carrier_frames
        command = json.loads(payload).get("body", {}).get("commandLine", "")
        if not command.startswith(COMMAND_PREFIX):
            return
        carrier_frames += 1
        message = downlink.receive("conn", "server", command[len(COMMAND_PREFIX) :], "down")
        if message is None:
            return
        received.append(message)
        epoch = message["id"].split(".")[1] if "id" in message else ""
        if message["kind"] == "request":
            reply = {"kind": "response", "result": message["params"]}
        elif message["kind"] == "stream_open":
            reply = {"kind": "stream_end", "seq": 0}
        else:
            return
        for frame in fragment(
            {"v": "MCBEWS/2", "id": message["id"], **reply}, f"a.{epoch}.{len(received)}", "up"
        ):
            await websocket.push(_player_frame("MCBEWS_BRIDGE", frame))

    async def on_player(state: ConnectionState, _event: PlayerMessageEvent) -> None:
        try:
            trace_id = current_trace().trace_id
            if not metadata_selected:
                for call in (bridge.request, bridge.notify, bridge.stream):
                    for options in (
                        {"metadata": {}},
                        {"trace_id": "explicit_trace"},
                        {"require": {"metadata/1"}},
                    ):
                        with pytest.raises(NegotiationError, match="metadata/1") as failure:
                            await call(state.id, "echo", {}, **options)
                        assert failure.value.reason == "UNSUPPORTED_PROTOCOL"
                assert carrier_frames == 0
            assert (await bridge.request(state.id, "echo", {"value": 42}))["result"] == {
                "value": 42
            }
            await bridge.notify(state.id, "notice", {})
            stream = await bridge.stream(state.id, "items", {})
            assert [item async for item in stream] == []
        except (Exception, pytest.fail.Exception) as exc:
            completion.set_exception(exc)
        else:
            completion.set_result((trace_id, [message["kind"] for message in received]))

    hook.on_player = on_player
    websocket.on_send = send
    task = asyncio.create_task(server._on_connection(websocket))
    try:
        await asyncio.wait_for(hook.connected.wait(), 2)
        await websocket.push(_player_frame("Alice", "!probe"))
        trace_id, kinds = await asyncio.wait_for(completion, 2)
        assert trace_id
        assert kinds == ["request", "notification", "stream_open"]
        expected_meta = {"sdk.trace_id": trace_id} if metadata_selected else {}
        assert all(message["meta"] == expected_meta for message in received)
        assert "id" not in received[1]
    finally:
        await _stop(websocket, task)


@pytest.mark.parametrize("invalid", ["hello world", "1starts", "玩家", "echo\n", "x" * 65])
def test_v2_registration_rejects_invalid_names_without_changing_generic_registries(
    invalid: str,
) -> None:
    bridge = V2Bridge()

    def ordinary(*_args: Any) -> dict[str, bool]:
        return {"ok": True}

    async def stream(*_args: Any) -> AsyncIterator[str]:
        yield "item"

    with pytest.raises(ValueError, match="MCBEWS/2 method name") as capability_failure:
        bridge.registry.register(invalid, ordinary, replace=True)
    assert repr(invalid) in str(capability_failure.value)
    assert invalid not in bridge.registry
    with pytest.raises(ValueError, match="MCBEWS/2 method name") as stream_failure:
        bridge.streams.register(invalid, stream)
    assert repr(invalid) in str(stream_failure.value)
    assert bridge.streams.get(invalid) is None

    generic = CapabilityRegistry()
    assert generic.register(invalid, ordinary).name == invalid
    assert StreamRegistry().register(invalid, stream).name == invalid

    valid = "A0._:-" + "x" * 58
    original = bridge.registry.register(valid, ordinary)
    assert valid in bridge.registry
    replacement = bridge.registry.register(valid, ordinary, replace=True)
    assert not bridge.registry.unregister(original)
    assert bridge.registry.unregister(replacement)
    assert valid not in bridge.registry

    producer = bridge.streams.register(valid, stream)
    assert bridge.streams.get(valid) is stream
    assert bridge.streams.unregister(producer)
    replacement_producer = bridge.streams.register(valid, stream)
    assert not bridge.streams.unregister(producer)
    assert bridge.streams.unregister(replacement_producer)


@pytest.mark.asyncio
async def test_server_pairs_v2_reply_and_dispatches_reverse_request() -> None:
    bridge = V2Bridge()
    hook = RecordingHook()
    server = McbeServer(v2=bridge, hook=hook, settings=GatewaySettings())
    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    assert hook.state is not None
    endpoint = bridge.connection(hook.state.id)
    assert endpoint is not None
    epoch = endpoint.epoch
    received: list[dict[str, Any]] = []
    downlink = ReassemblyPool()
    done = asyncio.Event()
    metadata = {"extension": {"items": [None, "玩家", {"flag": True}]}}

    async def answer(_name: str, payload: dict[str, Any], context: Any) -> dict[str, Any]:
        assert context.metadata == metadata
        assert context.caller == "MCBEWS_BRIDGE"
        return {"echo": payload}

    bridge.registry.register("reverse", answer)

    async def on_send(payload: str) -> None:
        packet = json.loads(payload)
        command = packet.get("body", {}).get("commandLine", "")
        if not command.startswith(COMMAND_PREFIX):
            return
        message = downlink.receive("conn", "server", command[len(COMMAND_PREFIX) :], "down")
        if message is None:
            return
        received.append(message)
        if message["kind"] == "request":
            response = {
                "v": "MCBEWS/2",
                "kind": "response",
                "id": message["id"],
                "meta": message["meta"],
            }
            if message["method"] == "error":
                response["error"] = {
                    "code": "INVALID_PARAMS",
                    "message": "unexpected target",
                    "data": {"fields": ["target", None, 2]},
                }
            else:
                response["result"] = message["params"]
            for frame in fragment(response, f"a.{epoch}.{len(received) + 10}", "up"):
                await websocket.push(_player_frame("MCBEWS_BRIDGE", frame))
        else:
            done.set()

    websocket.on_send = on_send
    try:
        response = await asyncio.wait_for(
            endpoint.request("echo", {"value": "hello"}, metadata=metadata, trace_id="trace_1"), 2
        )
        assert response["result"] == {"value": "hello"}
        assert response["meta"] == {**metadata, "sdk.trace_id": "trace_1"}
        with pytest.raises(RemoteCallError, match="INVALID_PARAMS.*unexpected target") as failure:
            await endpoint.request("error", {})
        assert failure.value.request_id == received[-1]["id"]
        assert failure.value.code == "INVALID_PARAMS"
        assert failure.value.message == "unexpected target"
        assert failure.value.data == {"fields": ["target", None, 2]}
        request = {
            "v": "MCBEWS/2",
            "kind": "request",
            "id": f"a.{epoch}.2",
            "method": "reverse",
            "params": {"value": 7},
            "meta": metadata,
        }
        for frame in fragment(request, f"a.{epoch}.3", "up"):
            await websocket.push(_player_frame("MCBEWS_BRIDGE", frame))
        await asyncio.wait_for(done.wait(), 2)
        assert received[-1]["result"] == {"echo": {"value": 7}}
        assert received[-1]["meta"] == metadata
    finally:
        await _stop(websocket, task)


@pytest.mark.asyncio
async def test_node_addon_router_and_server_exchange_nested_calls_and_notifications() -> None:
    process = await start_live_router()
    assert process.stdin is not None and process.stdout is not None
    bridge = V2Bridge(timeout_seconds=2)
    hook = RecordingHook()
    server = McbeServer(v2=bridge, hook=hook, settings=GatewaySettings())
    websocket = QueueWebSocket(auto_negotiate=False)
    task = asyncio.create_task(server._on_connection(websocket))
    events: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    notices: asyncio.Queue[tuple[dict[str, Any], dict[str, Any]]] = asyncio.Queue()

    async def write(item: dict[str, Any]) -> None:
        assert process.stdin is not None
        process.stdin.write((json.dumps(item, ensure_ascii=False) + "\n").encode())
        await process.stdin.drain()

    async def send(payload: str) -> None:
        command = json.loads(payload).get("body", {}).get("commandLine", "")
        hello = "scriptevent mcbews:negotiate_v2 "
        if command.startswith(hello):
            await write({"op": "hello", "frame": command[len(hello) :]})
        elif command.startswith(COMMAND_PREFIX):
            await write({"op": "frame", "frame": command[len(COMMAND_PREFIX) :]})

    async def read_node() -> None:
        assert process.stdout is not None
        while line := await process.stdout.readline():
            event = json.loads(line)
            if event["type"] == "frame":
                await websocket.push(_player_frame("MCBEWS_BRIDGE", event["frame"]))
            else:
                await events.put(event)

    async def echo(_name: str, payload: dict[str, Any], context: Any) -> dict[str, Any]:
        return {"payload": payload, "metadata": context.metadata, "caller": context.caller}

    bridge.registry.register("py.echo", echo)
    bridge.registry.register("py.concurrent", echo)

    async def cycle(_name: str, payload: dict[str, Any], context: Any) -> dict[str, Any]:
        await context.client.request("ts.cycle", payload)
        return {}

    bridge.registry.register("py.cycle", cycle)

    async def notice(_name: str, payload: dict[str, Any], context: Any) -> dict[str, Any]:
        await notices.put((payload, dict(context.metadata)))
        return {}

    bridge.registry.register("py.notice", notice)
    websocket.on_send = send
    reader = asyncio.create_task(read_node())
    await asyncio.wait_for(hook.connected.wait(), 2)
    assert hook.state is not None
    endpoint = bridge.connection(hook.state.id)
    assert endpoint is not None
    assert (await bridge.ready(hook.state.id)).endpoint is endpoint
    meta = {"custom": {"nested": ["玩家", None, True]}}
    try:
        await write(
            {
                "op": "request",
                "key": "reverse",
                "method": "py.concurrent",
                "params": {"from": "addon"},
                "options": {"metadata": meta, "traceId": "same_trace"},
            }
        )
        response = await asyncio.wait_for(
            endpoint.request(
                "ts.reverse", {"from": "python"}, metadata=meta, trace_id="same_trace"
            ),
            5,
        )
        assert response["meta"] == {**meta, "sdk.trace_id": "same_trace"}
        nested = response["result"]["response"]
        assert nested["result"]["payload"] == {"from": "python"}
        assert nested["result"]["caller"] == "MCBEWS_BRIDGE"
        assert nested["meta"]["sdk.trace_id"] == "same_trace"
        event = await asyncio.wait_for(events.get(), 5)
        assert event["type"] == "result" and event["key"] == "reverse"
        assert event["message"]["result"]["metadata"] == {**meta, "sdk.trace_id": "same_trace"}
        with pytest.raises(RemoteCallError) as failure:
            await asyncio.wait_for(endpoint.request("ts.cycle", {}), 5)
        assert failure.value.code == "HANDLER_FAILED"
        assert hook.state.requests is not None
        pending_before = hook.state.requests.pending_count
        if baseline_peer():
            await endpoint.notify(
                "ts.notice", {"hello": "world"}, metadata=meta, trace_id="notice_trace"
            )
        else:
            await bridge.notify(
                hook.state.id,
                "ts.notice",
                {"hello": "world"},
                metadata=meta,
                trace_id="notice_trace",
            )
        assert hook.state.requests.pending_count == pending_before
        notice_event = await asyncio.wait_for(events.get(), 5)
        assert notice_event == {
            "type": "notification",
            "payload": {"hello": "world"},
            "metadata": {**meta, "sdk.trace_id": "notice_trace"},
        }
        await write(
            {
                "op": "notify",
                "key": "notice",
                "method": "py.notice",
                "params": {"from": "addon"},
                "options": {"metadata": meta},
            }
        )
        assert await asyncio.wait_for(notices.get(), 5) == ({"from": "addon"}, meta)
        assert await asyncio.wait_for(events.get(), 5) == {
            "type": "notify-sent",
            "key": "notice",
            "waiters": [0, 0, 0],
        }
        with pytest.raises(RemoteCallError) as missing:
            await endpoint.request("ts.missing", {})
        assert missing.value.code == "UNSUPPORTED_METHOD"
        if baseline_peer() != "python":
            assert missing.value.data is None
        await write({"op": "request", "key": "missing", "method": "py.missing", "params": {}})
        event = await asyncio.wait_for(events.get(), 5)
        assert event["type"] == "error" and event["key"] == "missing"
        assert "UNSUPPORTED_METHOD" in event["message"]
    finally:
        await _stop(websocket, task)
        await write({"op": "close"})
        process.stdin.close()
        await asyncio.wait_for(process.wait(), 5)
        await reader


@pytest.mark.asyncio
async def test_pending_cleanup_on_encode_timeout_cancel_and_disconnect() -> None:
    bridge = V2Bridge(timeout_seconds=0.05)
    hook = RecordingHook()
    server = McbeServer(v2=bridge, hook=hook, settings=GatewaySettings())
    websocket = QueueWebSocket()
    task = asyncio.create_task(server._on_connection(websocket))
    await asyncio.wait_for(hook.connected.wait(), 2)
    assert hook.state is not None and hook.state.requests is not None
    endpoint = bridge.connection(hook.state.id)
    assert endpoint is not None
    try:
        with pytest.raises(ValueError, match="reserved"):
            await endpoint.request("echo", {}, metadata={"sdk.identity": {"admin": True}})
        assert hook.state.requests.pending_count == 0
        with pytest.raises(RequestTimeoutError):
            await endpoint.request("echo", {})
        assert hook.state.requests.pending_count == 0
        pending = asyncio.create_task(endpoint.request("echo", {}))
        await asyncio.sleep(0)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert hook.state.requests.pending_count == 0
        pending = asyncio.create_task(endpoint.request("echo", {}))
        while hook.state.requests.pending_count == 0:
            await asyncio.sleep(0)
        await _stop(websocket, task)
        with pytest.raises((RequestClosedError, SendClosedError)):
            await pending
        assert hook.state.requests.pending_count == 0
        assert bridge.pool.stats["bytes"] == 0
    finally:
        if not task.done():
            await _stop(websocket, task)


@pytest.mark.asyncio
async def test_connections_share_pool_and_release_independently() -> None:
    bridge = V2Bridge()
    connected: asyncio.Queue[ConnectionState] = asyncio.Queue()

    class Hook(RecordingHook):
        async def on_connected(self, state: ConnectionState) -> None:
            await connected.put(state)

    server = McbeServer(v2=bridge, hook=Hook(), settings=GatewaySettings())
    first_socket, second_socket = QueueWebSocket(), QueueWebSocket()
    first_task = asyncio.create_task(server._on_connection(first_socket))
    first = await asyncio.wait_for(connected.get(), 2)
    second_task = asyncio.create_task(server._on_connection(second_socket))
    second = await asyncio.wait_for(connected.get(), 2)
    first_peer = bridge.connection(first.id)
    second_peer = bridge.connection(second.id)
    assert first_peer is not None and second_peer is not None
    message = {
        "v": "MCBEWS/2",
        "kind": "notification",
        "method": "notice",
        "params": {"text": "long" * 200},
    }
    try:
        spoofed = fragment(message, f"a.{first_peer.epoch}.1", "up")[0]
        await first_socket.push(_player_frame("Alice", spoofed))
        for index in range(1, 18):
            frame = fragment(message, f"a.{first_peer.epoch}.{index}", "up")[0]
            await first_socket.push(_player_frame("MCBEWS_BRIDGE", frame))
        frame = fragment(message, f"a.{second_peer.epoch}.1", "up")[0]
        await second_socket.push(_player_frame("MCBEWS_BRIDGE", frame))
        async with asyncio.timeout(2):
            while bridge.pool.stats["buffers"] != 17:
                await asyncio.sleep(0)
        await _stop(first_socket, first_task)
        assert bridge.pool.stats["buffers"] == 1
        await _stop(second_socket, second_task)
        assert bridge.pool.stats["buffers"] == 0
    finally:
        if not first_task.done():
            await _stop(first_socket, first_task)
        if not second_task.done():
            await _stop(second_socket, second_task)
