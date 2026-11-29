"""The typed snapshot validates business data without changing the raw bridge."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from mcbe_ws_sdk import (
    InvalidCapabilityResultError,
    PlayerSnapshotResult,
    RemoteCallError,
    V2Bridge,
    get_player_snapshot,
)

_PLAYER = {
    "name": "玩家",
    "health": 20,
    "tags": ["builder"],
    "location": {"x": -2, "y": 64, "z": 0},
    "dimension": "minecraft:overworld",
    "gameMode": "Survival",
}


@pytest.mark.parametrize(
    ("target", "players"), [("玩家", [_PLAYER]), (None, [{**_PLAYER, "health": None}]), ("@a", [])]
)
async def test_snapshot_returns_the_typed_payload(
    target: str | None, players: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    bridge = V2Bridge()
    payload = {"players": players}
    response = {"result": {"ok": True, "payload": payload}, "meta": {"keep": "raw"}}
    request = AsyncMock(return_value=response)
    monkeypatch.setattr(bridge, "request", request)
    connection_id = uuid4()

    snapshot = await get_player_snapshot(bridge, connection_id, target=target)

    request.assert_awaited_once_with(
        connection_id, "get_player_snapshot", {} if target is None else {"target": target}
    )
    assert isinstance(snapshot, PlayerSnapshotResult)
    assert snapshot.model_dump(by_alias=True) == payload
    if snapshot.players:
        assert snapshot.players[0].game_mode == "Survival"
        assert snapshot.players[0].location.x == -2
    assert response == {"result": {"ok": True, "payload": payload}, "meta": {"keep": "raw"}}


@pytest.mark.parametrize("target", ["", " \t"])
async def test_snapshot_rejects_blank_targets(target: str, monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = V2Bridge()
    request = AsyncMock(return_value={"result": {"ok": True, "payload": {"players": []}}})
    monkeypatch.setattr(bridge, "request", request)

    with pytest.raises(ValueError, match="must not be blank"):
        await get_player_snapshot(bridge, uuid4(), target=target)

    request.assert_not_awaited()


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"result": {"ok": False, "payload": {"players": []}}},
        {"result": {"ok": 1, "payload": {"players": []}}},
        {"result": {"ok": True, "payload": []}},
        {"result": {"ok": True, "payload": {"players": {}}}},
        {"result": {"ok": True, "payload": {"players": [{**_PLAYER, "health": True}]}}},
        {"result": {"ok": True, "payload": {"players": [{**_PLAYER, "health": "20"}]}}},
        {
            "result": {
                "ok": True,
                "payload": {"players": [{**_PLAYER, "location": {"x": 0, "y": 64.5, "z": 1}}]},
            },
        },
        {
            "result": {
                "ok": True,
                "payload": {"players": [{k: v for k, v in _PLAYER.items() if k != "gameMode"}]},
            },
        },
    ],
)
async def test_snapshot_rejects_malformed_results(
    response: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    bridge = V2Bridge()
    monkeypatch.setattr(bridge, "request", AsyncMock(return_value=response))
    with pytest.raises(InvalidCapabilityResultError, match="get_player_snapshot") as error:
        await get_player_snapshot(bridge, uuid4())
    assert error.value.method == "get_player_snapshot"


async def test_snapshot_propagates_bridge_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = V2Bridge()
    remote_error = RemoteCallError("p.smoke.1", code="UNSUPPORTED_METHOD")
    monkeypatch.setattr(bridge, "request", AsyncMock(side_effect=remote_error))
    with pytest.raises(RemoteCallError) as error:
        await get_player_snapshot(bridge, uuid4(), target="Alex")
    assert error.value is remote_error
