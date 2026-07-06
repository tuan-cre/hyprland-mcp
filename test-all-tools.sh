#!/bin/bash
# Test all hyprland-mcp commands with state verification
# All window-affecting tests run on workspace 9 to protect active session
# Run: bash ~/Projects/hyprland-mcp/test-all-tools.sh

PASS=0
FAIL=0
TOTAL=0

# functions that need export for subshell action commands
query_hyprctl() { hyprctl -j "$@" 2>/dev/null; }
monitor_to_focus() { hyprctl dispatch "hl.dsp.focus({workspace=$1})" &>/dev/null; }
focus_foot() { hyprctl dispatch 'hl.dsp.focus({window="class:mcp-test"})' &>/dev/null; sleep 0.2; }
export -f query_hyprctl monitor_to_focus focus_foot

elapsed_ms() { local s=$1 e; e=$(date +%s%N); echo $(( (e - s) / 1000000 )); }

test_cmd() {
    local desc="$1" cmd="$2" verify="${3:-true}"
    local start output rc elapsed vout vrc
    start=$(date +%s%N)
    output=$(timeout 10 bash -c "$cmd" 2>&1)
    rc=$?
    elapsed=$(elapsed_ms "$start")
    start=$(date +%s%N)
    vout=$(timeout 5 bash -c "$verify" 2>&1)
    vrc=$?
    elapsed2=$(elapsed_ms "$start")
    ((TOTAL++))
    if [ $rc -ne 0 ]; then
        echo "FAIL (${elapsed}ms): $desc — exit $rc: $(echo "$output" | head -2)"
        ((FAIL++))
    elif [ $vrc -ne 0 ]; then
        echo "FAIL (${elapsed}+${elapsed2}ms): $desc — verify: $(echo "$vout" | head -3)"
        ((FAIL++))
    elif [ -n "$vout" ]; then
        echo "FAIL (${elapsed}+${elapsed2}ms): $desc — $(echo "$vout" | head -3)"
        ((FAIL++))
    else
        echo "PASS (${elapsed}+${elapsed2}ms): $desc"
        ((PASS++))
    fi
}

# --- setup: save initial state ---
INITIAL_WS=$(hyprctl -j activeworkspace 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])" 2>/dev/null)
INITIAL_CLIP=$(wl-paste 2>/dev/null)
INITIAL_CURSOR=$(hyprctl cursorpos 2>/dev/null)
SCREENSHOT_DIR=~/Pictures/hyprland-mcp
mkdir -p "$SCREENSHOT_DIR"

echo "=== hyprland-mcp Full Tool Test (verified) ==="
echo "Initial workspace: $INITIAL_WS"
echo ""

echo "--- Query (safe, on current ws) ---"
test_cmd "list_monitors" \
    "query_hyprctl monitors" \
    "hyprctl -j monitors 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert len(d)>0; assert d[0][\"width\"]>0'"
test_cmd "list_workspaces" \
    "query_hyprctl workspaces" \
    "hyprctl -j workspaces 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert len(d)>0'"
test_cmd "get_cursor_position" \
    "query_hyprctl cursorpos" \
    "hyprctl -j cursorpos 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert len(d)==2; assert isinstance(d[\"x\"],(int,float))'"
