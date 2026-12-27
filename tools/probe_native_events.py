"""Probe native Bedrock events through McbeServer. See native-events.md."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from threading import Thread

from mcbe_ws_sdk import (
    ConnectionState,
    McbeServer,
    MinecraftCommandResponse,
    MinecraftErrorFrame,
    NativeEvent,
    NoOpHook,
    WsEventType,
    configure_logging,
)

CHECKLIST = Path(__file__).with_name("native-events.md")
AUTO = {
    "PlayerTeleported": "tp @s ~ ~ ~1 true",
    "ItemAcquired": "give @s stone 1",
    "EntitySpawned": "summon chicken ~ ~ ~",
    "BlockPlaced": "setblock ~2 ~ ~ stone keep",
}


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def catalog():
    """Read all steps regardless of previous manual results."""
    entries = {}
    batch = None
    for line in CHECKLIST.read_text(encoding="utf-8").splitlines():
        if heading := re.match(r"## ([1-7]) ", line):
            batch = int(heading[1])
        if line.startswith("- ["):
            row = re.fullmatch(r"- (\[[ xX-]\]) `([A-Za-z]+)` (.+)", line)
            if not row or not batch or row[2] in entries:
                raise ValueError(f"Invalid checklist row: {line}")
            entries[row[2]] = (batch, row[3], row[1])
    if len(entries) != 87:
        raise ValueError(f"Expected 87 wiki events, found {len(entries)}")
    return entries


def options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="List manual steps")
    mode.add_argument("--report", action="store_true", help="Summarize saved connections")
    mode.add_argument(
        "--timeline",
        action="store_true",
        help="Show events in arrival order; filter with --only or --batch",
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--batch",
        type=int,
        choices=range(1, 8),
        help="Focus on one batch without limiting subscriptions",
    )
    selection.add_argument("--only", help="Observe only these comma-separated event names")
    parser.add_argument(
        "--native-only", action="store_true", help="Skip V2 negotiation and lease renewal"
    )
    parser.add_argument(
        "--guided", action="store_true", help="Prompt for each action instead of recording freely"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Save every raw packet in the timeline (may contain private data)",
    )
    parser.add_argument(
        "--auto", action="store_true", help="Allow the auto command to modify the test world"
    )
    parser.add_argument("--output", type=Path, default=Path("artifacts/native-events"))
    parser.add_argument("--game-version", default="unknown")
    parser.add_argument("--platform", default="unknown")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    args.entries = catalog()
    args.names = list(args.entries)
    if args.only is not None:
        args.names = list(dict.fromkeys(n.strip() for n in args.only.split(",")))
        for name in args.names:
            if name not in args.entries:
                parser.error(f"Unknown event: {name!r} (case-sensitive)")
    args.steps = [n for n in args.names if not args.batch or args.entries[n][0] == args.batch]
    return args


def timeline(args):
    """Stream events in callback order, distinguishing older sampled runs."""
    selected = set(args.steps)
    for result in sorted(args.output.glob("*/results.json")):
        data = json.loads(result.read_text(encoding="utf-8"))
        print(data.get("mode", "v2"), data["started"], "→", data.get("ended", "end not recorded"))
        path = result.with_name("timeline.jsonl")
        if not path.exists():
            print(result.parent.name, "Older run: retained samples only")
            path = result.with_name("events.jsonl")
        else:
            print(result.parent.name, "Event timeline (UTC)")
        if path.exists():
            with path.open(encoding="utf-8") as stream:
                for line in stream:
                    entry = json.loads(line)
                    if "phase" in entry:
                        print(entry["time"], "[phase]", entry["phase"])
                    elif entry["name"] in selected:
                        target = entry.get("target")
                        label = f" [watching {target}]" if target else ""
                        print(entry["time"], entry["name"] + label)


def markdown(data):
    rows = data["events"]
    observed = sum(bool(r["count"]) for r in rows.values())
    total = sum(r["count"] for r in rows.values())
    lines = [
        f"## {data['game_version']} / {data['platform']} · {data['started']}",
        "",
        f"Mode: {data.get('mode', 'v2')} · End: {data.get('ended', 'end not recorded')}",
        "",
        f"Connection: `{data['connection']}` · **{observed} event types, {total} packets**",
        "",
        "Window counts show when packets arrived, not which action triggered them.",
        "",
        "|Event|Session status|Total|First / last (UTC)|Action windows and hits|",
        "|---|---|---:|---|---|",
    ]
    for name, row in sorted(rows.items(), key=lambda pair: -pair[1]["count"]):
        windows = ", ".join(
            f"{w['start'][11:23]}–{w['end'][11:23]} {w['action']}:{w['hits']}"
            for w in row["windows"]
        )
        times = " / ".join(row[k][11:23] for k in ("first", "last") if k in row)
        lines.append(f"|{name}|{row['status']}|{row['count']}|{times}|{windows or '—'}|")
    return "\n".join(lines) + "\n"


def report(root):
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("*/results.json"))]
    if not runs:
        print("No saved connections.")
        return
    observed = {n for d in runs for n, row in d["events"].items() if row["count"]}
    title = f"Connections: {len(runs)} · Distinct events observed: {len(observed)}/87"
    path = root / "report.md"
    path.write_text(f"# {title}\n\n" + "\n".join(map(markdown, runs)), encoding="utf-8")
    print(title, path)


class Session:
    """Keep evidence and manual observation windows local to one ready connection."""

    def __init__(self, state, args):
        self.state = state
        self.args = args
        self.path = args.output / (datetime.now(UTC).strftime("%Y%m%d-%H%M%S-") + str(state.id))
        self.path.mkdir(parents=True, mode=0o700)
        self.rows = {n: {"status": "UNTESTED", "count": 0, "windows": []} for n in args.entries}
        self.data = {
            "connection": str(state.id),
            "mode": "native-only" if args.native_only else "v2",
            "started": now(),
            "game_version": args.game_version,
            "platform": args.platform,
            "events": self.rows,
            "errors": [],
        }
        self.timeline = (self.path / "timeline.jsonl").open("a", encoding="utf-8", buffering=1)
        self.current = None
        self.requests = {}
        self.index = 0
        self.ready = False
        self.closed = False

    def save(self):
        tmp = self.path / "results.tmp"
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path / "results.json")
        (self.path / "report.md").write_text(markdown(self.data), encoding="utf-8")

    def observe(self, event: NativeEvent):
        row = self.rows[event.name]
        row.update(status="OBSERVED", count=row["count"] + 1, last=now())
        entry = {"time": row["last"], "name": event.name}
        if self.current:
            entry["target"] = self.current
        if self.args.full:
            entry["packet"] = event.packet
        print(json.dumps(entry, ensure_ascii=False), file=self.timeline)
        if row["count"] == 1:
            print("Received", event.name)
            row["first"] = row["last"]
            row["fields"] = {
                part: {k: type(v).__name__ for k, v in event.packet[part].items()}
                for part in ("header", "body")
            }
        if row["count"] <= 3:
            sample = {"time": row["last"], "name": event.name, "packet": event.packet}
            with (self.path / "events.jsonl").open("a", encoding="utf-8") as f:
                print(json.dumps(sample, ensure_ascii=False), file=f)

    def begin(self, name):
        self.current = name
        self.start = now()
        self.baseline = self.rows[name]["count"]
        self.data["active"] = {"name": name, "start": self.start, "baseline": self.baseline}
        self.save()

    def finish(self, action, **details):
        name = self.current
        self.current = None
        self.data.pop("active")
        self.record(name, self.start, self.baseline, action, **details)

    def close(self):
        self.closed = True
        self.timeline.close()
        self.data["ended"] = now()
        if self.current:
            self.finish("interrupted")
        else:
            self.save()

    def prompt(self):
        if not self.args.guided:
            print(
                "Recording freely. Type status for counts or q to save and quit. "
                "Use mark EVENT to start a window and done to end it."
            )
            return
        if self.index == len(self.args.steps):
            print("Checklist complete. Still listening. Type status for counts or q to quit.")
            return
        self.begin(self.args.steps[self.index])
        batch, text, _ = self.args.entries[self.current]
        print(f"[{self.index + 1}/{len(self.args.steps)}] Batch {batch} · {self.current}: {text}")
        print("Press Enter after the action, or type skip / blocked / retry / status / q")

    def record(self, name, start, baseline, action, **details):
        row = self.rows[name]
        hits = row["count"] - baseline
        row["windows"].append(dict(start=start, end=now(), action=action, hits=hits, **details))
        if row["status"] in ("SUBSCRIBED", "BLOCKED"):
            if action in ("manual", "auto"):
                row["status"] = "NOT_OBSERVED"
            elif action == "blocked":
                row["status"] = "BLOCKED"
        print(f"{name}: {action}, {hits} in window, {row['count']} total")
        self.save()

    async def automatic(self):
        client = self.state.command_client
        if not self.args.auto or client is None:
            print("Automatic commands are unavailable.")
            return
        if self.current:
            self.finish("interrupted")
        for name, command in AUTO.items():
            if name not in self.args.steps or self.rows[name]["status"] == "REJECTED":
                continue
            self.begin(name)
            print(command)
            try:
                response = await client.run(command)
                code = response.body.get("statusCode")
                await asyncio.sleep(2)
            except Exception as exc:
                code = type(exc).__name__
            if self.closed:
                return
            action = "auto" if code == 0 else "command_error"
            self.finish(action, command=command, result=code)
        self.prompt()

    async def handle(self, command):
        if command == "status":
            self.save()
            for name in self.args.steps:
                row = self.rows[name]
                print(name, row["status"], row["count"])
        elif not self.ready:
            print("Not ready. Check subscriptions or reconnect.")
        elif command.startswith("phase ") and command[6:].strip():
            entry = {"time": now(), "phase": command[6:].strip()}
            print(json.dumps(entry, ensure_ascii=False), file=self.timeline)
            print(entry["time"], "[phase]", entry["phase"], self.state.id)
        elif command == "auto":
            await self.automatic()
        elif not self.args.guided:
            if command.startswith("mark "):
                target = command[5:].strip().lower()
                name = next((n for n in self.args.names if n.lower() == target), None)
                if not name:
                    print("Specify an event currently being monitored.")
                    return
                if self.current:
                    self.finish("interrupted")
                self.begin(name)
                print(name, self.args.entries[name][1], "Type done when finished.")
            elif self.current and command in ("done", "blocked", "skip"):
                self.finish("manual" if command == "done" else command)
            else:
                self.prompt()
        elif self.current and command in ("", "skip", "blocked", "retry"):
            self.finish(command or "manual")
            if command != "retry":
                self.index += 1
            self.prompt()
        else:
            print("Type status for progress or q to quit.")


class NativeProbeServer(McbeServer):
    """Skip only the V2 admission task for this local transport experiment."""

    async def _admit(self, state, websocket):
        # The SDK has already sent the Bedrock handshake and subscribed to PlayerMessage.
        # Keep the regular reader, observation lanes and disconnect cleanup intact.
        state.admission_state = "NATIVE_PROBE"
        state.ready = True
        await self._emit_event(state, WsEventType.CONNECTED, state)
        await self._invoke_hook(
            state,
            self._hook.on_connected,
            state,
            lane="connection",
            label="on_connected",
            log_event="hook_on_connected_failed",
        )


class Probe(NoOpHook):
    """Observe SDK subscriptions without intercepting game traffic."""

    def __init__(self, args):
        self.args = args
        self.sessions = {}

    def server(self):
        server_type = NativeProbeServer if self.args.native_only else McbeServer
        server = server_type(hook=self)
        bus = server.manager.event_bus
        # Keep outgoing IDs and replies on the same ordered observation lane.
        bus.subscribe(WsEventType.RAW_OUTBOUND, self.outbound)
        bus.subscribe(WsEventType.ERROR, self.failure)
        bus.subscribe(WsEventType.COMMAND_RESPONSE, self.failure)
        return server

    def outbound(self, state, payload):
        session = self.sessions.get(state.id)
        if session:
            frame = json.loads(payload)
            header = frame.get("header", {})
            if header.get("messagePurpose") == "subscribe":
                session.requests[header["requestId"]] = frame["body"]["eventName"]

    def failure(self, state, frame: MinecraftErrorFrame | MinecraftCommandResponse):
        session = self.sessions.get(state.id)
        code = frame.body.get("statusCode")
        if not session or (isinstance(frame, MinecraftCommandResponse) and code in (None, 0)):
            return
        name = session.requests.get(frame.request_id)
        session.data["errors"].append(
            {"time": now(), "name": name, "request": frame.request_id, "code": code}
        )
        if name and not session.rows[name]["count"]:
            session.rows[name]["status"] = "REJECTED"
        print("Game error", name or "no matching subscription", code)

    async def on_connected(self, state: ConnectionState):
        session = Session(state, self.args)
        self.sessions[state.id] = session
        for name in self.args.names:
            row = session.rows[name]
            try:
                await state.native_events.subscribe(name, session.observe)
            except Exception as exc:
                # The SDK closes the entire registry after a send failure.
                for item in session.rows.values():
                    if item["status"] == "SUBSCRIBED":
                        item["status"] = "ERROR"
                row.update(status="ERROR", error=type(exc).__name__)
                session.save()
                print("Subscription failed. Reconnect:", name, exc)
                return
            if row["status"] == "UNTESTED":
                row["status"] = "SUBSCRIBED"
        session.ready = True
        session.save()
        print("Listening for events:", len(self.args.names), session.path)
        if self.args.auto:
            print("auto can teleport you, give items, summon a chicken or place stone.")
        session.prompt()

    async def on_disconnected(self, state: ConnectionState):
        session = self.sessions.pop(state.id, None)
        if session:
            session.close()
            print("Disconnected. Saved to:", session.path)


async def run(args):
    configure_logging("WARNING")
    probe = Probe(args)
    server = probe.server()
    loop = asyncio.get_running_loop()
    commands = asyncio.Queue()

    def console():
        # A blocked terminal read must not keep asyncio shutdown waiting for stdin.
        for line in sys.stdin:
            command = line.strip().lower()
            loop.call_soon_threadsafe(commands.put_nowait, command)
            if command == "q":
                return

    async def interact():
        while True:
            command = await commands.get()
            if command == "q":
                await server.stop()
                return
            if len(probe.sessions) != 1:
                print("This command requires exactly one active connection.")
                continue
            await next(iter(probe.sessions.values())).handle(command)

    async def checkpoint():
        while True:
            await asyncio.sleep(5)
            for session in probe.sessions.values():
                session.save()

    host = "<computer LAN IP>" if args.host == "0.0.0.0" else args.host
    mode = (
        "native only, no V2 negotiation or renewal"
        if args.native_only
        else "waiting for V2 negotiation"
    )
    print(f"In game, enter /wsserver {host}:{args.port} ({mode}).")
    print("Type phase NAME to mark the timeline, e.g. phase menu.")
    if "unknown" in (args.game_version, args.platform):
        print("Use --game-version and --platform to record the test environment.")
    if sys.stdin.isatty():
        Thread(target=console, daemon=True).start()
    async with asyncio.TaskGroup() as tasks:
        ui = tasks.create_task(interact())
        writer = tasks.create_task(checkpoint())
        try:
            await server.run_lifetime(args.host, args.port)
        finally:
            ui.cancel()
            writer.cancel()
            for session in probe.sessions.values():
                session.close()


def main():
    args = options()
    if args.list:
        for name in args.steps:
            batch, text, mark = args.entries[name]
            print(batch, mark, name, text)
    elif args.timeline:
        timeline(args)
    elif args.report:
        report(args.output)
    else:
        with suppress(KeyboardInterrupt):
            asyncio.run(run(args))


if __name__ == "__main__":
    main()
