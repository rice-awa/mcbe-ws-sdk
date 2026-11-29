"""Checks for mismatched inputs to the integration download."""

import io
import subprocess
import sys
import tomllib
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def _write_addon(path: Path, script: str) -> None:
    with ZipFile(path, "w") as addon:
        for kind, suffix in (("behavior", "bp"), ("resource", "rp")):
            manifest = ROOT / "addon" / f"{kind}_packs" / "mc-ws-sdk" / "manifest.json"
            data = io.BytesIO()
            with ZipFile(data, "w") as pack:
                pack.write(manifest, "manifest.json")
                if kind == "behavior":
                    pack.writestr("scripts/main.js", script)
            addon.writestr(f"{path.stem}_{suffix}.mcpack", data.getvalue())


def _bundle(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / "bundle_integration.py"), ".", ".", "bundle"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )


def test_bundle_rejects_wheel_from_a_different_version(tmp_path: Path) -> None:
    with ZipFile(tmp_path / "sdk.whl", "w") as wheel:
        wheel.writestr("mcbe_ws_sdk.dist-info/METADATA", "Name: mcbe-ws-sdk\nVersion: 0.0\n")
    result = _bundle(tmp_path)
    assert result.returncode == 1
    assert "package name or version does not match pyproject.toml" in result.stderr
    assert not (tmp_path / "bundle").exists()


def test_bundle_rejects_a_base_addon_with_demo_capabilities(tmp_path: Path) -> None:
    with ZipFile(tmp_path / "sdk.whl", "w") as wheel:
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        wheel.writestr(
            "mcbe_ws_sdk.dist-info/METADATA",
            f"Name: {project['name']}\nVersion: {project['version']}\n",
        )
        manifest = "mcbe_ws_sdk/profiles/mcbews_v2/manifest.json"
        wheel.write(ROOT / "src" / manifest, manifest)
    script = (
        '["MCBEWS/2", "get_player_snapshot", "get_inventory_snapshot", '
        '"demo.echo", "demo.ticks", "run_world_command"];'
    )
    _write_addon(tmp_path / "mc-ws-sdk.mcaddon", script)
    _write_addon(tmp_path / "mc-ws-sdk-base.mcaddon", script)

    result = _bundle(tmp_path)
    assert result.returncode == 1
    assert "mc-ws-sdk-base.mcaddon: bundled script does not match" in result.stderr
    assert not (tmp_path / "bundle").exists()
