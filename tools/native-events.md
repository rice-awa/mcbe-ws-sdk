# Bedrock native event probe

From the repository root, use a Python environment with this SDK installed. Run on a trusted network with a disposable copy of your world. For the default V2 mode, enable the companion addon and **Experiments → Beta APIs** in the target world. Without Beta APIs the scripts will not load.

```bash
python tools/probe_native_events.py --list --batch 1
python tools/probe_native_events.py --host 127.0.0.1 --guided --batch 1
```

Use the `/wsserver` command printed at startup. If port 8080 or your chosen `--port` is busy, the probe automatically switches to a free port and prints the new number. For another device, omit `--host` (binds all interfaces) and use the computer's LAN address. Supply `--game-version` and `--platform` to identify the run.

## Record an action

Wait for `Listening`, then send a chat message as a control. In guided mode, perform the displayed step, wait a few seconds, then press Enter. Use `retry`, `skip` or `blocked` as needed. The checklist shows prior results. Each connection starts with fresh counts.

Without `--guided`, play freely. To measure one action, type `mark ScreenChanged`, open Settings, then type `done`. Switching targets, starting automatic commands or disconnecting interrupts an open window. Type `status` for counts or `q` to save and quit. Interactive commands require one active connection.

- `--batch` focuses prompts, counts and automatic commands while listening for all 87 events. `--only BlockPlaced,BlockBroken` registers just those observers. The SDK keeps its chat subscription.
- `--auto` enables the `auto` command. In a clear, flat single-player test world with inventory space, it can teleport you, give you stone, summon a chicken and place stone, depending on the selection.

## Does the connection survive leaving a world?

```bash
python tools/probe_native_events.py --native-only --batch 5
```

Native-only mode keeps WebSocket heartbeats and subscriptions without the addon, V2 negotiation or lease renewal.

1. Place and break a block. Confirm both events, type `phase leave`, then leave the world without closing the client.
2. Type `phase menu` at the main menu. Stay for at least 90 seconds. Adjust and restore the volume, then switch away and back.
3. Type `phase rejoin`, return to the same world **without reconnecting**, and repeat the block actions. Optionally mark `phase other` before trying another test world.
4. Type `q`. Compare connection IDs and timestamps. Repeat without `--native-only` for a V2 control under the same conditions. A failed V2 renewal can close the connection.

Phase markers do not change subscriptions or end an action window. Block events on the same connection after rejoining show continuity. Only packets during the menu phase show delivery there. Silence alone does not establish a disconnect.

## Review a run

```bash
python tools/probe_native_events.py --timeline --only MenuShown,ScreenChanged,ScreenHeartbeat,OptionsUpdated,FocusLost,FocusGained,BlockPlaced,BlockBroken
python tools/probe_native_events.py --report
```

Each connection gets its own directory under `artifacts/native-events/` or `--output`. The combined report counts distinct events across connections.

- `timeline.jsonl` records UTC callback times, names, optional targets and phase markers. `--full` adds every raw packet. For older runs without a timeline, the viewer shows samples only.
- `events.jsonl` holds up to three raw packets per event even without `--full`. Keep captures private: they may contain chat, identifiers and coordinates.
- `results.json` and `report.md` update every five seconds and at disconnect. Window counts show timing, not causation.

`OBSERVED` means a packet arrived during the connection. `NOT_OBSERVED` means a completed step yielded no matching packet and none arrived elsewhere. `SUBSCRIBED` means registered only, `UNTESTED` means unregistered and `BLOCKED` means prerequisites were missing. `REJECTED` requires an error matching the subscription request ID. `ERROR` indicates a local subscription failure. Narrow the selection after an overload or disconnect.

## Event checklist

Across four captures through December 27, 2026 (Beijing time), `[x]` means a matching packet was captured, `[-]` means the action was tried without a matching packet, and `[ ]` means no attempt was recorded. A packet confirms delivery, not the proposed trigger. All three remain available for retesting. See the [field notes](../docs/reviews/2026-12-23-native-events-batch-1.zh.md) for packet counts.

