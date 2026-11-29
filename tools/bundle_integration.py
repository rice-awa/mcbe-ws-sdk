#!/usr/bin/env python3
"""Collect a wheel, both Minecraft addon variants, and the snapshot quickstart."""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import tomllib
from email.parser import BytesParser
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACK = "mc-ws-sdk"
PACK_MANIFEST = Path(PACK, "manifest.json")
PROTOCOL_MANIFEST = "mcbe_ws_sdk/profiles/mcbews_v2/manifest.json"
SNAPSHOTS = ("get_player_snapshot", "get_inventory_snapshot")
DEMO = ("demo.echo", "demo.ticks", "run_world_command")


def _check_wheel(wheel: Path) -> tuple[dict[str, str], str]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    with ZipFile(wheel) as archive:
        metadata_files = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        if len(metadata_files) != 1:
            raise ValueError(f"{wheel.name}: expected one .dist-info/METADATA file")
        metadata = BytesParser().parsebytes(archive.read(metadata_files[0]), headersonly=True)
        if (metadata["Name"], metadata["Version"]) != (project["name"], project["version"]):
            raise ValueError(f"{wheel.name}: package name or version does not match pyproject.toml")
        manifest = json.loads(archive.read(PROTOCOL_MANIFEST))
    if manifest != json.loads((ROOT / "src" / PROTOCOL_MANIFEST).read_bytes()):
        raise ValueError(f"{wheel.name}: wire manifest does not match this checkout")
    sdk = {"name": metadata["Name"], "version": metadata["Version"], "file": wheel.name}
    return sdk, manifest["protocol"]


def _check_addon(path: Path, *, base: bool, protocol: str) -> dict[str, object]:
    pack_stem = path.stem
    members = {
        "behavior_packs": f"{pack_stem}_bp.mcpack",
        "resource_packs": f"{pack_stem}_rp.mcpack",
    }
    with ZipFile(path) as addon:
        if sorted(addon.namelist()) != sorted(members.values()):
            raise ValueError(f"{path.name}: expected one behavior pack and one resource pack")
        for kind, member in members.items():
            with ZipFile(io.BytesIO(addon.read(member))) as pack:
                manifest = json.loads(pack.read("manifest.json"))
                expected = json.loads((ROOT / "addon" / kind / PACK_MANIFEST).read_bytes())
                if manifest != expected:
                    raise ValueError(f"{member}: manifest does not match this checkout")
                if kind == "behavior_packs":
                    (entry,) = [m["entry"] for m in manifest["modules"] if m["type"] == "script"]
                    script = pack.read(entry).decode("utf-8")
                    header = manifest["header"]
    capabilities = SNAPSHOTS if base else (*SNAPSHOTS, *DEMO)
    # Both variants have identical manifests; check the compiled entry to catch a swapped build.
    if any(name not in script for name in (protocol, *capabilities)) or (
        base and any(name in script for name in DEMO)
    ):
        raise ValueError(f"{path.name}: bundled script does not match its protocol or variant")
    return {
        "file": path.name,
        "pack_version": header["version"],
        "min_engine_version": header["min_engine_version"],
        "capabilities": capabilities,
    }


def bundle(addon_dir: Path, python_dist: Path, output: Path) -> None:
    """Validate the build outputs and create a fresh download directory."""
    wheels = list(python_dist.glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError(f"{python_dist}: expected exactly one wheel, found {len(wheels)}")
    (wheel,) = wheels
    sdk, protocol = _check_wheel(wheel)
    default = addon_dir / f"{PACK}.mcaddon"
    base = addon_dir / f"{PACK}-base.mcaddon"
    metadata = {
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "sdk": sdk,
        "wire_protocol": protocol,
        "variants": {
            "default": _check_addon(default, base=False, protocol=protocol),
            "base": _check_addon(base, base=True, protocol=protocol),
        },
    }
    quickstart = ROOT / "examples" / "player-snapshot" / "server.py"
    if not quickstart.is_file():
        raise ValueError(f"missing quickstart: {quickstart}")

    output.mkdir()
    for file in (wheel, default, base, quickstart):
        shutil.copyfile(file, output / file.name)
    (output / "build-info.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("addon_dir", type=Path, help="directory containing both .mcaddon builds")
    parser.add_argument("python_dist", type=Path, help="directory containing the wheel")
    parser.add_argument("output", type=Path, help="new directory for the integration download")
    args = parser.parse_args()
    try:
        bundle(args.addon_dir, args.python_dist, args.output)
    except (BadZipFile, KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
