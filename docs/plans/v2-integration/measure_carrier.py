"""Compare V2 carrier cost with and without an empty metadata field."""

from mcbe_ws_sdk.profiles.mcbews_v2.transport import COMMAND_PREFIX, fragment

PLAYER = "玩家😀"
ECHO = "玩家😀 @s " * 1000

CASES = {
    "player snapshot": (
        {"kind": "request", "method": "get_player_snapshot", "params": {"target": PLAYER}},
        {
            "kind": "response",
            "result": {
                "ok": True,
                "payload": {
                    "players": [
                        {
                            "name": PLAYER,
                            "health": 20,
                            "tags": ["builder"],
                            "location": {"x": 22, "y": 64, "z": -35},
                            "dimension": "minecraft:overworld",
                            "gameMode": "Survival",
                        }
                    ],
                },
            },
        },
    ),
    "inventory (36 items)": (
        {"kind": "request", "method": "get_inventory_snapshot", "params": {"target": "@a"}},
        {
            "kind": "response",
            "result": {
                "ok": True,
                "payload": {
                    "inventories": [
                        {
                            "player": PLAYER,
                            "size": 36,
                            "items": [
                                {
                                    "slot": slot,
                                    "typeId": "minecraft:diamond_pickaxe",
                                    "amount": 1,
                                    "nameTag": "工具😀 @s",
                                }
                                for slot in range(36)
                            ],
                        }
                    ],
                },
            },
        },
    ),
    "large echo": (
        {"kind": "request", "method": "demo.echo", "params": {"text": ECHO}},
        {"kind": "response", "result": {"text": ECHO, "metadata": {}}},
    ),
    "stream first item": (
        {"kind": "stream_open", "method": "demo.ticks", "params": {"count": 5}},
        {"kind": "stream_item", "seq": 0, "item": {"index": 0, "metadata": {}}},
    ),
}


def main() -> None:
    for name, (request, reply) in CASES.items():
        print(name)
        for direction, origin, body in (("down", "p", request), ("up", "a", reply)):
            for include_meta in (True, False):
                optional_meta = {"meta": {}} if include_meta else {}
                message = {"v": "MCBEWS/2", "id": "p.bench.1", **body, **optional_meta}
                frames = fragment(message, f"{origin}.bench.2", direction)
                prefix = COMMAND_PREFIX if direction == "down" else ""
                size = sum(len((prefix + frame).encode("utf-8")) for frame in frames)
                print(direction, "empty meta" if include_meta else "no meta", len(frames), size)


if __name__ == "__main__":
    main()
