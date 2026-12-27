# Upgrade to the current SDK

Use this guide to switch a deployment or migrate a host from the retired V1
API. The current SDK speaks MCBEWS/2 and exposes only `McbeServer`. For
deployment, prefer a Python wheel and addon from the same build.

Everything marked **removed** below no longer exists in this version. It is
listed only so that existing hosts can find its replacement.

## What changed at a glance

| Area | Older hosts | This release |
| --- | --- | --- |
| Python entry | `McbeServerFacade`; some development builds also exposed `McbeServer` | `McbeServer` only |
| Dispatch | `legacy` callback order or `reliable` queues | Always the managed queues |
| Protocol | MCBEWS/1 by default, MCBEWS/2 opt-in | V2 (MCBEWS/2); negotiated before business by default |
| Negotiation | Business could run before discovery finished | `READY_V2` required by default |
| Fallback | Old addons continued on known v1 methods | No fallback to MCBEWS/1 |
| Addon routes | `mcbews:bridge_req`, `mcbews:text_resp`, UI/session routes | `mcbews:negotiate_v2`, `mcbews:packet_v2` only |
| Host business DTOs | SDK-owned UI chat, session, approval, text response | Removed; model these as host V2 methods |
| Streams | Negotiated `stream/1` on the v2 path | `stream/1` on the only path |

## Connection readiness

Existing hosts, including `McbeServer(v2=None)`, retain `v2_policy="required"`.
For native-only hosts choose `disabled`; choose `optional` if addon access may
come and go. In either mode, `on_connected` no longer implies addon availability.
Use the [session events and explicit retry](native-events.md) and reauthorize each
world. Calls made before V2 is available now fail immediately; use
`await server.v2.ready(state.id)` to wait explicitly for a running negotiation.
To roll back, restore `required` and reconnect. No addon or wire change is needed.

The following lifecycle and compatibility table describe `required`:

```text
WS_TRANSPORT_CONNECTED → NEGOTIATING → READY_V2 → CLOSING → CLOSED
                              └────────→ REJECTED ────────→ CLOSED
```

- `WS_TRANSPORT_CONNECTED` only means the transport is open. It does not mean the
  connection is ready for business.
- While `NEGOTIATING`, the SDK handles only negotiation frames, required control
  frames and correlated native `commandResponse` / `error` frames. Business
  frames are dropped, not buffered for replay.
- `on_connected` fires exactly once, at `READY_V2`. A rejected connection never
  emits a business `on_connected`, so it never emits a matching business
  `on_disconnected` either.
- A failure closes the WebSocket with code `1008` and a short reason token.

| Peer combination | Result | Business side effects |
| --- | --- | --- |
| Current host + current addon | MCBEWS/2 negotiation | Allowed after `READY_V2` |
| Current host + MCBEWS/1-only addon | `UNSUPPORTED_PROTOCOL` or `NEGOTIATION_TIMEOUT`, then close | None |
| Current host + no addon | Bounded timeout, then close | None; `!wscmd` does not run |
| MCBEWS/1-only host + current addon | Addon logs and rejects V1 events | None; the addon cannot close a WebSocket it does not own |
| MCBEWS/1 business frame after readiness | Rejected | None |

The cross-language tests pair the current Python SDK with the `v0.3.0rc1`
addon router and the `v0.3.0rc1` SDK with the current router. Both MCBEWS/2
combinations reach readiness and exchange requests, notifications and streams;
unknown methods return `UNSUPPORTED_METHOD`. Use matching builds for
deployment and verify them in the target game.

Typical rejection reasons: `UNSUPPORTED_PROTOCOL`, `NEGOTIATION_TIMEOUT`,
`NEGOTIATION_CONFIRMATION_TIMEOUT`, `NEGOTIATION_BUSY`, `INVALID_NEGOTIATION`,
`SESSION_INVALID`.

The native Bedrock WebSocket field `header.version = 1` is part of the game
protocol and is unrelated to MCBEWS/1. It stays as Bedrock defines it.

## Removed Python API

### Entry points and dispatch

| Removed | Replacement |
| --- | --- |
| `McbeServerFacade` | `McbeServer` |
| `DispatchSettings(mode="legacy" \| "reliable")` switch | Removed. `McbeServer` always uses managed queues |
| `ConnectionHook.on_ui_chat_reassembled` | Removed. Use native events or host V2 methods |
| `AddonControlHook` | Removed |
| `LegacyUiChatHook`, `LegacyUiChatHookAdapter` | Removed |
| `V2Bridge(negotiate=False)` | Removed. Protocol negotiation runs during connection setup |
| `V2Bridge.activate(...)` as a public manual path | Removed. Endpoints are installed by negotiation |

`ConnectionHook` now has five lifecycle hooks: `on_connected`,
`on_disconnected`, `on_player_message`, `on_command_response`, `on_error`.
`NoOpHook` implements all five.

