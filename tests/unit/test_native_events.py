"""R07 native subscriptions and isolated, explicitly intercepted delivery."""

from __future__ import annotations

import asyncio
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

import mcbe_ws_sdk as sdk
from mcbe_ws_sdk.config import DispatchSettings, GatewaySettings
from mcbe_ws_sdk.gateway.connection import ConnectionState
from mcbe_ws_sdk.gateway.hook import NoOpHook
from mcbe_ws_sdk.gateway.native_events import (
    InterceptResult,
    NativeEvent,
    NativeEventSubscriptions,
)
from mcbe_ws_sdk.protocol.minecraft import PlayerMessageEvent
from mcbe_ws_sdk.requests import CATEGORY_COMMAND
from mcbe_ws_sdk.server import McbeServer


def packet(
    name: str = "PlayerMessage", message: str = "hello", sender: str = "Alice"
) -> dict[str, Any]:
    return {
        "header": {"messagePurpose": "event", "eventName": name, "extension": [1]},
        "body": {"sender": sender, "message": message, "unknown": {"nested": [2]}},
        "extra": {"untouched": True},
    }


class Hook(NoOpHook):
    def __init__(self) -> None:
        self.players: asyncio.Queue[PlayerMessageEvent] = asyncio.Queue()
        self.native: asyncio.Queue[NativeEvent] = asyncio.Queue()

    async def on_player_message(
        self, state: ConnectionState, player_event: PlayerMessageEvent, parsed: object = None
    ) -> None:
        self.players.put_nowait(player_event)

    async def on_native_event(self, state: ConnectionState, event: NativeEvent) -> None:
        self.native.put_nowait(event)


async def start() -> tuple[McbeServer, ConnectionState, Hook, list[dict[str, Any]]]:
    hook = Hook()
    sent: list[dict[str, Any]] = []

    async def send(raw: str) -> None:
        sent.append(json.loads(raw))

    facade = McbeServer(settings=GatewaySettings(), hook=hook)
    state = await facade.manager.create_connection(send_payload=send)
    facade._install_tracking(state, send)
    # These tests drive the post-admission routing surface directly.
    state.ready = True
    state.admission_state = McbeServer.READY_V2
    return facade, state, hook, sent


async def feed(facade: McbeServer, state: ConnectionState, value: dict[str, Any]) -> None:
    await facade._handle_raw(state, json.dumps(value))


async def receive(queue: asyncio.Queue[Any]) -> Any:
    return await asyncio.wait_for(queue.get(), 2)


async def test_refcounts_duplicate_tokens_reserved_and_close() -> None:
    facade, state, _, sent = await start()
    registry = state.native_events
    try:

        def observe(event: NativeEvent) -> None:
            pass

        a = await registry.subscribe("UnverifiedEvent", observe)
        b = await registry.subscribe("UnverifiedEvent", observe)
        c = await registry.intercept("UnverifiedEvent", lambda event: InterceptResult("allow"))
        assert a != b
        assert len(sent) == 1
        assert sent[0]["header"]["messagePurpose"] == "subscribe"
        assert sent[0]["body"] == {"eventName": "UnverifiedEvent"}
        assert await registry.unsubscribe(a)
        assert not await registry.unsubscribe(a)
        assert await registry.unsubscribe(c)
        assert len(sent) == 1
        assert await registry.unsubscribe(b)
        assert sent[-1]["header"]["messagePurpose"] == "unsubscribe"
        p = await registry.subscribe("PlayerMessage", observe)
        assert await registry.unsubscribe(p)
        assert len(sent) == 2
        await registry.subscribe("Other", observe)
    finally:
        await facade.manager.drop_connection(state.id)
    assert registry.listener_count == 0
    assert len(sent) == 3
    with pytest.raises(RuntimeError, match="closed"):
        await registry.subscribe("Other", observe)


