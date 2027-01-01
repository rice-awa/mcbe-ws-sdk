# Getting started

Install the Python SDK, import the matching addon, and type `!player` in
Minecraft. The Python terminal will show a read-only snapshot of the player who
sent the message.

## Download a matching wheel and addon

You need Python 3.11+ and a Bedrock world that allows commands and supports
`/wsserver`. The addon targets Minecraft engine 1.26.30; see the
[addon requirements](https://github.com/rice-awa/mcbe-ws-sdk/blob/main/addon/README.md#requirements)
for the Script API versions.

For a tagged release, download and extract `mcbe-ws-sdk-integration.zip`
from [GitHub Releases](https://github.com/rice-awa/mcbe-ws-sdk/releases).
For a development revision, download `mcbe-ws-sdk-integration` under **Artifacts**
in its successful [CI run](https://github.com/rice-awa/mcbe-ws-sdk/actions).
Keep the wheel and addon from the same download.
`build-info.json` lists the source revision, versions and pack variants.

| File | Use |
| --- | --- |
| `mc-ws-sdk-base.mcaddon` | Two read-only snapshots. Choose this for the first run. |
| `mc-ws-sdk.mcaddon` | Both snapshots, plus `demo.echo`, `demo.ticks` and `run_world_command`. |
| `mcbe_ws_sdk-*.whl` | The Python SDK. Pip resolves its runtime dependencies. |
| `server.py` | The standalone `!player` example. |

## Import the pack and enable Beta APIs {#world-setup}

If MCBE-WS-SDK is already installed, [replace it](migration.md#replace-addon)
and continue to [Run `!player`](#run-player). This also applies when switching
pack variants. For a first install:

1. Import **one** of the two `.mcaddon` files into Minecraft.
2. Open the **target world** settings. Under **Experiments**, enable **Beta APIs**.
3. Activate the behavior pack and its companion resource pack if prompted.
4. Enter the world. Without Beta APIs the scripts never load, so negotiation
   times out.

Enabling experiments can make a world ineligible for some achievements. Use a
dedicated test world when possible.

## Run `!player` {#run-player}

In the extracted directory, create and activate a virtual environment. Install
the wheel using its actual filename:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install ./mcbe_ws_sdk-0.4.5-py3-none-any.whl
python server.py
```

In Minecraft **Settings**, turn **Enable WebSockets** on and **Require Encrypted Websockets** off.
The example server uses plain WS, so connect only on your own machine or a trusted network.
Then run this command in the game:

```text
/wsserver 127.0.0.1:8080
```

When the Python terminal prints `READY_V2`, type `!player` in chat.
Look for a `Snapshot:` line in the **Python terminal**, with the sender's
name, health, tags, coordinates, dimension and game mode. The example sends
no chat reply. Press `Ctrl+C` in the terminal to stop the server.

The server listens on `127.0.0.1:8080` by default. If Python and Minecraft
are on different devices, start with `python server.py --host 0.0.0.0 --port 8080`.
Use the Python machine's LAN IP in `/wsserver` and allow the port through
its firewall. The example has no authentication; use it on a trusted network.

## Serve WSS from your Python app {#serve-wss}

Plain WebSocket is the default. For direct WSS, load a PEM certificate chain
and its private key into a server-side TLS context and pass it to the SDK:

```python
import asyncio
import ssl

from mcbe_ws_sdk import GatewaySettings, McbeServer, WebsocketTransportConfig

tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain("fullchain.pem", "privkey.pem")
settings = GatewaySettings(websocket=WebsocketTransportConfig(ssl_context=tls))
asyncio.run(McbeServer(settings=settings).run_lifetime())
```

That port now accepts WSS only. Use a certificate that the game device trusts
and a connection hostname that matches it. TLS doesn't change MCBEWS/2 or
enable Minecraft's separate `enableencryption` mechanism. Verify the target game
client reaches `READY_V2` over WSS before relying on it.

## Build from source or run the other examples

If the artifact is unavailable or you're changing the addon, use the same
checkout for Python and the packs. This path also needs Node.js 22. If
`addon/.env` is missing, copy `addon/.env.example` to `addon/.env` before building.

```bash
python -m pip install -e .
npm ci --prefix addon
npm --prefix addon run mcaddon:base
python examples/player-snapshot/server.py
```

Use `npm --prefix addon run mcaddon:production` instead for the default pack.
The archive appears in `addon/dist/packages/`. Both build commands clear
`addon/dist/` first, so copy the previous archive out before building the
other variant. Follow the [same world setup](#world-setup) for either pack.

For the broader examples, use `python examples/basic-server/server.py` for
native commands or `python examples/addon-server/server.py` for capabilities
and streams. Both still need the companion pack for negotiation.
Use the default pack to try **all** addon example commands. Pass
`--host` and `--port` for a different address, or `--log-level DEBUG`
for lifecycle diagnostics.

## Commands in the examples

The basic and addon examples share one input rule: after trimming surrounding
whitespace, a message must start with ASCII `!`. Other messages are ignored.
The snapshot quickstart is narrower: it accepts only `!player`.

| Input | Result |
| --- | --- |
| empty or whitespace | silent |
| `hello`, `a`, `stream 5` | silent |
| bare `help` or `帮助` | silent |
| `hello !player`, full-width `！player` | silent |
| ` !player ` | handled after trimming |
| bare `!` | one usage hint |
| `!unknown` | one unknown-command hint |
| `!help`, `!帮助` | help |
| other `!command` | dispatched |

The filter applies only to the example's player-command dispatch. SDK protocol
frames, negotiation, `MCBEWS2|` carrier traffic, native `commandResponse` /
`error` frames and native events are never filtered by this rule.

Basic example commands:

| Command | Action |
| --- | --- |
| `!help` / `!帮助` | Show help |
| `!wscmd <command>` | Run a native command and await its `commandResponse` |

Addon example commands:

| Command | Action |
| --- | --- |
| `!player [target]` / `!玩家` | `get_player_snapshot`; current player by default |
| `!inv [target]` / `!背包` | `get_inventory_snapshot` |
| `!wscmd <command>` / `!ws命令` | Native command, no addon capability needed |
| `!cmd <command>` / `!命令` | `run_world_command` as the chat sender; the host decides which commands are allowed |
| `!echo <text>` | `demo.echo`, with example metadata |
| `!stream [count]` | Consume `demo.ticks` until normal completion (default 5) |
| `!stream-cancel [count]` | Consume a bounded prefix of an unbounded producer, then cancel (default 3) |
| `!help` / `!帮助` | Show help |

`run_world_command` ships in the default package. It executes the command as
supplied; the SDK does not filter commands. Decide which callers and commands
to allow in your host before invoking the capability.
`!cmd testfor @s` uses the sender's player context, including position and
dimension. Direct capability calls may pass an exact online `player` name;
omitting it retains the overworld context. A zero `successCount` is shown as
zero successful applications.

## Call a capability from Python

Inside a managed `on_player_message` hook, the connection is already ready.
Use the typed helper for the current player's snapshot:

```python
from mcbe_ws_sdk import get_player_snapshot

snapshot = await get_player_snapshot(server.v2, state.id, target=event.sender)
for player in snapshot.players:
    print(player.name, player.health, player.location, player.game_mode)
```

Omit `target` to include all players. An empty `players` list means no match;
`health=None` means the addon could not read a health component. If the reply
does not match the snapshot contract, the helper raises
`InvalidCapabilityResultError` locally.

Use `server.v2.request(state.id, method, params)` for other capabilities or when
you need the full response, including metadata. The SDK correlates replies and
handles deadlines and fragmentation. A remote protocol error raises
`RemoteCallError` with the wire `code`. For native commands, check `statusCode`
in the result to see whether the command succeeded.

To consume a stream:

```python
stream = await server.v2.stream(state.id, "demo.ticks", {"count": 3})
async with stream:
    async for item in stream:
        print(item)
```

Streams require `stream/1` in the negotiated feature set. This makes stream
transport available; the `demo.ticks` producer is registered only by the
default pack. Use `async with` or `await stream.aclose()`
when consumption may stop early; cancelling a pending read cancels that stream,
not other requests.

## Errors players see

When an application-level call fails, show the player:

- the method or capability being called,
- a stable error code,
- a short readable message (at most 256 UTF-8 bytes, never cutting a character
  in half),
- an action hint, such as “use the default package” or “check the parameter”.

Keep internal request IDs, trace IDs and stack traces in the logs only. The addon maps
unknown capabilities, invalid parameters and handler failures to
`UNSUPPORTED_METHOD`, `INVALID_PARAMS` and `HANDLER_FAILED`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Connection closes immediately with `UNSUPPORTED_PROTOCOL` | The addon or client is not speaking MCBEWS/2. Old protocol frames are rejected; there is no fallback. |
| `NEGOTIATION_TIMEOUT` | The addon is absent, not active, or scripts are not loaded. Confirm the pack and **Beta APIs**. |
| `NEGOTIATION_CONFIRMATION_TIMEOUT` | The addon answered the challenge but the final confirmation did not complete. Reconnect and check the world/log for script errors. |
| `NEGOTIATION_BUSY` | Too many negotiations or peers are in progress at once; reconnect after the previous session expires. |
| `INVALID_NEGOTIATION` | A malformed or mismatched control frame. Verify the addon version matches this SDK. |
| `SESSION_INVALID` | The active session was revoked or became stale. Reconnect; the new session gets a fresh epoch. |
| Capability call times out | Confirm the active pack, the target world, Beta APIs and the live `/wsserver` connection. |
| `UNSUPPORTED_METHOD` | Check which pack is active. Both stock variants include snapshots; only the default includes demos. |
| `INVALID_PARAMS` | Check the method's parameter names and types. The snapshot target, if supplied, is a string. |
| `!cmd` fails while `!wscmd` works | The pack is the lean `--base` build, or the host rejected the call. |
| Ordinary chat gets no reply | This is expected. Examples answer only trimmed messages that start with ASCII `!`. |
| Text arrives in pieces | The SDK splits tellraw and scriptevent text to fit a 400-byte empirical budget. Native commands are never split and fail if they exceed it. |

With the default `required` policy, a failed negotiation means the WebSocket closes with code `1008` and a short reason
token of at most 123 UTF-8 bytes. See [diagnostics](diagnostics.md) for
connection and transport errors.

## Shutdown and rollback

To shut down, call `await server.stop()` or cancel `run_lifetime()`. The SDK
cleans up managed tasks, pending calls and fragments. Reconnecting starts a new
negotiation and a fresh session. World changes that already ran are not undone
and are never replayed automatically.

The examples have no authentication, and the bridge is not a security boundary.
Your host is responsible for authenticating and authorizing callers and for
application state.