### Legacy protocol surface

| Removed | Notes |
| --- | --- |
| `mcbe_ws_sdk.profiles.mcbews_v1.*` | No v1 profile, manifest, vectors, codecs or delivery |
| `MCBEWS_V1`, `McbewsV1Profile`, `McbewsV1Protocol` | Removed |
| `McbewsV1Delivery` | Use `McbeOutboundDelivery` / `V2Endpoint` |
| `mcbe_ws_sdk.extensions.mcbews_v1.*` | Removed |
| v1 bridge codecs and wire vectors | Old frames are rejected, not decoded for business |

The default command budget is now 400 UTF-8 bytes. If your host explicitly
sets `FlowControlSettings.command_line_byte_budget` to 461, remove the override
to use the new default. Check native commands over 400 bytes before upgrading:
they fail rather than split. The wire ceiling remains 461 bytes.

### Addon bridge and host business helpers

| Removed | Replacement |
| --- | --- |
| `AddonBridgeService` | `server.v2` (`V2Bridge`) |
| `AddonBridgeClient`, `ConnectionAddonBridgeClient` | `V2Bridge.request` / `V2Bridge.stream` |
| `AddonBridgeSettings`, `AddonMessageResult`, `GatewaySettings.addon` | Removed; transport settings live in `GatewaySettings` |
| `UiChatMessage`, `ToolPlayerMessage` | Removed |
| `SessionRequest`, `SessionResponse`, `ApprovalDecision`, `SessionError` | Removed |
| `TextResponseChunk`, `TextResponseMessage`, `TokenUsage`, text-response codecs | Removed |
| `mcbews:bridge_req`, `mcbews:session_req`, `mcbews:text_resp` | Removed; rejected with zero side effects |

If your host still needs session, approval, UI-chat or text-response semantics,
implement them yourself as ordinary MCBEWS/2 methods and notifications in your
own capability registry. The SDK no longer ships DTOs, channels or aggregate
handlers for them.

## Removed addon API and routes

| Removed | Replacement |
| --- | --- |
| `setCapabilityHandler` aggregate entry | `registerCapability(name, handler, options)` |
| `mcbews:bridge_req` parser / response sender | `mcbews:negotiate_v2` + `mcbews:packet_v2` carrier |
| `preReadyQueue` business backlog | Removed; business before readiness is dropped |
| `activateV2Bridge` public manual activation | Removed; activation happens after world load |
| `mcbews:text_resp` subscription | Removed |
| `responseSync.ts` / `extensions/textResponse.ts` | Removed |
| `chunkBridgePayload`, `chunkUiChatPayload` | Removed; `utf8ByteLength` and neutral limits remain |
| `MCBEWS\|BRIDGE`, `MCBEWS\|UI_CHAT`, `MCBEWS\|SESSION`, `MCBEWS\|TOOL_APPROVE` | Removed; no longer emitted or accepted |

`getV2Endpoint(epoch)`, `registerCapability`, `unregisterCapability`,
`registerV2Stream` and the read-only capability registry remain. The transport
still uses the simulated player `MCBEWS_BRIDGE` for uplink frames; that name is
transport attribution, not authentication.

## Migration recipes

### 1. Replace the entry point

```python
# Old
server = McbeServerFacade(hook=hook)

# New
server = McbeServer(hook=hook)
```

Do not wrap your hooks in a background task. The managed queues keep the reader
free while a hook awaits a command or capability reply.

### 2. Replace capability calls

```python
# Old
service = AddonBridgeService(AddonBridgeSettings())
response = await service.request(state, "get_player_snapshot", params)

# New
response = await server.v2.request(
    state.id, "get_player_snapshot", {"target": player_name}
)
```

The new call returns the response envelope, and the data of a successful call is
under `result`. A remote protocol failure raises `RemoteCallError` with a
`code`. There is no longer a v1 result wrapper.

### 3. Replace capability registration

Python:

```python
registration = server.v2.registry.register("demo.echo", handler, validate=validate)
```

Addon:

```typescript
import { registerCapability } from "./bridge/router";

const registration = registerCapability("demo.echo", (_method, payload, context) => ({
  text: payload.text,
  metadata: context.metadata,
}));
```

Registering a duplicate name requires `replace: true`. Unregistering affects
only future calls.

### 4. Replace UI / session / approval / text-response flows

Model each flow as a V2 method or notification:

- a UI submission is a request from the addon to a Python handler;
- an approval decision is a request or notification with your own stable method
  name and schema;
- streamed text is a `stream/1` producer/consumer, not a chunked
  `mcbews:text_resp` frame;
- player-facing rendering remains your `ResponseSink` responsibility.

The SDK no longer interprets these payloads or exposes typed DTOs for them.

### 5. Install the matching addon

