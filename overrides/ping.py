import asyncio
from mcbe_ws_sdk import McbeServer, NoOpHook


class PingHook(NoOpHook):
    async def on_player_message(
        self, state, event, parsed=None
    ):
        if event.message.strip() == "!ping":
            await state.command_client.run("say Pong!")


server = McbeServer(hook=PingHook())
asyncio.run(server.run_lifetime("127.0.0.1", 8080))
