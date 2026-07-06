"""Mouse and keyboard input simulation.

Mouse positioning: hyprctl dispatch movecursor (native, pixel-accurate)
Mouse events: ydotool (click, scroll — events only, no positioning)
Key combos: hyprctl dispatch sendshortcut (native, can target windows)
Text typing: wtype (only remaining wtype use)
"""

import asyncio

from . import hyprctl
from .errors import InputError, require_tool

# ydotool button codes (hex)
# Separate down/up for reliable clicking on Wayland
_BUTTON_DOWN = {
    "left": "0x40",
    "right": "0x41",
    "middle": "0x42",
}
_BUTTON_UP = {
    "left": "0x80",
    "right": "0x81",
    "middle": "0x82",
}


async def move_cursor(x: int, y: int) -> None:
    """Move cursor to absolute coordinates using Hyprland's native cursor.move."""
    await hyprctl.dispatch(f"hl.dsp.cursor.move({{x = {int(x)}, y = {int(y)}}})")


async def click(button: str = "left", double: bool = False) -> None:
    """Click at the current cursor position using ydotool.

    Uses separate down/up events with a small delay for reliability.
    The combined 0xC0 code sometimes registers as a hold on Wayland.
    """
    require_tool("ydotool")
    down_code = _BUTTON_DOWN.get(button)
    up_code = _BUTTON_UP.get(button)
    if down_code is None:
        raise InputError(f"Unknown button: {button}. Use 'left', 'right', or 'middle'.")

    iterations = 2 if double else 1
    for i in range(iterations):
        # Button down
        proc = await asyncio.create_subprocess_exec(
            "ydotool", "click", down_code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise InputError(f"ydotool button down failed: {stderr.decode().strip()}")

        # Delay so the target app registers the press before release
        await asyncio.sleep(0.06)

        # Button up
        proc = await asyncio.create_subprocess_exec(
            "ydotool", "click", up_code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise InputError(f"ydotool button up failed: {stderr.decode().strip()}")

        # Post-click settle so the click event fully propagates
        await asyncio.sleep(0.05)

        if i < iterations - 1:
            await asyncio.sleep(0.05)


async def scroll(direction: str = "down", amount: int = 3) -> None:
    """Scroll the mouse wheel using ydotool."""
    require_tool("ydotool")
    # ydotool mousemove --wheel: positive Y = down, negative Y = up
    y_val = amount if direction == "down" else -amount
    proc = await asyncio.create_subprocess_exec(
        "ydotool", "mousemove", "--wheel", "-x", "0", "-y", str(y_val),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise InputError(f"ydotool scroll failed: {stderr.decode().strip()}")


async def drag(
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
    button: str = "left",
) -> None:
    """Drag from one position to another."""
    require_tool("ydotool")
    down_code = _BUTTON_DOWN.get(button)
    up_code = _BUTTON_UP.get(button)
    if down_code is None:
        raise InputError(f"Unknown button: {button}")

    # Move to start position
    await move_cursor(start_x, start_y)
    await asyncio.sleep(0.05)

    # Button down
    proc = await asyncio.create_subprocess_exec(
        "ydotool", "click", down_code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()

    await asyncio.sleep(0.05)

    # Move to end position
    await move_cursor(end_x, end_y)
    await asyncio.sleep(0.05)

    # Button up
    proc = await asyncio.create_subprocess_exec(
        "ydotool", "click", up_code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()


async def type_text(text: str, delay_ms: int = 0) -> None:
    """Type text using wtype."""
    require_tool("wtype")
    cmd = ["wtype"]
    if delay_ms > 0:
        cmd.extend(["-d", str(delay_ms)])
    cmd.extend(["--", text])

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise InputError(f"wtype failed: {stderr.decode().strip()}")


_VALID_MODS = {"CTRL", "SHIFT", "ALT", "SUPER", "MOD2", "MOD3", "MOD5"}


async def key_press(keys: str, target: str | None = None) -> None:
    """Press a key combination.

    For single keys (no modifiers): uses wtype for reliable Wayland input.
    For modifier combos (ctrl+c, alt+F4, etc.): uses Hyprland send_shortcut.

    Args:
        keys: Key combo like "ctrl+c", "alt+F4", "Return", "super+1"
        target: Optional window selector
    """
    parts = keys.split("+")
    if len(parts) == 1:
        # Single key — use wtype (more reliable than send_shortcut)
        key = hyprctl.shortcut_key(parts[0])
        if target:
            await hyprctl.focus_window(target)
        proc = await asyncio.create_subprocess_exec(
            "wtype", "-k", key,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise InputError(f"wtype failed: {stderr.decode().strip()}")
        return

    # Modifier combo — use Hyprland send_shortcut
    key = hyprctl.shortcut_key(parts[-1])
    mods_list = [p.upper() for p in parts[:-1]]
    for mod in mods_list:
        if mod not in _VALID_MODS:
            raise InputError(
                f"Unknown modifier: '{mod}'. "
                f"Valid modifiers: {', '.join(sorted(_VALID_MODS))}"
            )
    mods = " ".join(mods_list)

    fields = [f"mods = {hyprctl.lua_str(mods)}", f"key = {hyprctl.lua_str(key)}"]
    if target:
        fields.append(f"window = {hyprctl.lua_str(target)}")
    await hyprctl.dispatch(f"hl.dsp.send_shortcut({{{', '.join(fields)}}})")
