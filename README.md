<h1 align="center">
  <img src="docs/assets/banner.svg" width="100%" alt="mcbe-ws-sdk">
</h1>

<p align="center"><strong>Bring your Python ideas into Minecraft Bedrock Edition.</strong></p>

<p align="center">
  <a href="./README.zh.md"><img alt="Languages: 中文" src="https://img.shields.io/badge/Languages-中文-blue?style=flat-square"></a>
  <img alt="Minecraft Bedrock" src="https://img.shields.io/badge/Minecraft-Bedrock-338555?style=flat-square">
  <a href="https://www.python.org/"><img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
  <a href="addon/README.md"><img alt="TypeScript addon" src="https://img.shields.io/badge/TypeScript-Addon-3178C6?style=flat-square&amp;logo=typescript&amp;logoColor=white"></a>
  <a href="./LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-green?style=flat-square"></a>
</p>

<p align="center">
  <a href="docs/getting-started.md">🚀&nbsp;Start</a> ·
  <a href="examples/addon-server/README.md">🧩&nbsp;Demo</a> ·
  <a href="https://rice-awa.github.io/mcbe-ws-sdk/">📖&nbsp;Docs</a> ·
  <a href="https://github.com/rice-awa/mcbe-ws-sdk/releases">📦&nbsp;Download</a>
</p>

`mcbe-ws-sdk` is a WebSocket gateway SDK for Minecraft Bedrock Edition.
Use async Python to respond to chat commands and inspect player inventories,
or let your in-game addon call your existing services.

The Python SDK and companion TypeScript addon use **[MCBEWS/2](docs/protocol-v2.md)**
for two-way calls, notifications and streaming. The SDK manages connections,
matches replies to requests, and splits and reassembles large messages.
Your app handles authentication, authorization and application state.

The SDK, addon and protocol are versioned independently. See the
[migration guide](docs/migration.md#version-numbers) for current versions.

```text
Minecraft world (companion addon) ←── /wsserver ──→ Python app (McbeServer)
                                                      ├── ConnectionHook: input
                                                      ├── ResponseSink: replies
                                                      └── server.v2: capabilities and streams
```

## What you can build

- **Respond to game actions with async Python.** Handle player messages in a
  `ConnectionHook`, run native commands and await addon results. While your
  handler waits, the SDK keeps reading and matches each reply to its request.
- **Call both ways between Python and the addon.** Either side can register
  capabilities, send requests and notifications, and attach call context as
  metadata. New game-side features reuse the same request mechanism.
- **Receive data as it is produced.** A request stream can finish normally or be
  cancelled. Large items are fragmented for transport and reassembled, so your
  code always receives complete items.
- **Keep each player's interactions separate.** Every message carries its sender.
  Work from one player runs in order, while different players can progress
  independently, so you can store application context by connection and sender.
- **Shape the in-game experience.** Render results with a `ResponseSink` and
  `McbeOutboundDelivery`, or use native event subscriptions and interceptors to
  change how your host receives input.
- **Start from a working example.** The default addon already provides player
  and inventory snapshots, echo, streams and world commands. Run the demo first,
  then swap in your own handlers.

## Get your first player snapshot

Download `mcbe-ws-sdk-integration.zip` from
[GitHub Releases](https://github.com/rice-awa/mcbe-ws-sdk/releases). Install the wheel
with Python 3.11+; Node.js is not needed. If MCBE-WS-SDK is already installed,
follow the [pack replacement steps](docs/migration.md#replace-addon). For a
first install, import `mc-ws-sdk-base.mcaddon` (or the full
`mc-ws-sdk.mcaddon`), enable **Experiments → Beta APIs** and activate the pack
in the target world.

In Minecraft **Settings**, turn **Enable WebSockets** on and **Require Encrypted Websockets** off.
The example server uses plain WS, so connect only on your own machine or a trusted network.

Start `python server.py`, then run `/wsserver 127.0.0.1:8080` in Minecraft on
the same machine. When the Python terminal prints `READY_V2`, say `!player`
in chat. Your snapshot appears in the terminal. Press `Ctrl+C` to stop the
server.

[Full quickstart, LAN setup and source builds](docs/getting-started.md) ·
[Try more commands and streams](examples/addon-server/README.md)

## Integrate with your application

To use the SDK in your own application, start with a hook. The host below
listens for `!inv`, asks the addon for the sender's inventory and prints the
result. The SDK takes care of request IDs, sending, timeouts and matching the
reply to its request:

```python
import asyncio

from mcbe_ws_sdk import McbeServer, NoOpHook


class InventoryHook(NoOpHook):
    async def on_player_message(self, state, event, parsed=None):
        if event.message.strip() != "!inv":
            return
        response = await server.v2.request(
            state.id, "get_inventory_snapshot", {"target": event.sender}
        )
        print(response["result"])


server = McbeServer(hook=InventoryHook())
asyncio.run(server.run_lifetime())
```

To show results in the game, add a `ResponseSink` backed by
`McbeOutboundDelivery`; the [runnable example](examples/addon-server/server.py)
has the complete setup. In a multiplayer world, key your per-player state by
`(connection_id, event.sender)` so each player keeps a separate context.

## Find what you need

| Goal                                                  | Guide                                          |
| ----------------------------------------------------- | ---------------------------------------------- |
| Install, connect, run commands and troubleshoot       | [Getting started](docs/getting-started.md)     |
| Add capabilities, notifications, metadata and streams | [Extension authors](docs/extension-authors.md) |
| Understand queues, lifetimes and ownership            | [Architecture](docs/architecture.md)           |
| Subscribe to or intercept game events                 | [Native events](docs/native-events.md)         |
| Trace requests and diagnose errors                    | [Diagnostics](docs/diagnostics.md)             |
| Inspect message fields and transport limits           | [V2 protocol](docs/protocol-v2.md)             |
| Upgrade from 0.2.x or roll back a deployment          | [Migration](docs/migration.md)                 |
| Look up classes, methods and parameters               | [API reference](https://rice-awa.github.io/mcbe-ws-sdk/reference/)             |

## Good to know

- **Choosing an addon pack.** The default addon includes snapshots, echo,
  streams and world commands. If you only need snapshots, build the lean pack
  with `npm --prefix addon run mcaddon:base`.
- **World commands.** The addon only provides the execution channel. Deciding
  who may call it and which commands are allowed is up to your host. See
  [world command safety](addon/README.md#world-command-safety).
- **Long text.** Native commands are never split and fail if they exceed the
  byte budget. tellraw and script events can be split to stay within the default
  400-byte budget.

## Development and checks

To work on the SDK itself, run these checks from the repository root:

```bash
ruff check --no-cache src tests examples tools
mypy --no-incremental src
MCBE_REQUIRE_CROSS_LANGUAGE=1 pytest -p no:cacheprovider -q
mkdocs build --strict
python tools/format.py --check
```

Cross-language tests need Node.js 22 and the addon's TypeScript dependencies, so
run `npm ci --prefix addon` first. When those tools are missing, plain pytest
skips the tests that depend on them; with `MCBE_REQUIRE_CROSS_LANGUAGE=1` a
missing tool fails the run instead.
