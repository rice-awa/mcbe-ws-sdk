"""Connection state + connection manager owned by the gateway.

Extends the minimal :class:`ConnectionState` foundation with the lifecycle the
host drives through the facade: per-connection response queues, an outbound
``send_payload`` callable (the transport's frame send, e.g. ``websocket.send``),
and a :class:`ConnectionManager` that owns the response-sender coroutine and
emits ``DISCONNECTED`` on the
:class:`~mcbe_ws_sdk.gateway.events.EventBus`.

``CONNECTED`` is intentionally **not** emitted here — the facade emits it after
a successful handshake + subscribe, at the same moment as ``hook.on_connected``.

The response-sender loop never builds Minecraft commands itself. It classifies
each queued message with
:meth:`~mcbe_ws_sdk.gateway.sink.RouteEnvelope.from_message` and routes it
inline to the sink's ``on_*`` methods, pushing the application-specific mapping
entirely onto the host's ``HostSink``.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import structlog

from mcbe_ws_sdk.gateway.events import EventBus, WsEventType
from mcbe_ws_sdk.gateway.messages import OutboundText, SystemNotification
from mcbe_ws_sdk.gateway.sink import (
    DefaultResponseSink,
    ResponseKind,
    ResponseSink,
    RouteEnvelope,
)
from mcbe_ws_sdk.tracing import TraceContext, current_trace, trace_scope

if TYPE_CHECKING:
    from mcbe_ws_sdk.diagnostics import Diagnostics
    from mcbe_ws_sdk.gateway.commands import NativeCommandClient
    from mcbe_ws_sdk.gateway.native_events import NativeEventSubscriptions
    from mcbe_ws_sdk.gateway.runtime import ConnectionRuntime
    from mcbe_ws_sdk.requests import RequestTable

logger = structlog.get_logger(__name__)

SendPayload = Callable[[str], Awaitable[None]]

# Default matches WebsocketTransportConfig.response_queue_maxsize.
_DEFAULT_RESPONSE_QUEUE_MAXSIZE = 256


def enqueue_response(state: ConnectionState, message: object) -> None:
    """Put ``message`` onto ``state.response_queue``, dropping the oldest if full.

    No-ops when the connection has no queue. On overflow the oldest item is
    discarded and a warning is logged so a slow consumer cannot back-pressure
    the host forever.
    """
    queue = state.response_queue
    if queue is None:
        return
    if queue.full():
        try:
            dropped = queue.get_nowait()
        except asyncio.QueueEmpty:
            dropped = None
        logger.warning(
            "response_queue_overflow_drop_oldest",
            connection_id=str(state.id),
            dropped_type=type(dropped).__name__ if dropped is not None else None,
            maxsize=queue.maxsize,
        )
    if state._response_traces.maxlen != (queue.maxsize or 256):
        state._response_traces = deque(state._response_traces, maxlen=queue.maxsize or 256)
    state._response_traces.append((message, current_trace()))
    queue.put_nowait(message)


@dataclass
class ConnectionState:
    """Transport-agnostic connection identity.

    Host-specific / transport wiring lives on the state but typed as opaque
    callables so the gateway never imports ``websockets`` itself: the facade or
    a host transport adapter sets ``send_payload``. ``response_queue`` is the
    inbound message stream the response sender drains.

    ``ready`` means the configured policy accepts business now. ``published``
    records whether the connection was announced, even during shutdown.
    ``v2_epoch`` identifies the current addon session, or is ``None``.
    """

    id: UUID = field(default_factory=uuid4)
    _player_name: str | None = field(default=None, repr=False)
    send_payload: SendPayload | None = None
    # Optional bulk adapter installed by the runtime. It takes the same single
    # argument as ``send_payload``; hosts that build ``McbeOutboundDelivery``
    # can pass it as ``send_bulk`` to keep long text off the request queue.
    send_bulk: SendPayload | None = field(default=None, kw_only=True)
    response_queue: asyncio.Queue[object] | None = None
    # Every connection owns a runtime with business/observation lanes, request
    # tracking and the outbound scheduler.
    runtime: ConnectionRuntime | None = field(default=None, repr=False)
    requests: RequestTable | None = field(default=None, repr=False)
    command_client: NativeCommandClient | None = field(default=None, repr=False)

    # Admission state machine. Business frames are only routed once ``ready``
    # is true; ``pre_ready_dropped`` counts frames discarded before then so the
    # close log can summarise them without replaying anything.
    admission_state: str = field(default="WS_TRANSPORT_CONNECTED", kw_only=True, repr=False)
    ready: bool = field(default=False, kw_only=True)
    published: bool = field(default=False, init=False)
    v2_epoch: str | None = field(default=None, init=False)
    pre_ready_dropped: int = field(default=0, kw_only=True)

    _response_traces: deque[tuple[object, TraceContext]] = field(
        default_factory=lambda: deque(maxlen=256), repr=False, kw_only=True
    )
    diagnostics: Diagnostics | None = field(default=None, repr=False, kw_only=True)

    @property
    def native_events(self) -> NativeEventSubscriptions:
        """Connection-local native subscriptions."""
        if self.runtime is None:
            raise RuntimeError("connection runtime is not installed")
        return self.runtime.native_events

    @property
    def player_name(self) -> str | None:
        """Most-recent speaker convenience pointer only.

        .. deprecated::
            Use :attr:`PlayerMessageEvent.sender` for authoritative player identity.
            This attribute is retained for backwards compatibility only and will
            emit a :class:`DeprecationWarning` on access.
        """
        import warnings

        warnings.warn(
            "ConnectionState.player_name is a convenience pointer only; "
            "use PlayerMessageEvent.sender for authoritative player identity",
            DeprecationWarning,
            stacklevel=2,
        )
        return self._player_name


class ConnectionManager:
    """Owns active connections and their response-sender coroutines.

    Construction takes injectable collaborators (sink / event bus) so the facade
    can supply host-backed variants; both fall back to gateway defaults.
    """

    def __init__(
        self,
        *,
        sink: ResponseSink | None = None,
        event_bus: EventBus | None = None,
        response_queue_maxsize: int = _DEFAULT_RESPONSE_QUEUE_MAXSIZE,
    ) -> None:
        if type(response_queue_maxsize) is not int or response_queue_maxsize <= 0:
            raise ValueError("response_queue_maxsize must be a positive integer")
        self._sink = sink or DefaultResponseSink()
        self._bus = event_bus or EventBus()
        self._response_queue_maxsize = response_queue_maxsize
        self._connections: dict[UUID, ConnectionState] = {}
        self._sender_tasks: dict[UUID, asyncio.Task[None]] = {}
        self._drop_tasks: dict[UUID, asyncio.Task[None]] = {}

    @property
    def sink(self) -> ResponseSink:
        return self._sink

    @property
    def event_bus(self) -> EventBus:
        return self._bus

    async def create_connection(
        self,
        *,
        send_payload: SendPayload,
        connection_id: UUID | None = None,
    ) -> ConnectionState:
        """Register a new connection and start its response-sender coroutine.

        The returned state carries a fresh bounded ``response_queue``; the host
        posts response messages to it (prefer :func:`enqueue_response` so a full
        queue drops the oldest item instead of blocking). ``send_payload`` is the
        transport frame-send the sink's command routes ultimately deliver through.

        Does **not** emit ``WsEventType.CONNECTED`` — that is the facade's job
        after handshake + subscribe succeed.
        """
        state = ConnectionState(id=connection_id or uuid4(), send_payload=send_payload)
        state.response_queue = asyncio.Queue(maxsize=self._response_queue_maxsize)
        self._connections[state.id] = state
        self._sender_tasks[state.id] = asyncio.create_task(self._response_sender(state))
        logger.info("connection_created", connection_id=str(state.id))
        return state

    async def drop_connection(self, connection_id: UUID, *, notify: bool | None = None) -> None:
        """Cancel the sender, release the runtime, drop, emit DISCONNECTED.

        ``notify=None`` emits ``DISCONNECTED`` only for a connection that was
        published. A connection rejected during admission has no paired
        ``CONNECTED`` event and must not produce a business ``DISCONNECTED``.
        Remove the connection from routing immediately. Concurrent callers await
        the same cleanup, which continues even if a caller is cancelled.
        """
        task = self._drop_tasks.get(connection_id)
        if task is None:
            state = self._connections.pop(connection_id, None)
            if state is None:
                return
            if notify is None:
                notify = state.published or state.ready
            state.ready = False
            task = asyncio.create_task(
                self._drop_connection(state, notify=notify),
                name=f"connection-drop:{connection_id}",
            )
            self._drop_tasks[connection_id] = task
            task.add_done_callback(lambda completed: self._drop_finished(connection_id, completed))
        if task is asyncio.current_task():
            # DISCONNECTED observers may repeat teardown of this connection.
            return
        await asyncio.shield(task)

    def _drop_finished(self, connection_id: UUID, task: asyncio.Task[None]) -> None:
        self._drop_tasks.pop(connection_id, None)
        # A cancelled waiter may leave nobody to retrieve a teardown failure.
        if not task.cancelled() and task.exception() is not None:
            logger.error(
                "connection_drop_failed",
                connection_id=str(connection_id),
                exc_info=task.exception(),
            )

    async def _drop_connection(self, state: ConnectionState, *, notify: bool) -> None:
        connection_id = state.id
        await self._cancel_sender(connection_id)
        if state.runtime is not None:
            try:
                await state.runtime.close(reason="connection dropped")
            except Exception:
                logger.exception(
                    "connection_runtime_close_failed",
                    connection_id=str(connection_id),
                )
        elif state.requests is not None:
            state.requests.close()
        if state.diagnostics is not None:
            await state.diagnostics.close()
        if state.response_queue is not None:
            discarded = state.response_queue.qsize()
            if discarded:
                logger.warning(
                    "response_queue_discarded",
                    connection_id=str(connection_id),
                    discarded=discarded,
                )
        state._response_traces.clear()
        if notify:
            await self._bus.emit(WsEventType.DISCONNECTED, state)
        logger.info(
            "connection_dropped",
            connection_id=str(connection_id),
            admission_state=state.admission_state,
            ready=state.ready,
            pre_ready_dropped=state.pre_ready_dropped,
        )

    def get_connection(self, connection_id: UUID) -> ConnectionState | None:
        return self._connections.get(connection_id)

    def all_connections(self) -> list[ConnectionState]:
        return list(self._connections.values())

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def shutdown_all(self) -> None:
        """Drop every connection (on server stop)."""
        for connection_id in dict.fromkeys((*self._connections, *self._drop_tasks)):
            await self.drop_connection(connection_id)

    async def _cancel_sender(self, connection_id: UUID) -> None:
        task = self._sender_tasks.pop(connection_id, None)
        if task is None:
            return
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    async def _response_sender(self, state: ConnectionState) -> None:
        """Drain ``state.response_queue`` and route each message via the sink."""
        queue = state.response_queue
        if queue is None:
            return
        logger.debug("response_sender_started", connection_id=str(state.id))
        try:
            while True:
                message = await queue.get()
                try:
                    envelope = RouteEnvelope.from_message(message)
                except TypeError:
                    logger.warning(
                        "unroutable_response_dropped",
                        connection_id=str(state.id),
                        message_type=type(message).__name__,
                    )
                    continue
                try:
                    context = TraceContext(connection_id=str(state.id))
                    for index, (queued, trace) in enumerate(state._response_traces):
                        if queued is message:
                            context = trace
                            del state._response_traces[index]
                            break
                    with trace_scope(
                        context=context, connection_id=str(state.id), diagnostics=state.diagnostics
                    ):
                        await self._route_envelope(state, envelope)
                except Exception:
                    logger.exception(
                        "response_sink_dispatch_failed",
                        connection_id=str(state.id),
                        kind=envelope.kind.value,
                    )
        except asyncio.CancelledError:
            logger.debug("response_sender_cancelled", connection_id=str(state.id))
            raise
        except Exception:
            logger.exception("response_sender_error", connection_id=str(state.id))
        logger.debug("response_sender_stopped", connection_id=str(state.id))

    async def _route_envelope(self, state: ConnectionState, envelope: RouteEnvelope) -> None:
        """Inline envelope routing — never requires ``ResponseSink.dispatch``."""
        if envelope.kind is ResponseKind.OUTBOUND_TEXT:
            if not isinstance(envelope.payload, OutboundText):
                raise TypeError(
                    "Expected OutboundText for OUTBOUND_TEXT kind, "
                    f"got {type(envelope.payload).__name__}"
                )
            await self._sink.on_outbound_text(state, envelope.payload)
            return
        if envelope.kind is ResponseKind.SYSTEM_NOTIFICATION:
            if not isinstance(envelope.payload, SystemNotification):
                raise TypeError(
                    "Expected SystemNotification for SYSTEM_NOTIFICATION kind, "
                    f"got {type(envelope.payload).__name__}"
                )
            await self._sink.on_system_notification(state, envelope.payload)
            return
        raise TypeError(f"Unsupported response kind: {envelope.kind!r}")
