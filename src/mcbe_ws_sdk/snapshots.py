"""Typed results for the addon's built-in player snapshot capability."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mcbe_ws_sdk.errors import InvalidCapabilityResultError
from mcbe_ws_sdk.profiles.mcbews_v2.runtime import V2Bridge


class SnapshotLocation(BaseModel):
    """Player coordinates rounded to whole numbers by the addon."""

    model_config = ConfigDict(strict=True)

    x: int
    y: int
    z: int


class PlayerSnapshot(BaseModel):
    """Read-only view of one player when the addon handled the request."""

    model_config = ConfigDict(strict=True)

    name: str
    health: int | None
    tags: list[str]
    location: SnapshotLocation
    dimension: str
    game_mode: str = Field(alias="gameMode")


class PlayerSnapshotResult(BaseModel):
    """Players matched by the request; an empty list is a valid result."""

    model_config = ConfigDict(strict=True)

    players: list[PlayerSnapshot]


async def get_player_snapshot(
    bridge: V2Bridge, connection_id: UUID, *, target: str | None = None
) -> PlayerSnapshotResult:
    """Request a validated player snapshot from the companion addon.

    Args:
        bridge: The server's bridge.
        connection_id: The connection for this world.
        target: An exact player name, or ``"@a"`` to include all players.
            Omitting the target also includes all players.

    Raises:
        ValueError: The target is empty or contains only whitespace.
        InvalidCapabilityResultError: The reply does not contain the expected
            successful snapshot result.

    The bridge's remote and local request errors propagate unchanged. Use
    ``bridge.request()`` directly when you need the full reply or its metadata.
    """
    if target is not None and not target.strip():
        raise ValueError("snapshot target must not be blank")
    method = "get_player_snapshot"
    params = {} if target is None else {"target": target}
    response = await bridge.request(connection_id, method, params)
    result = response.get("result")
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise InvalidCapabilityResultError(method)
    try:
        return PlayerSnapshotResult.model_validate(result.get("payload"))
    except ValidationError as exc:
        raise InvalidCapabilityResultError(method) from exc
