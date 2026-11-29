"""Launch the existing live router against the chosen SDK and addon sources."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import mcbe_ws_sdk

from .test_v2_codec import ROOT, typescript


def baseline_peer() -> str | None:
    return os.environ.get("MCBE_V2_BASELINE_PEER")


async def start_live_router() -> asyncio.subprocess.Process:
    peer = baseline_peer()
    baseline = os.environ.get("MCBE_V2_BASELINE")
    env = os.environ.copy()
    env.pop("MCBE_V2_LIVE_ADDON_SCRIPTS", None)
    if peer is not None or baseline is not None:
        assert peer in {"python", "typescript"} and baseline, "select a baseline and a peer"
        assert env.get("MCBE_REQUIRE_CROSS_LANGUAGE") == "1", "mixed tests must not skip"
        root = Path(baseline).resolve(strict=True)
        candidate_src = ROOT / "src"
        baseline_src = root / "src"
        assert baseline_src.resolve() != candidate_src.resolve()
        expected_src = baseline_src if peer == "python" else candidate_src
        assert mcbe_ws_sdk.__file__ is not None
        assert Path(mcbe_ws_sdk.__file__).resolve() == expected_src / "mcbe_ws_sdk/__init__.py"
        if peer == "typescript":
            scripts = (root / "addon/scripts").resolve(strict=True)
            assert scripts != (ROOT / "addon/scripts").resolve()
            env["MCBE_V2_LIVE_ADDON_SCRIPTS"] = str(scripts)

    typescript([])
    process = await asyncio.create_subprocess_exec(
        "node",
        "addon/tests/v2-live.cjs",
        cwd=ROOT,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    assert process.stdin is not None and process.stdout is not None and process.stderr is not None
    try:
        line = await asyncio.wait_for(process.stdout.readline(), 15)
        if not line:
            raise AssertionError((await process.stderr.read()).decode())
        assert json.loads(line)["type"] == "ready"
    except BaseException:
        if process.returncode is None:
            process.kill()
        await process.wait()
        raise
    return process
