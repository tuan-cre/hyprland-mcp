"""Async wrappers for hyprctl IPC commands."""

import asyncio
import json
import re

from .errors import HyprctlError, require_tool


_KEY_ALIASES = {
    "Return": "return",
    "Enter": "return",
    "Escape": "escape",
    "Esc": "escape",
    "Space": "space",
    "Tab": "tab",
    "Backspace": "backspace",
    "Delete": "delete",
    "Del": "delete",
    "Insert": "insert",
    "Ins": "insert",
    "Home": "home",
    "End": "end",
    "Left": "left",
    "Right": "right",
    "Up": "up",
    "Down": "down",
    "PageUp": "page_up",
    "Page_Up": "page_up",
    "PageDown": "page_down",
    "Page_Down": "page_down",
}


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


def shortcut_key(key: str) -> str:
    """Normalize user-facing key names for hl.dsp.send_shortcut."""
    if key in _KEY_ALIASES:
        return _KEY_ALIASES[key]
    if len(key) == 1:
        return key.lower()
    if re.fullmatch(r"F\d{1,2}", key):
        return key.lower()
    return key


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
    attempts = 5 if "send_shortcut" in call else 2
    for attempt in range(attempts):
        proc = await asyncio.create_subprocess_exec(
            "hyprctl", "dispatch", call,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        out = (stdout.decode() + stderr.decode()).strip()
        if proc.returncode == 0 and not out.lstrip().lower().startswith("error:"):
            return out
        if attempt < attempts - 1:
            await asyncio.sleep(0.2 * (attempt + 1))
    raise HyprctlError(f"hyprctl dispatch '{call}' failed: {out}")
