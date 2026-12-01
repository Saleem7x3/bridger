#!/usr/bin/env bash
# Bridger v2.3 — One-Time Zero-Touch Auto-Start Installer
# Usage:
#   install_autostart.sh [--install | --uninstall | --status]
#
# Wires bridger_autostart.sh into:
#   1. AntiGem MCP config (~/.gemini/config/mcp_config.json -> gemini_bridge_mcp.py)
#      so opening ANY AntiGem session auto-starts Bridger without touching a terminal.
#   2. Shell RC files (~/.zshrc, ~/.bashrc, ~/.profile) via idempotent marker blocks.
#   3. Optional Termux:Boot (~/.termux/boot/90-bridger-autostart.sh) when present.

set -euo pipefail

ACTION="${1:---install}"
LOCAL_DIR="${LOCAL_BRIDGE_DIR:-$HOME/.antigem_bridge}"
AUTOSTART_SCRIPT="$LOCAL_DIR/bridger_autostart.sh"
MCP_SCRIPT="$LOCAL_DIR/gemini_bridge_mcp.py"
MCP_CONFIG="${GEMINI_MCP_CONFIG:-$HOME/.gemini/config/mcp_config.json}"
TERMUX_BOOT_DIR="$HOME/.termux/boot"
TERMUX_BOOT_HOOK="$TERMUX_BOOT_DIR/90-bridger-autostart.sh"

MARKER_START="# >>> bridger-autostart >>>"
MARKER_END="# <<< bridger-autostart <<<"

_rc_targets() {
  local found=0
  for rc in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.profile"; do
    if [[ -f "$rc" ]]; then
      printf '%s\n' "$rc"
      found=1
    fi
  done
  if [[ "$found" -eq 0 ]]; then
    printf '%s\n' "$HOME/.profile"
  fi
}

_install_rc_block() {
  local rc_file="$1"
  touch "$rc_file"
  python3 - "$rc_file" "$MARKER_START" "$MARKER_END" "$AUTOSTART_SCRIPT" <<'PY'
import sys
from pathlib import Path

rc_path = Path(sys.argv[1])
start_m, end_m, script_path = sys.argv[2], sys.argv[3], sys.argv[4]
block = (
    f"{start_m}\n"
    f'if [ -x "{script_path}" ]; then "{script_path}" >/dev/null 2>&1 & fi\n'
    f"{end_m}\n"
)

text = rc_path.read_text(encoding="utf-8", errors="replace") if rc_path.is_file() else ""
if start_m in text and end_m in text:
    pre = text.split(start_m, 1)[0]
    post = text.split(end_m, 1)[1].lstrip("\n")
    new_text = pre.rstrip("\n") + ("\n\n" if pre.strip() else "") + block + ("\n" + post if post else "")
else:
    new_text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + block

rc_path.write_text(new_text, encoding="utf-8")
PY
}

_remove_rc_block() {
  local rc_file="$1"
  [[ -f "$rc_file" ]] || return 0
  python3 - "$rc_file" "$MARKER_START" "$MARKER_END" <<'PY'
import sys
from pathlib import Path

rc_path = Path(sys.argv[1])
start_m, end_m = sys.argv[2], sys.argv[3]
text = rc_path.read_text(encoding="utf-8", errors="replace")
if start_m in text and end_m in text:
    pre = text.split(start_m, 1)[0].rstrip("\n")
    post = text.split(end_m, 1)[1].lstrip("\n")
    parts = [p for p in (pre, post) if p]
    rc_path.write_text(("\n\n".join(parts) + "\n") if parts else "", encoding="utf-8")
PY
}

_register_mcp() {
  python3 - "$MCP_CONFIG" "$MCP_SCRIPT" <<'PY'
import json, os, shutil, sys
from pathlib import Path

cfg_path = Path(sys.argv[1])
mcp_script = sys.argv[2]
if not cfg_path.parent.is_dir():
    cfg_path.parent.mkdir(parents=True, exist_ok=True)

cfg = {}
if cfg_path.is_file():
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(cfg, dict):
            cfg = {}
    except ValueError:
        cfg = {}

servers = cfg.setdefault("mcpServers", {})
if "gemini_bridge_mcp" not in servers and "bridger" not in servers:
    py_bin = shutil.which("python3") or sys.executable
    servers["gemini_bridge_mcp"] = {
        "command": py_bin,
        "args": [mcp_script],
    }
    tmp = cfg_path.with_name(f".{cfg_path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, cfg_path)
    print(f"Registered gemini_bridge_mcp in {cfg_path}")
else:
    print(f"MCP server already registered in {cfg_path}")
PY
}

case "$ACTION" in
  --install|install)
    chmod +x "$AUTOSTART_SCRIPT" 2>/dev/null || true
    while IFS= read -r rc; do
      _install_rc_block "$rc"
      echo "Wired shell hook: $rc"
    done < <(_rc_targets)

    if [[ -d "$TERMUX_BOOT_DIR" ]]; then
      cat > "$TERMUX_BOOT_HOOK" <<EOF
#!/usr/bin/env bash
"$AUTOSTART_SCRIPT" >/dev/null 2>&1 &
EOF
      chmod +x "$TERMUX_BOOT_HOOK"
      echo "Wired Termux:Boot hook: $TERMUX_BOOT_HOOK"
    fi

    if [[ -f "$MCP_SCRIPT" ]]; then
      _register_mcp
    fi

    if [[ -x "$AUTOSTART_SCRIPT" ]]; then
      "$AUTOSTART_SCRIPT" --verbose || true
    fi
    echo "Bridger zero-touch auto-start installed."
    ;;

  --uninstall|uninstall)
    for rc in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.profile"; do
      _remove_rc_block "$rc"
    done
    rm -f "$TERMUX_BOOT_HOOK"
    echo "Removed Bridger shell/boot auto-start hooks. (Set BRIDGER_AUTOSTART=0 in $LOCAL_DIR/.env to also disable MCP auto-boot.)"
    ;;

  --status|status)
    echo "=== Bridger Auto-Start Status ==="
    echo "Script: $AUTOSTART_SCRIPT ($( [[ -x "$AUTOSTART_SCRIPT" ]] && echo 'executable' || echo 'missing' ))"
    for rc in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.profile"; do
      if [[ -f "$rc" ]]; then
        if grep -qF "$MARKER_START" "$rc"; then
          echo "Shell RC: $rc -> INSTALLED"
        else
          echo "Shell RC: $rc -> not installed"
        fi
      fi
    done
    if [[ -f "$TERMUX_BOOT_HOOK" ]]; then
      echo "Termux:Boot: $TERMUX_BOOT_HOOK -> INSTALLED"
    fi
    if [[ -f "$MCP_CONFIG" ]] && grep -qE '"(gemini_bridge_mcp|bridger)"' "$MCP_CONFIG"; then
      echo "AntiGem MCP: $MCP_CONFIG -> REGISTERED"
    else
      echo "AntiGem MCP: $MCP_CONFIG -> not registered"
    fi
    if command -v tmux >/dev/null 2>&1 && tmux has-session -t antigem-bridge 2>/dev/null; then
      echo "Watcher tmux: RUNNING (antigem-bridge)"
    else
      echo "Watcher tmux: STOPPED"
    fi
    if curl -fsS --max-time 1 http://127.0.0.1:8788/api/health >/dev/null 2>&1; then
      echo "UI Server (8788): HEALTHY"
    else
      echo "UI Server (8788): OFFLINE"
    fi
    ;;

  *)
    echo "Usage: $0 [--install | --uninstall | --status]" >&2
    exit 2
    ;;
esac
