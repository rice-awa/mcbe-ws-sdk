"""Print a read-only snapshot when a connected Bedrock player says !player."""

from __future__ import annotations

import argparse
import asyncio

from mcbe_ws_sdk import (
    ConnectionState,
    InvalidCapabilityResultError,
    McbeServer,
    McbeWsSdkError,
    NoOpHook,
    ParsedCommand,
    PlayerMessageEvent,
    RemoteCallError,
    RequestClosedError,
    RequestTimeoutError,
    V2Bridge,
    configure_logging,
    get_player_snapshot,
)


class SnapshotHook(NoOpHook):
    """Answer the one quickstart command in the Python terminal."""

    def __init__(self, bridge: V2Bridge) -> None:
        self.bridge = bridge

    async def on_connected(self, state: ConnectionState) -> None:
        print("READY_V2 — type !player in Minecraft.", flush=True)

    async def on_player_message(
        self, state: ConnectionState, event: PlayerMessageEvent, parsed: ParsedCommand | None = None
    ) -> None:
        if event.message.strip() != "!player":
            return
        # The snapshot capability treats a blank target or @a as all players.
        if not event.sender.strip() or event.sender == "@a":
            return

        try:
            snapshot = await get_player_snapshot(self.bridge, state.id, target=event.sender)
        except RemoteCallError as exc:
            hint = {
                "UNSUPPORTED_METHOD": "Activate either MCBE-WS-SDK pack from the matching build.",
                "INVALID_PARAMS": "Check that the request targets an exact player name.",
            }.get(exc.code, "Check the addon logs in the target world.")
            print(f"Snapshot failed [{exc.code}]. {hint}", flush=True)
        except RequestTimeoutError:
            print("Snapshot timed out. Check the addon and the /wsserver connection.", flush=True)
        except RequestClosedError:
            print("Connection closed. Reconnect with /wsserver and try again.", flush=True)
        except InvalidCapabilityResultError as exc:
            print(f"{exc}. Check that the wheel and pack came from the same build.", flush=True)
        except McbeWsSdkError as exc:
            print(f"Snapshot failed: {exc}. Check the connection and SDK logs.", flush=True)
        else:
            print(f"Snapshot: {snapshot.model_dump_json(by_alias=True)}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="listen address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="listen port (default: 8080)")
    args = parser.parse_args()

    configure_logging()
    print("Activate the companion pack with Experiments → Beta APIs in the target world.")
    bridge = V2Bridge()
    server = McbeServer(v2=bridge, hook=SnapshotHook(bridge))
    try:
        asyncio.run(server.run_lifetime(host=args.host, port=args.port))
    except KeyboardInterrupt:
        print("Server stopped.")


if __name__ == "__main__":
    main()