The probe reads these [MCWiki event names](https://mcwiki.rice-awa.top/api/page/Tutorial%3AWebSocket?format=wikitext&pretty=true) offline. Preserve spelling, case and batch headings. These actions are proposed triggers. Mark events that precede subscription as blocked. Observe existing account, purchase and file operations only. Never spend money, sign out or erase data for a test.

## 1 Player actions

- [x] `PlayerMessage` Send plain chat text, not a command.
- [x] `PlayerTransform` Turn in place, then walk a few steps.
- [x] `PlayerTravelled` Walk and then sprint continuously.
- [x] `PlayerTeleported` Teleport to a known safe location with an in-game command.
- [x] `PlayerBounced` Drop onto a slime block from a low height without sneaking.
- [x] `PlayerDied` Die and respawn in a test copy with an empty inventory or Keep Inventory enabled.
- [x] `BlockBroken` Mine a stone block by hand or with a tool.
- [x] `BlockPlaced` Place a block manually.
- [x] `ItemAcquired` Walk over a dropped item to pick it up.
- [x] `ItemDropped` Drop one item from the hotbar.
- [x] `ItemUsed` Throw an egg or eat food.
- [-] `CraftingSessionCompleted` Craft at a crafting table, take the result and close the screen.
- [-] `ScreenChanged` Open your inventory, visit Settings and return to the game.

## 2 Items and interactions

- [x] `ItemCrafted` Take a crafting table output manually.
- [-] `ItemDestroyed` Wear out a tool in Survival mode.
- [-] `ItemEnchanted` Enchant an item at an enchanting table.
- [x] `ItemSmelted` Take the output from a furnace manually.
- [-] `PotionBrewed` Collect a finished potion from a brewing stand.
- [-] `CauldronUsed` Fill a cauldron with a water bucket.
- [-] `JukeboxUsed` Insert a music disc into a jukebox.
- [x] `MobInteracted` Feed wheat to a sheep.
- [x] `MobKilled` Kill a regular mob yourself.
- [ ] `BossKilled` Defeat a boss without a kill command.
- [x] `EntitySpawned` Run `/summon chicken`. For comparison, try a spawn egg in a separate window.
- [-] `VehicleExited` Enter a minecart and get out.
- [-] `SpecialMobBuilt` Build a snow golem with snow blocks and a carved pumpkin.
- [-] `BoardTextUpdated` Edit and save a board where supported.

## 3 Worlds and chunks

- [-] `ChunkChanged` Cross a chunk boundary from X=15 to X=16.
- [-] `ChunkLoaded` Travel beyond render distance into new terrain.
- [-] `ChunkUnloaded` Move far away and wait for the previous area to unload.
- [ ] `EndOfDay` Wait for a day to end naturally without time commands.
- [-] `PortalBuilt` Build and light a Nether portal.
- [-] `PortalUsed` Travel through an active Nether portal.
- [ ] `StartWorld` Enter a world from the main menu and check connection timing.
- [ ] `WorldGenerated` Check whether the connection persists while generating a new world.
- [ ] `WorldLoaded` Check whether the probe is ready when the world finishes loading.
- [ ] `WorldUnloaded` Leave the world and inspect the last events before disconnect.
- [ ] `WorldExported` Observe a scheduled world export.
- [ ] `WorldFilesListed` Open the world list and check the connection.

## 4 Multiplayer and connections

- [ ] `PlayerJoin` Have a second player join after the probe is ready.
- [ ] `PlayerLeave` Have the second player leave while the host stays.
- [ ] `ConnectionFailed` Observe a failed connection to another game.
- [ ] `JoinCanceled` Cancel joining another game while it is connecting.
- [ ] `MultiplayerConnectionStateChanged` Watch for a multiplayer connection state change.
- [ ] `MultiplayerRoundStart` Start a round in a round-based multiplayer game.
- [ ] `MultiplayerRoundEnd` Finish that round.
- [ ] `GameSessionStart` Check whether the probe is connected when a game session starts.
- [ ] `GameSessionComplete` End the session normally and check the last events before disconnect.

## 5 Client and screens

- [-] `ApiInit` Check whether initialization occurs after the probe is ready.
- [-] `AppPaused` Open the pause screen.
- [-] `AppResumed` Return to play from the pause screen.
- [-] `AppSuspended` Send the client to the background and check the connection.
- [-] `ConfigurationChanged` Resize the window or rotate the display.
- [ ] `FirstTimeClientOpen` Observe the first launch of a fresh installation without resetting data.
- [ ] `FocusGained` Switch back to the game window.
- [ ] `FocusLost` Switch to another window.
- [ ] `HardwareInfo` Observe startup and keep hardware details private.
- [ ] `MenuShown` Open the pause menu and leave it open.
- [ ] `OptionsUpdated` Adjust the volume and restore it.
- [ ] `performanceMetrics` Stay idle for a minute, then move around.
- [ ] `ScreenHeartbeat` Remain on one screen for a minute.
- [ ] `StartClient` Check whether client startup precedes subscription.
- [ ] `TextToSpeechToggled` Toggle text-to-speech and restore its previous setting.

## 6 Education and Agents

- [ ] `AgentCommand` Move the Agent one step.
- [ ] `AgentCreated` Create an Agent in a supported environment.
- [ ] `CameraUsed` Take a photo with the Education camera.
- [ ] `MascotCreated` Watch for this legacy event during Agent creation.
- [ ] `NpcPropertiesUpdated` Edit and save a test NPC's dialogue.
- [ ] `PortfolioExported` Observe a portfolio export.
- [ ] `SignInToEdu` Observe an Education sign-in.

## 7 Content and accounts

- [ ] `AdditionalContentLoaded` Check the connection while an addon loads.
- [ ] `AwardAchievement` Observe a naturally earned achievement in an eligible world.
- [ ] `FileTransmissionCancelled` Observe a cancelled file transfer.
- [ ] `FileTransmissionCompleted` Observe a file transfer finishing.
- [ ] `FileTransmissionStarted` Observe a file transfer starting.
- [ ] `HasNewContent` Watch for a new content notification in Marketplace.
- [ ] `LicenseCensus` Observe a routine license check.
- [ ] `PackImportStage` Observe a trusted pack being imported.
- [ ] `PurchaseAttempt` Observe the start of an existing purchase or mark blocked.
- [ ] `PurchaseResolved` Observe the outcome of that purchase or mark blocked.
- [ ] `RegionalPopup` Wait for a regional notice to appear naturally.
- [ ] `RespondedToAcceptContent` Observe a response to a world resource pack prompt.
- [ ] `SignInToXboxLive` Observe an Xbox sign-in.
- [ ] `SignOutOfXboxLive` Observe an Xbox sign-out.
- [ ] `UgcDownloadCompleted` Observe a user-generated content download finishing.
- [ ] `UgcDownloadStarted` Observe a user-generated content download starting.
- [ ] `UploadSkin` Observe a planned skin update.