[Download the companion addon or build it from source](getting-started.md)
for the same revision as your Python wheel. If a pack is already installed,
[replace it](#replace-addon) before importing the new build.

## Version numbers

| Version axis | Current value | Meaning |
| --- | --- | --- |
| Python SDK | `0.4.5` | Defaults to 400 UTF-8 bytes per outbound command |
| npm project | `0.4.5` | Addon build project; private, not an npm release |
| Pack header and modules | `1.1.4` | Behavior/resource pack deployment version |
| Wire protocol | `MCBEWS/2` | Message and negotiation contract |
| Script API dependencies | server `2.8.0`, server-ui `2.1.0` | Game-provided APIs |
| Gametest | pack `1.0.0-beta`; npm `1.0.0-beta.1.26.30-stable` | Engine module declaration and matching development package |
| Minimum engine | `[1, 26, 30]` | Declared game target; validate the actual game build separately |

A pack version is made of three integers, so it cannot carry the SDK's
pre-release suffix. Keep the Python and addon artifacts of one release
together. Upgrading a Script API dependency does not change the wire protocol
and does not decide the SDK version.

Pack `1.1.3` can receive the shorter commands sent by SDK `0.4.5`. You can keep
it when upgrading the Python host. Pack `1.1.4` also uses the new default in
the TypeScript downlink helpers.

<a name="replace-addon"></a>

## Replace the installed addon

If MCBE-WS-SDK is not installed, skip to the [first-time setup](getting-started.md#world-setup).
For packs older than `1.1.3`, upgrade to `1.1.4` or rebuild your custom addon
with SDK `0.4.5` to pick up the uplink fix. Updating Python alone leaves the old `tell`
sender in the game. Default, base and custom builds that use the repository manifests
still share the same identity and version within a release. [Minecraft
ignores imports with the same pack UUID and an equal or lower version](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/addonsreference/packmanifest?view=minecraft-bedrock-stable#header).
Use the steps below for a clean upgrade, to switch variants at the same
version, or to roll back to an earlier version.

1. Stop the Python host and leave the affected worlds. Back up those worlds and
   keep the previous `.mcaddon` file for rollback.
2. In every world that uses MCBE-WS-SDK, deactivate its behavior and resource
   packs. If the resource pack is active globally, deactivate it there too.
3. Use the platform's pack storage management to remove the installed
   **MCBE-WS-SDK** behavior pack and resource pack. Leave worlds, saves and
   unrelated packs in place.
4. Import the selected `.mcaddon`. Open the target world's settings, enable
   **Experiments → Beta APIs**, and activate the new behavior pack and its
   companion resource pack. Enter the world again.

## Verify the current build {#verify-addon}

Start the matching Python host and reconnect with `/wsserver`. Confirm
`READY_V2` and a read-only `!player` snapshot. A snapshot alone cannot identify
the variant; check one more read-only call:

- **Default:** `demo.ticks` yields items (try `!stream 2` in the addon example).
- **Base:** `demo.echo` returns `UNSUPPORTED_METHOD` (try `!echo hello`).
- **Custom greeting example:** [`custom.greet`](extension-authors.md#custom-capability)
  returns `Hello, Alex!` for `{"name": "Alex"}`. For another extension, check a
  read-only method unique to that build.

## Rollback and deployment

1. Keep the current wheel, addon archive, host configuration and Python
   environment available for rollback. Record their versions and source.
2. From the directory containing the release wheel, install it in a separate
   environment:

   ```bash
   python -m venv .venv-next
   .venv-next/bin/pip install ./mcbe_ws_sdk-0.4.3-py3-none-any.whl
   ```

   On Windows, use `.venv-next\Scripts\pip` instead. Install your host's own
   dependencies there and migrate its API calls before switching traffic.
3. [Replace the installed addon](#replace-addon) with the matching release.
   Start the updated host in the new environment and
   [verify the build](#verify-addon) before accepting traffic.

**To roll back**, use the [same replacement procedure](#replace-addon) with
the saved addon archive, even if its pack version is lower. Restore the world
backup before activating the saved pack only if the world state also needs to
be reverted. Start the previous host in its saved environment, reconnect and
verify it against its own protocol and capability set. To restore MCBEWS/1,
you must redeploy both V1 components; the current SDK has no V1 mode.

Reconnecting creates a new epoch and session. Requests, streams, approvals and
fragment state do not carry over. Executed world commands are not undone or
automatically replayed.

## What did not change

- `PlayerMessageEvent.sender` is still the authoritative player identity.
- `NoOpHook`, `ConnectionHook`, `ResponseSink`, `OutboundText`,
  `SystemNotification` and `McbeOutboundDelivery` keep their roles.
- Native event subscriptions and interceptors work as before.
- Sentence-aware splitting is unchanged. Native commands are never split.
- Automated tests do not prove live-game support; verify the target game
  version, platform and addon loading separately.
