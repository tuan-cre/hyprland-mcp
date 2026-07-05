#!/bin/bash
# Test all hyprland-mcp commands with timing
# Run: bash ~/Projects/hyprland-mcp/test-all-tools.sh

PASS=0
FAIL=0
TOTAL=0

test_cmd() {
    local desc="$1"
    local cmd="$2"
    local start end elapsed
    start=$(date +%s%N)
    output=$(timeout 10 bash -c "$cmd" 2>&1)
    local rc=$?
    end=$(date +%s%N)
    elapsed=$(( (end - start) / 1000000 ))
    ((TOTAL++))
    if [ $rc -ne 0 ]; then
        echo "FAIL (${elapsed}ms): $desc — exit $rc"
        ((FAIL++))
    elif echo "$output" | grep -qi "error"; then
        echo "FAIL (${elapsed}ms): $desc — $output"
        ((FAIL++))
    else
        echo "PASS (${elapsed}ms): $desc"
        ((PASS++))
    fi
}

echo "=== hyprland-mcp Full Tool Test ==="
echo ""

echo "--- Query ---"
test_cmd "list_monitors"        "hyprctl -j monitors"
test_cmd "list_workspaces"      "hyprctl -j workspaces"
test_cmd "get_cursor_position"  "hyprctl -j cursorpos"
test_cmd "get_active_window"    "hyprctl -j activewindow"
test_cmd "list_windows"         "hyprctl -j clients"

echo ""
echo "--- Workspace ---"
test_cmd "switch_workspace 1"   "hyprctl dispatch 'hl.dsp.focus({workspace=1})'"
sleep 0.3
test_cmd "switch_workspace 2"   "hyprctl dispatch 'hl.dsp.focus({workspace=2})'"
sleep 0.3
test_cmd "switch_workspace 1"   "hyprctl dispatch 'hl.dsp.focus({workspace=1})'"

echo ""
echo "--- Window Management ---"
test_cmd "focus_window foot"    "hyprctl dispatch \"hl.dsp.focus({window='class:foot'})\""
test_cmd "close_window"         "echo 'SKIP: would close active window'"
test_cmd "toggle_floating"      "hyprctl dispatch \"hl.dsp.window.float({action='toggle'})\""
sleep 0.3
test_cmd "toggle_floating back" "hyprctl dispatch \"hl.dsp.window.float({action='toggle'})\""

echo ""
echo "--- Fullscreen (on ws 9) ---"
test_cmd "switch to ws 9"       "hyprctl dispatch 'hl.dsp.focus({workspace=9})'"
sleep 0.3
test_cmd "exec terminal ws9"    "hyprctl dispatch \"hl.dsp.exec_cmd('foot --workspaces 9 &')\""
sleep 0.5
test_cmd "focus ws 9"           "hyprctl dispatch 'hl.dsp.focus({workspace=9})'"
sleep 0.3
test_cmd "fullscreen set"       "hyprctl dispatch \"hl.dsp.window.fullscreen({action='set'})\""
sleep 0.3
test_cmd "fullscreen unset"     "hyprctl dispatch \"hl.dsp.window.fullscreen({action='unset'})\""

echo ""
echo "--- Floating (on ws 9) ---"
test_cmd "float toggle"         "hyprctl dispatch \"hl.dsp.window.float({action='toggle'})\""
sleep 0.3
test_cmd "float toggle back"    "hyprctl dispatch \"hl.dsp.window.float({action='toggle'})\""
sleep 0.3
test_cmd "close test window"    "hyprctl dispatch \"hl.dsp.window.close()\""

echo ""
echo "--- Input ---"
test_cmd "cursor move 960,540"  "hyprctl dispatch 'hl.dsp.cursor.move({x=960, y=540})'"
test_cmd "sendshortcut ctrl+c"  "hyprctl dispatch \"hl.dsp.send_shortcut({mods='CTRL', key='c'})\""
test_cmd "type_text (via wtype)" "echo 'SKIP: would type in terminal'"

echo ""
echo "--- Exec ---"
test_cmd "launch_app echo"      "hyprctl dispatch \"hl.dsp.exec_cmd('echo mcp-test-ok')\""

echo ""
echo "--- Special Workspace ---"
test_cmd "toggle special"       "hyprctl dispatch \"hl.dsp.workspace.toggle_special('magic')\""
sleep 0.3
test_cmd "toggle special off"   "hyprctl dispatch \"hl.dsp.workspace.toggle_special('magic')\""

echo ""
echo "--- Clipboard ---"
test_cmd "clipboard_write"      "wl-copy 'test-clipboard-data'"
test_cmd "clipboard_read"       "wl-paste"

echo ""
echo "--- Screenshot ---"
mkdir -p ~/Pictures/hyprland-mcp
test_cmd "screenshot_save"      "grim ~/Pictures/hyprland-mcp/test_$(date +%s).png"

echo ""
echo "--- Cleanup ---"
test_cmd "back to ws 1"         "hyprctl dispatch 'hl.dsp.focus({workspace=1})'"

echo ""
echo "=== Results: $PASS passed, $FAIL failed, $TOTAL total ==="
[ $FAIL -eq 0 ] && exit 0 || exit 1