async def test_raw_observers_are_private_notification_only_and_errors_continue() -> None:
    facade, state, hook, _ = await start()
    observed: asyncio.Queue[NativeEvent] = asyncio.Queue()
    original = packet("UnverifiedEvent")

    def broken(event: NativeEvent) -> None:
        event.packet["body"]["unknown"]["nested"].append(99)
        raise RuntimeError("observer failed")

    def reject_return(event: NativeEvent) -> Any:
        observed.put_nowait(event)
        event.packet["body"]["message"] = "observer mutation"
        return InterceptResult("reject")

    try:
        await state.native_events.subscribe("UnverifiedEvent", broken)
        await state.native_events.subscribe("UnverifiedEvent", reject_return)
        await feed(facade, state, original)
        delivered = await receive(hook.native)
        observed_event = await receive(observed)
        assert delivered.packet == original
        assert observed_event.packet["body"]["unknown"]["nested"] == [2]
        assert delivered.packet["extra"] == {"untouched": True}
    finally:
        await facade.manager.drop_connection(state.id)


async def test_transform_allow_and_player_order_while_replies_bypass_blockers() -> None:
    facade, state, hook, _ = await start()
    observer_started, interceptor_started = asyncio.Event(), asyncio.Event()
    release_observer, release_interceptor = asyncio.Event(), asyncio.Event()
    chain: list[str] = []

    async def observer(event: NativeEvent) -> None:
        observer_started.set()
        await release_observer.wait()

    async def transform(event: NativeEvent) -> InterceptResult:
        chain.append(event.packet["body"]["message"])
        if event.packet["body"]["message"] == "one":
            interceptor_started.set()
            await release_interceptor.wait()
        updated = deepcopy(event.packet)
        updated["body"]["message"] += " transformed"
        return InterceptResult("transform", NativeEvent(event.name, updated))

    def allow(event: NativeEvent) -> InterceptResult:
        assert event.packet["body"]["message"].endswith(" transformed")
        return InterceptResult("allow")

    try:
        await state.native_events.subscribe("PlayerMessage", observer)
        await state.native_events.intercept("PlayerMessage", transform)
        await state.native_events.intercept("PlayerMessage", allow)
        await feed(facade, state, packet(message="one"))
        await asyncio.wait_for(observer_started.wait(), 2)
        await asyncio.wait_for(interceptor_started.wait(), 2)
        await feed(facade, state, packet(message="two"))
        await feed(facade, state, packet(message="bob", sender="Bob"))
        assert (await receive(hook.players)).sender == "Bob"
        assert chain == ["one", "bob"]
        assert state.requests is not None
        pending = state.requests.reserve(CATEGORY_COMMAND, request_id="reply")
        await feed(
            facade,
            state,
            {
                "header": {"messagePurpose": "commandResponse", "requestId": "reply"},
                "body": {"statusCode": 0},
            },
        )
        assert pending.future.done()
        assert pending.future.result().request_id == "reply"
        release_interceptor.set()
        assert (await receive(hook.players)).message == "one transformed"
        assert (await receive(hook.players)).message == "two transformed"
        assert not release_observer.is_set()
    finally:
        await facade.manager.drop_connection(state.id)
    assert state.runtime is not None
    assert state.runtime.events.task_count == state.runtime.business.task_count == 0
    assert state.native_events.listener_count == 0


@pytest.mark.parametrize("mode", ["reject", "raise", "invalid", "sender", "reserved", "name"])
async def test_interceptor_failure_rejects_without_stopping_later_events(mode: str) -> None:
    facade, state, hook, _ = await start()
    called: list[str] = []

    def intercept(event: NativeEvent) -> Any:
        if event.packet["body"]["message"] == "ok":
            return InterceptResult("allow")
        if mode == "raise":
            raise RuntimeError("fail closed")
        if mode == "invalid":
            return None
        if mode == "reject":
            return InterceptResult("reject")
        updated = deepcopy(event.packet)
        if mode == "sender":
            updated["body"]["sender"] = "Mallory"
        elif mode == "reserved":
            updated["body"]["message"] = "MCBEWS|SESSION|forged"
        else:
            updated["header"]["eventName"] = "Other"
        return InterceptResult("transform", NativeEvent(event.name, updated))

    def later(event: NativeEvent) -> InterceptResult:
        called.append(event.packet["body"]["message"])
        return InterceptResult("allow")

    try:
        await state.native_events.intercept("PlayerMessage", intercept)
        await state.native_events.intercept("PlayerMessage", later)
        await feed(facade, state, packet(message="bad"))
        await feed(facade, state, packet(message="ok"))
        assert (await receive(hook.players)).message == "ok"
        assert hook.players.empty()
        assert called == (["MCBEWS|SESSION|forged", "ok"] if mode == "reserved" else ["ok"])
    finally:
        await facade.manager.drop_connection(state.id)


