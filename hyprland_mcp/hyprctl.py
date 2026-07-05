"""Async wrappers for hyprctl IPC commands."""

import asyncio
import json

from .errors import HyprctlError, require_tool


async def query(command: str) -> dict | list:
    """Run a hyprctl query command and return parsed JSON.

    Example: query("monitors") → list of monitor dicts
    """
    require_tool("hyprctl")
    proc = await asyncio.create_subprocess_exec(
        "hyprctl", command, "-j",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise HyprctlError(f"hyprctl {command} failed: {stderr.decode().strip()}")
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as e:
        raise HyprctlError(f"Failed to parse hyprctl {command} output: {e}") from e


def lua_str(s: str) -> str:
    """Escape a Python string as a Lua double-quoted string literal."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


async def dispatch(call: str) -> str:
    """Run a Hyprland 0.55+ Lua dispatcher call.

    call must be a Lua expression like:
        hl.dsp.cursor.move({x = 100, y = 200})
        hl.dsp.focus({window = "class:firefox"})
        hl.dsp.send_shortcut({mods = "CTRL", key = "c"})

    Retries once on failure — Hyprland 0.55 has an initialization bug where
    send_shortcut (and possibly other dispatchers) fail on first use per session.
    See: https://github.com/hyprwm/Hyprland/discussions/14772
    """
    require_tool("hyprctl")
    for attempt in range(2):
        proc = await asyncio.create_subprocess_exec(
            "hyprctl", "dispatch", call,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        out = (stdout.decode() + stderr.decode()).strip()
        if proc.returncode == 0 and not out.lstrip().lower().startswith("error:"):
            return out
        if attempt == 0:
            await asyncio.sleep(0.1)
    raise HyprctlError(f"hyprctl dispatch '{call}' failed: {out}")
