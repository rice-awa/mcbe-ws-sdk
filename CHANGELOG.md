# Changelog

## Unreleased

### Added

- `state.native_events.subscribe_typed` accepts models for 16 captured Bedrock
  events, including player movement, block changes, crafting and mob interactions.
  See [native events](docs/native-events.md) for examples.

## 0.4.5

### Changed

- Lower the default outbound command budget from 461 to 400 UTF-8 bytes.
  BedrockOnLinux 1.26.71.1 disconnected on 428-byte tellraw and scriptevent
  commands. Explicit budgets up to 461 bytes still work on compatible clients.
  Receivers and uplink limits are unchanged. Pack 1.1.4 includes the new
  TypeScript send default. Existing pack 1.1.3 can still receive these commands.

## 0.4.4

### Added

- Pass a server-side TLS context in `WebsocketTransportConfig.ssl_context` to
  serve WSS directly. Plain WS remains the default. MCBEWS/2 and the addon
  are unchanged.

## 0.4.3

### Fixed

- Escape angle brackets in uplink frames before fragmentation so `tell` can
  carry comparison text in results and errors. If a response command still
  fails with `CommandError`, send one correlated error without running the
  handler again. Update to pack 1.1.3 or rebuild your custom addon.

## 0.4.2

### Fixed

- Escape angle brackets before splitting MCBEWS/2 downlink messages. This keeps
  comparisons such as `x >= 0` and `y <= 1` out of the Bedrock command parser,
  where affected fragments were associated with missing replies. The receiver
  restores the exact payload through JSON decoding. Escapes count toward the
  existing byte limits. Pack 1.1.2 remains compatible.

### Added

- Correlate downlink fragment numbers with native command status codes via
  `wire_request_id` in metadata-only diagnostics.

## 0.4.1

### Fixed

- Stop submitting observation events that no one subscribes to. Every inbound
  and outbound frame reached `_emit_event`, and a host without event-bus
  subscribers still paid a queue slot, a context copy and a task per frame on
  the serialised observation lane. A burst of roughly 200 frames overflowed the
  lane's queue and logged `business_queue_overflow` and
  `event_dispatch_overloaded` for work that could not reach anyone. Native
  events now skip the observer submit the same way when a connection holds no
  registration at all. Command correlation is unaffected: tracked responses are
  resolved before the event is emitted.
- Raise `DispatchSettings.event_queue_maxsize` from 256 to 1024. The lane runs
  one event at a time to preserve subscriber order, so its queue has to absorb
  a whole burst rather than drain alongside it.

## 0.4.0

### Breaking

- Remove the addon's built-in command denylist and allowlist.
  `run_world_command` is now an execution channel only; hosts authorize callers
  and decide command policy before invoking the capability. The exported
  `handleRunWorldCommand` no longer accepts a second `allowlist` argument, and
  `commandSafety.ts` is deleted.

### Deployment

- Raise the behavior and resource pack versions to `1.1.2` without changing
  their UUIDs, Script API dependencies, minimum engine or MCBEWS/2 wire
  format. Follow the [pack replacement guide](docs/migration.md#replace-addon)
  when switching variants or rolling back.

## 0.3.1

### Added

- Add `get_player_snapshot()` and typed snapshot results. The standalone
  `!player` example queries only the sender and prints the result to the
  Python terminal.
- Expose Python `V2Bridge.notify()` for one-way calls without reply waiters.
- Bundle the wheel, default and base addons, and the snapshot example from
  one build. Test requests, notifications and streams against
  `v0.3.0rc1` peers in both directions.

### Fixed

- Send implicit trace metadata only when the peer negotiates `metadata/1`;
  preserve explicit feature requirements and structured request errors.
- Reject invalid V2 capability names at registration and concurrent addon
  stream reads without losing a pending read.
- Wait for addon capability registration before answering the handshake.

### Deployment

- Raise the behavior and resource pack versions to `1.1.1` without changing
  their UUIDs, Script API dependencies, minimum engine or MCBEWS/2 wire
  format. Follow the [pack replacement guide](docs/migration.md#replace-addon)
  when switching variants or rolling back. In the target world, enable
  **Experiments → Beta APIs**.
- Automated checks cover the protocol and installed snapshot example.
  Minecraft in-game smoke tests and the deployment rollback drill were not
  completed for this release; see the [task list](docs/plans/ws-sdk-refactor/tasks.zh.md#最终交付要求)
  for the outstanding checks.

## 0.3.0rc1 — pre-release, never finalized

The `0.3.0` release line was superseded before a stable `0.3.0` existed; its
breaking changes and additions ship in `0.3.1`. The section below records what
that pre-release contained.

### Breaking changes

- Use `McbeServer` as the server entry point, with managed business lanes and
  protocol negotiation before player messages reach host callbacks.
- Use V2 (`MCBEWS/2`) for bidirectional requests, notifications, metadata and
  streams. Remove V1 APIs, codecs, routes, production assets and fallback.
- Remove SDK-owned UI chat, session, approval and text-response DTOs. Hosts
  register their own methods and notifications for application flows.
- Require the companion addon for connection setup in both examples. Example
  chat commands require the ASCII `!` prefix; ordinary chat stays silent.

### Added and improved

- Keep reads and reply correlation active while callbacks await capabilities
  or native commands; bound business, observation and outbound queues.
- Add capability registration, native event subscriptions and interception,
  trace context, diagnostic observers and orderly resource cleanup.
- Support incremental request streams with completion, cancellation and
  bounded slow-consumer handling.
- Target Script API server 2.8.0 / server-ui 2.1.0 and engine 1.26.30. Set pack
  deployment versions to 1.1.0, independently of the SDK and wire versions.
- Rewrite bilingual setup and migration documentation around the current API;
  document complete Python/addon upgrades and rollback.
- Repair the websockets CI matrix's reference to a removed V1-era test file.

### Command transport fixes

- Preserve literal selectors in both directions of the MCBEWS/2 carrier by
  JSON-escaping `@` before fragmentation and byte accounting.
- Let `run_world_command` accept an optional exact player name for execution
  context; the addon example's `!cmd` uses the sender. Calls without a player
  keep the overworld context. Report zero successful applications explicitly.
- Ship the demo capability set (`demo.echo`, the `demo.ticks` stream and
  `run_world_command`) in the default addon package; `--base` / `MCBE_BASE=1`
  builds the lean two-snapshot pack.
- Run `run_world_command` with the command denylist only; callers can
  pass an explicit allowlist to narrow it.
- Expose `StreamError.message` so hosts can render stream failures without
  parsing exception text.

## 0.2.1

- Accept an explicitly supplied `cid="default"` for session `switch` requests while
  continuing to reject omitted or blank targets.
- Add the `session-switch-default` MCBEWS/1 conformance vector and regenerate the
  reference Addon projection and Python fixture.

## 0.2.0

- Make MCBEWS/1 manifest, semantic version axes, stable error codes and wire
  vectors the SDK protocol authority.
- Add typed UI Chat, session, approval and text-response DTOs with trusted
  ToolPlayer classification and CID propagation.
- Emit text-response usage on the completion frame only and deliver session
  responses atomically with correlated `SESSION_RESPONSE_TOO_LARGE` errors.
- Synchronize the reference Addon protocol projection and bounded assembler.