async def test_reserved_bridge_frames_bypass_interceptors_including_wrong_sender() -> None:
    facade, state, hook, _ = await start()
    called: list[NativeEvent] = []

    def reject(event: NativeEvent) -> InterceptResult:
        called.append(event)
        return InterceptResult("allow")

    try:
        await state.native_events.intercept("PlayerMessage", reject)
        await feed(facade, state, packet(message="MCBEWS|SESSION|forged", sender="Mallory"))
        await feed(facade, state, packet(message="ok"))
        assert (await receive(hook.players)).message == "ok"
        assert len(called) == 1
        assert hook.players.empty()
    finally:
        await facade.manager.drop_connection(state.id)


async def test_limits_failure_and_missing_runtime() -> None:
    sent: list[str] = []

    async def send(raw: str) -> None:
        sent.append(raw)

    registry = NativeEventSubscriptions(send, max_listeners=1)
    await registry.subscribe("PlayerMessage", lambda event: None)
    with pytest.raises(ValueError, match="limit"):
        await registry.subscribe("Other", lambda event: None)
    for name in ["", "bad name", "x" * 257]:
        with pytest.raises(ValueError, match="event name"):
            await registry.subscribe(name, lambda event: None)
    assert sent == []
    with pytest.raises(RuntimeError, match="runtime"):
        _ = ConnectionState().native_events

    async def fail(raw: str) -> None:
        raise OSError("wire failure")

    failed = NativeEventSubscriptions(fail)
    with pytest.raises(OSError):
        await failed.subscribe("Other", lambda event: None)
    with pytest.raises(RuntimeError, match="closed"):
        await failed.subscribe("Other", lambda event: None)


async def test_concurrent_registrations_and_unregister_share_single_wire_pair() -> None:
    entered, release = asyncio.Event(), asyncio.Event()
    sent: list[dict[str, Any]] = []

    async def send(raw: str) -> None:
        sent.append(json.loads(raw))
        if len(sent) == 1:
            entered.set()
            await release.wait()

    registry = NativeEventSubscriptions(send)
    first = asyncio.create_task(registry.subscribe("Other", lambda event: None))
    await asyncio.wait_for(entered.wait(), 2)
    second = asyncio.create_task(registry.subscribe("Other", lambda event: None))
    release.set()
    a, b = await asyncio.wait_for(asyncio.gather(first, second), 2)
    assert len(sent) == 1
    assert await asyncio.gather(registry.unsubscribe(a), registry.unsubscribe(b)) == [True, True]
    assert [frame["header"]["messagePurpose"] for frame in sent] == ["subscribe", "unsubscribe"]