test_cmd "get_active_window" \
    "query_hyprctl activewindow" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d.get(\"mapped\",False)'"
test_cmd "list_windows" \
    "query_hyprctl clients" \
    "hyprctl -j clients 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert isinstance(d,list)'"

# All window-manipulating tests go to workspace 9
echo ""
echo "--- Setup: switch to ws 9 & launch test terminal ---"
monitor_to_focus 9; sleep 0.2
hyprctl dispatch "hl.dsp.exec_cmd('kitty --class mcp-test --hold &')" &>/dev/null; sleep 0.5
monitor_to_focus 9; sleep 0.3
focus_foot

echo ""
echo "--- Workspace Switching ---"
test_cmd "switch to workspace 9" \
    "monitor_to_focus 9; sleep 0.2" \
    "hyprctl -j activeworkspace 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d.get(\"id\")==9'"

echo ""
echo "--- Window Management ---"
FLOAT_INIT=$(hyprctl -j activewindow 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('floating',False))" 2>/dev/null)
test_cmd "toggle floating" \
    "hyprctl dispatch 'hl.dsp.window.float({action=\"toggle\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); assert d.get('floating',False)!=($FLOAT_INIT)\""
test_cmd "toggle floating back" \
    "hyprctl dispatch 'hl.dsp.window.float({action=\"toggle\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); assert d.get('floating',False)==($FLOAT_INIT)\""

echo ""
echo "--- Fullscreen ---"
test_cmd "fullscreen set" \
    "hyprctl dispatch 'hl.dsp.window.fullscreen({action=\"set\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d.get(\"fullscreen\",0)!=0'"
test_cmd "fullscreen unset" \
    "hyprctl dispatch 'hl.dsp.window.fullscreen({action=\"unset\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d.get(\"fullscreen\",0)==0'"

echo ""
echo "--- Floating (again on ws9) ---"
F9_FLOAT_INIT=$(hyprctl -j activewindow 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('floating',False))" 2>/dev/null)
test_cmd "float toggle (ws9)" \
    "hyprctl dispatch 'hl.dsp.window.float({action=\"toggle\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); assert d.get('floating',False)!=($F9_FLOAT_INIT)\""
test_cmd "float toggle back (ws9)" \
    "hyprctl dispatch 'hl.dsp.window.float({action=\"toggle\"})'; sleep 0.3" \
    "hyprctl -j activewindow 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); assert d.get('floating',False)==($F9_FLOAT_INIT)\""

echo ""
echo "--- Close test terminal (ws9) — SKIP (unreliable, leave for cleanup) ---"
echo "SKIP: close_window can hit wrong window; terminals stay on ws 9 for cleanup"

echo ""
echo "--- Input ---"

# 1. cursor_move — verify position
test_cmd "cursor move to 960,540" \
    "hyprctl dispatch 'hl.dsp.cursor.move({x=960, y=540})'; sleep 0.15" \
    "c=\$(hyprctl cursorpos 2>/dev/null); echo \"\$c\" | python3 -c \"import sys; x,y=map(int,sys.stdin.read().strip().strip('()').split(',')); assert abs(x-960)<5 and abs(y-540)<5\""
hyprctl dispatch "hl.dsp.cursor.move({x=$(echo "$INITIAL_CURSOR" | cut -d, -f1 | tr -d ' (')})" &>/dev/null
sleep 0.1

# 2. type_text + key_press(Enter) — type command into foot, verify via clipboard
TY_MARKER="hyprland-ty-$$-$(date +%s)"
test_cmd "type_text + Enter (echo pipe to clipboard via foot)" \
    "focus_foot; wtype 'echo $TY_MARKER | wl-copy' && sleep 0.15 && wtype -k Return && sleep 0.6" \
    "actual=\$(wl-paste 2>/dev/null); [ \"\$actual\" = \"$TY_MARKER\" ] || echo \"expected '$TY_MARKER', got '\$actual'\""

# 3. key_press(ctrl+c) — smoke test: verify dispatch succeeds
test_cmd "key_press ctrl+c (dispatch)" \
    "focus_foot; hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"CTRL\", key=\"c\"})'" \
    "true"

# 4. send_shortcut(ctrl+l) — clear terminal screen
test_cmd "send_shortcut ctrl+l (clear terminal)" \
    "focus_foot; hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"CTRL\", key=\"l\"})'; sleep 0.3" \
    "true"

# 5. key_press(shift+page_up/down) — scroll in terminal
test_cmd "key_press shift+page_up (scroll up)" \
    "focus_foot; hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"SHIFT\", key=\"page_up\"})'" \
    "true"
test_cmd "key_press shift+page_down (scroll down)" \
    "focus_foot; hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"SHIFT\", key=\"page_down\"})'" \
    "true"

# 6. mouse_click — compute foot center in script, click, type to verify
FOOT_CENTER=$(hyprctl -j clients 2>/dev/null | python3 -c '
import sys,json
d=json.load(sys.stdin)
f=[c for c in d if c["class"]=="mcp-test"][0]
cx=f["at"][0]+f["size"][0]//2
cy=f["at"][1]+f["size"][1]//2
print(cx,cy)
' 2>/dev/null)
FOOT_CX=$(echo "$FOOT_CENTER" | cut -d' ' -f1)
FOOT_CY=$(echo "$FOOT_CENTER" | cut -d' ' -f2)
CL_MARKER="hyprland-cl-$$-$(date +%s)"
test_cmd "mouse_click (click foot center, type to verify focus)" \
    "focus_foot \
     && hyprctl dispatch 'hl.dsp.cursor.move({x=$FOOT_CX, y=$FOOT_CY})' \
     && sleep 0.2 \
     && ydotool click 0x40 \
     && sleep 0.06 \
     && ydotool click 0x80 \
     && sleep 0.2 \
     && wtype 'touch /tmp/$CL_MARKER' \
     && sleep 0.15 \
     && wtype -k Return \
     && sleep 0.5" \
    "test -f '/tmp/$CL_MARKER' && rm -f '/tmp/$CL_MARKER'"

# 7. mouse_scroll — run multi-line output, scroll, capture screenshot
test_cmd "mouse_scroll (seq + scroll up, grim screenshot)" \
    "focus_foot \
     && wtype 'seq 1 50' && sleep 0.15 && wtype -k Return && sleep 1.5 \
     && hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"SHIFT\", key=\"page_up\"})' \
     && sleep 0.3 \
     && grim ~/Pictures/hyprland-mcp/scroll-test-\$(date +%s).png" \
    "true"

# 8. ocr — type marker, screenshot region, tesseract verify
FOOT_GEOM=$(hyprctl -j clients 2>/dev/null | python3 -c '
import sys,json
d=json.load(sys.stdin)
f=[c for c in d if c["class"]=="mcp-test"][0]
x,y=f["at"]
w,h=f["size"]
print(f"{x},{y} {w}x{h}")
' 2>/dev/null)
OCR_MARKER="MCPT-$(date +%s)"
OCR_IMAGE="/tmp/ocr-test.png"
test_cmd "ocr (grim region + tesseract finds marker)" \
    "focus_foot; hyprctl dispatch 'hl.dsp.send_shortcut({mods=\"CTRL\", key=\"l\"})'; sleep 0.3; wtype 'echo $OCR_MARKER'; sleep 0.15; wtype -k Return; sleep 1.0; grim -g '$FOOT_GEOM' $OCR_IMAGE" \
    "tesseract $OCR_IMAGE - 2>/dev/null | grep -qi '$OCR_MARKER' || { echo 'marker not found in OCR output'; tesseract $OCR_IMAGE - 2>/dev/null | head -5; }" \
    && rm -f "$OCR_IMAGE"

echo ""
echo "--- Exec ---"
test_cmd "launch_app echo" \
    "hyprctl dispatch \"hl.dsp.exec_cmd('echo mcp-test-launch-ok')\"" \
    "true"

echo ""
echo "--- Special Workspace ---"
test_cmd "toggle special:magic on" \
    "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"magic\")'; sleep 0.3" \
    "hyprctl -j monitors 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d[0][\"specialWorkspace\"][\"name\"]==\"special:magic\"'"
test_cmd "toggle special:magic off" \
    "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"magic\")'; sleep 0.3" \
    "hyprctl -j monitors 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d[0][\"specialWorkspace\"][\"name\"]==\"\"'"

echo ""
echo "--- Clipboard ---"
CLIP_MARKER="hyprland-mcp-test-$(date +%s)"
test_cmd "clipboard_write" \
    "wl-copy '$CLIP_MARKER'" \
    "actual=\$(wl-paste 2>/dev/null); [ \"\$actual\" = \"$CLIP_MARKER\" ] || echo \"clipboard mismatch: got '\$actual'\""
test_cmd "clipboard_read" \
    "wl-paste" \
    "actual=\$(wl-paste 2>/dev/null); [ \"\$actual\" = \"$CLIP_MARKER\" ] || echo \"clipboard mismatch: got '\$actual'\""

echo ""
echo "--- Screenshot ---"
SS_PATH="$SCREENSHOT_DIR/test_verify_$(date +%s).png"
test_cmd "screenshot_save" \
    "grim '$SS_PATH'" \
    "sz=\$(stat -c%s '$SS_PATH' 2>/dev/null); [ -z \"\$sz\" ] && echo 'file not found'; [ \"\$sz\" -lt 1000 ] && echo \"file too small: \${sz}B\"; head -c 8 '$SS_PATH' | python3 -c \"import sys; d=sys.stdin.buffer.read(); assert d[:8]==b'\\\\x89PNG\\\\r\\\\n\\\\x1a\\\\n'\"" \
    && rm -f "$SS_PATH"

echo ""
echo "--- Cleanup ---"
[ -n "$INITIAL_CLIP" ] && wl-copy "$INITIAL_CLIP" || wl-copy ""
[ "$INITIAL_WS" != "9" ] && monitor_to_focus "$INITIAL_WS"
echo ""

echo "=== Results: $PASS passed, $FAIL failed, $TOTAL total ==="
[ $FAIL -eq 0 ] && exit 0 || exit 1
