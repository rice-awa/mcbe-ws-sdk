"""Run the distributed quickstart against the real addon handler and local WebSocket."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import socket
import sys
from pathlib import Path

import websockets

import mcbe_ws_sdk

ROOT = Path(__file__).resolve().parents[2]
EVENTS = {
    "scriptevent mcbews:negotiate_v2 ": "hello",
    "scriptevent mcbews:packet_v2 ": "frame",
}


def player_message(sender: str, message: str) -> str:
    return json.dumps(
        {
            "header": {"eventName": "PlayerMessage", "requestId": "evt"},
            "body": {"sender": sender, "message": message},
        }
    )


async def line_with(output: asyncio.StreamReader, marker: str) -> str:
    lines = []
    while line := await output.readline():
        decoded = line.decode()
        if marker in decoded:
            return decoded
        lines.append(decoded)
    raise AssertionError(f"quickstart closed before {marker!r}: {''.join(lines)}")


async def probe(starter: Path) -> None:
    assert mcbe_ws_sdk.__file__ is not None
    assert Path(mcbe_ws_sdk.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert not starter.is_relative_to(ROOT), "run the distributed script outside the checkout"
    with socket.socket() as port_probe:
        port_probe.bind(("127.0.0.1", 0))
        port = port_probe.getsockname()[1]
    server = await asyncio.create_subprocess_exec(
        sys.executable,
        str(starter),
        "--port",
        str(port),
        cwd=starter.parent,
        env={**os.environ, "PYTHONPATH": "", "PYTHONIOENCODING": "utf-8"},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    addon = await asyncio.create_subprocess_exec(
        "node",
        str(ROOT / "tests/smoke/player-snapshot-addon-runner.cjs"),
        env={**os.environ, "MCBE_V2_LIVE_ADDON_SCRIPTS": str(ROOT / "addon/scripts")},
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
    )
    assert server.stdout is not None and addon.stdin is not None and addon.stdout is not None

    async def to_addon(item: dict[str, str]) -> None:
        assert addon.stdin is not None
        addon.stdin.write((json.dumps(item) + "\n").encode())
        await addon.stdin.drain()

    try:
        async with asyncio.timeout(20):
            assert json.loads(await addon.stdout.readline())["type"] == "ready"
            await line_with(server.stdout, "server_listening")
            async with websockets.connect(f"ws://127.0.0.1:{port}") as peer:

                async def downlink() -> None:
                    async for packet in peer:
                        command = json.loads(packet).get("body", {}).get("commandLine", "")
                        for prefix, operation in EVENTS.items():
                            if command.startswith(prefix):
                                await to_addon({"op": operation, "frame": command[len(prefix) :]})
                                break

                async def uplink() -> None:
                    assert addon.stdout is not None
                    while line := await addon.stdout.readline():
                        event = json.loads(line)
                        assert event["type"] == "frame", event
                        await peer.send(player_message("MCBEWS_BRIDGE", event["frame"]))

                async with asyncio.TaskGroup() as forwarders:
                    down = forwarders.create_task(downlink())
                    up = forwarders.create_task(uplink())
                    await line_with(server.stdout, "READY_V2 — type !player")
                    await peer.send(player_message("OtherPlayer", "！player"))
                    await peer.send(player_message("Alex", "  !player  "))
                    line = await line_with(server.stdout, "Snapshot: ")
                    assert json.loads(line.split("Snapshot: ", 1)[1]) == {
                        "players": [
                            {
                                "name": "Alex",
                                "health": 19,
                                "tags": ["builder", "玩家"],
                                "location": {"x": 2, "y": 64, "z": -4},
                                "dimension": "minecraft:overworld",
                                "gameMode": "Survival",
                            }
                        ]
                    }
                    down.cancel()
                    up.cancel()
            server.send_signal(signal.SIGINT)
            remaining, _ = await server.communicate()
            assert server.returncode == 0 and b"Server stopped." in remaining, remaining
            assert b"Snapshot: " not in remaining, remaining
            await to_addon({"op": "close"})
            addon.stdin.close()
            assert await addon.wait() == 0
    finally:
        for process in (server, addon):
            if process.returncode is None:
                process.kill()
                await process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("starter", type=Path, help="path to the distributed server.py")
    args = parser.parse_args()
    asyncio.run(probe(args.starter.resolve(strict=True)))
    print(
        "installed quickstart negotiated, printed the target snapshot and stopped "
        f"({mcbe_ws_sdk.__file__})"
    )


if __name__ == "__main__":
    main()
