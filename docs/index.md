---
template: home.html
hide: [navigation, toc]
---

# Connect Minecraft to **Python**

A WebSocket SDK for Minecraft Bedrock Edition. Handle player events, run commands, and stream data from your world.

<!-- example -->

```python
--8<-- "overrides/ping.py"
```

<!-- setup -->

## Try the example {#try-it}

[Install the SDK and matching addon](getting-started.md), enable **Experiments → Beta APIs** in the target world, and activate the pack. Without Beta APIs its scripts won't load. Save the example as `server.py` and run `python server.py` on the same machine as Minecraft.

With [WebSockets enabled](getting-started.md#run-player), run `/wsserver 127.0.0.1:8080` in the game. After negotiation, type `!ping` in chat. The server runs `say Pong!` so everyone in the world can see the reply.

This local example accepts a single command. Your host decides which players can use commands and manages application state. For more examples, [try the addon server](getting-started.md#commands-in-the-examples).

## Build your host

Start with the [connection lifecycle](architecture.md), then [subscribe to native events](native-events.md) or [add a capability](extension-authors.md). The SDK defaults to negotiating [MCBEWS/2](protocol-v2.md) with the addon before dispatching player messages. The wire protocol and SDK versions are independent.

If a request fails, [trace it through the gateway](diagnostics.md). When upgrading, [check which SDK and addon to install together](migration.md).