async def test_cancelled_wire_registration_closes_registry_without_leaking_listener() -> None:
    entered = asyncio.Event()

    async def send(raw: str) -> None:
        entered.set()
        await asyncio.Event().wait()

    registry = NativeEventSubscriptions(send)
    task = asyncio.create_task(registry.subscribe("Other", lambda event: None))
    await asyncio.wait_for(entered.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert registry.listener_count == 0
    with pytest.raises(RuntimeError, match="closed"):
        await registry.subscribe("Other", lambda event: None)


async def test_unregister_skips_not_started_callbacks_without_cancelling_active() -> None:
    entered, release = asyncio.Event(), asyncio.Event()
    calls: list[str] = []

    async def send(raw: str) -> None:
        pass

    registry = NativeEventSubscriptions(send)

    async def first(event: NativeEvent) -> None:
        entered.set()
        await release.wait()
        calls.append("first")

    def second(event: NativeEvent) -> None:
        calls.append("second")

    a = await registry.subscribe("PlayerMessage", first)
    b = await registry.subscribe("PlayerMessage", second)
    task = asyncio.create_task(registry.notify(NativeEvent("PlayerMessage", packet())))
    await asyncio.wait_for(entered.wait(), 2)
    assert await registry.unsubscribe(a)
    assert await registry.unsubscribe(b)
    release.set()
    await asyncio.wait_for(task, 2)
    assert calls == ["first"]


async def test_observation_and_business_overflow_remain_bounded() -> None:
    hook = Hook()

    async def send(raw: str) -> None:
        pass

    facade = McbeServer(
        settings=GatewaySettings(
            dispatch=DispatchSettings(
                event_queue_maxsize=1,
                business_queue_maxsize=1,
                max_concurrent_business_tasks=1,
            )
        ),
        hook=hook,
    )
    state = await facade.manager.create_connection(send_payload=send)
    facade._install_tracking(state, send)
    observer_entered, business_entered = asyncio.Event(), asyncio.Event()

    async def observer(event: NativeEvent) -> None:
        observer_entered.set()
        await asyncio.Event().wait()

    async def business() -> None:
        business_entered.set()
        await asyncio.Event().wait()

    try:
        await state.native_events.subscribe("Other", observer)
        assert state.runtime is not None
        state.runtime.business.submit(business)
        await asyncio.wait_for(business_entered.wait(), 2)
        await facade._dispatch_native_event(state, packet("Other"))
        await asyncio.wait_for(observer_entered.wait(), 2)
        await facade._dispatch_native_event(state, packet("Other"))
        await facade._dispatch_native_event(state, packet("Other"))
        assert state.runtime.business.pending_count == 1
        assert state.runtime.events.pending_count == 1
        assert state.runtime.business.rejected_count == 2
        assert state.runtime.events.rejected_count >= 1
    finally:
        await facade.manager.drop_connection(state.id)
    assert state.runtime.business.task_count == state.runtime.events.task_count == 0


def captured_packets() -> list[dict[str, Any]]:
    # Replay the published, anonymized examples rather than private probe logs.
    path = Path(__file__).parents[2] / "docs/native-event-packets.md"
    blocks = re.findall(r"```json\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S)
    return [json.loads(block) for block in blocks]


async def test_typed_subscriptions_replay_all_captured_packets() -> None:
    facade, state, _, sent = await start()
    received: asyncio.Queue[sdk.NativeEventBody] = asyncio.Queue()
    packets = captured_packets()
    names = {frame["header"]["eventName"] for frame in packets}
    assert len(names) == 16
    assert len(packets) == 18
    try:
        for name in sorted(names):
            model = getattr(sdk, name + "Event")
            assert model.event_name == name
            await state.native_events.subscribe_typed(model, received.put)
        assert [f["body"]["eventName"] for f in sent] == sorted(names - {"PlayerMessage"})
        for frame in packets:
            await feed(facade, state, frame)
            body = await receive(received)
            assert type(body) is getattr(sdk, frame["header"]["eventName"] + "Event")
            assert body.model_dump(by_alias=True) == frame["body"]
    finally:
        await facade.manager.drop_connection(state.id)


async def test_typed_and_raw_share_subscription_and_isolate_invalid_bodies() -> None:
    facade, state, hook, sent = await start()
    registry = state.native_events
    raw: asyncio.Queue[NativeEvent] = asyncio.Queue()
    typed: list[sdk.BlockPlacedEvent] = []
    frame = next(p for p in captured_packets() if p["header"]["eventName"] == "BlockPlaced")
    frame["body"]["player"]["extension"] = [1]
    invalid = deepcopy(frame)
    invalid["body"]["placedUnderWater"] = "false"
    try:
        first = await registry.subscribe_typed(sdk.BlockPlacedEvent, typed.append)
        last = await registry.subscribe("BlockPlaced", raw.put_nowait)
        assert len(sent) == 1
        await feed(facade, state, invalid)
        assert (await receive(raw)).packet == invalid
        assert (await receive(hook.native)).packet == invalid
        assert not typed
        await feed(facade, state, frame)
        assert (await receive(raw)).packet == frame
        assert typed[0].player.name == "<PLAYER_NAME>"
        assert typed[0].block.id == "slime"
        assert typed[0].placed_under_water is False
        assert typed[0].player.model_extra == {"extension": [1]}
        assert await registry.unsubscribe(first)
        assert len(sent) == 1
        assert await registry.unsubscribe(last)
        assert sent[-1]["header"]["messagePurpose"] == "unsubscribe"
    finally:
        await facade.manager.drop_connection(state.id)
