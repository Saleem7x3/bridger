#!/usr/bin/env bash
# Bridger v2.3 — Idempotent Zero-Touch Auto-Start Guard
# Safely ensures the `antigem-bridge` tmux watcher and local UI server (127.0.0.1:8788)
# are running whenever an AntiGem session or shell opens.
#
# - Honors BRIDGER_AUTOSTART=0 in ~/.antigem_bridge/.env as an instant kill-switch.
# - Uses non-blocking flock so concurrent shells/MCP boots never spawn duplicates.
# - Emits zero output unless --verbose is passed (safe for MCP & shell RC).

set -euo pipefail

LOCAL_DIR="${LOCAL_BRIDGE_DIR:-$HOME/.antigem_bridge}"
ENV_FILE="${BRIDGE_ENV_FILE:-$LOCAL_DIR/.env}"
VERBOSE=0
if [[ "${1:-}" == "--verbose" || "${1:-}" == "-v" ]]; then
  VERBOSE=1
fi

_log() {
  if [[ "$VERBOSE" -eq 1 ]]; then
    printf '[bridger_autostart] %s\n' "$*" >&2
  fi
}

# Read BRIDGER_AUTOSTART & BRIDGER_UI_PORT from .env if not already set in environment
_read_env_var() {
  local key="$1"
  local default_val="$2"
  if [[ -n "${!key:-}" ]]; then
    printf '%s' "${!key}"
    return 0
  fi
  if [[ -f "$ENV_FILE" ]]; then
    local line="" val=""
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%$'\r'}"
      line="${line#"${line%%[![:space:]]*}"}"
      [[ -z "$line" || "$line" == \#* ]] && continue
      [[ "$line" == export\ * ]] && line="${line#export }"
      if [[ "$line" == "$key="* ]]; then
        val="${line#*=}"
        val="${val#"${val%%[![:space:]]*}"}"
        val="${val%"${val##*[![:space:]]}"}"
        if [[ ${#val} -ge 2 ]]; then
          if [[ ( "${val:0:1}" == '"' && "${val: -1}" == '"' ) || ( "${val:0:1}" == "'" && "${val: -1}" == "'" ) ]]; then
            val="${val:1:${#val}-2}"
          fi
        fi
        printf '%s' "$val"
        return 0
      fi
    done < "$ENV_FILE"
  fi
  printf '%s' "$default_val"
}

AUTOSTART="$(_read_env_var BRIDGER_AUTOSTART 1)"
if [[ "$AUTOSTART" == "0" || "${AUTOSTART,,}" == "false" || "${AUTOSTART,,}" == "off" ]]; then
  _log "Disabled via BRIDGER_AUTOSTART=$AUTOSTART"
  exit 0
fi

WATCHER="$LOCAL_DIR/antigem_watcher.sh"
UI_SERVER="$LOCAL_DIR/bridger_ui_server.py"
UI_PORT="$(_read_env_var BRIDGER_UI_PORT 8788)"
if ! [[ "$UI_PORT" =~ ^[0-9]+$ ]]; then
  UI_PORT=8788
fi

if [[ ! -f "$WATCHER" ]]; then
  _log "Watcher not installed at $WATCHER; skipping."
  exit 0
fi

# Fast-path check before acquiring lock: if both tmux session and UI port are alive, exit immediately (<30ms)
_watcher_alive() {
  command -v tmux >/dev/null 2>&1 && tmux has-session -t antigem-bridge 2>/dev/null
}

_ui_alive() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsS --max-time 1 "http://127.0.0.1:${UI_PORT}/api/health" >/dev/null 2>&1
  else
    python3 -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(('127.0.0.1', ${UI_PORT}))==0 else 1)" 2>/dev/null
  fi
}

if _watcher_alive && _ui_alive; then
  _log "Already running (tmux antigem-bridge + UI port $UI_PORT)."
  exit 0
fi

mkdir -p "$LOCAL_DIR"
LOCK_FILE="$LOCAL_DIR/autostart.lock"

_start_services() {
  # Only start watcher if rclone remote gdrive: is configured (avoid error loops on brand-new installs)
  if ! _watcher_alive; then
    if command -v tmux >/dev/null 2>&1 && command -v rclone >/dev/null 2>&1; then
      if rclone listremotes 2>/dev/null | grep -q "^${RCLONE_REMOTE:-gdrive}:"; then
        tmux new-session -d -s antigem-bridge "WORKSPACE_DIR=\"$HOME\" LOCAL_BRIDGE_DIR=\"$LOCAL_DIR\" \"$WATCHER\"" </dev/null >/dev/null 2>&1 || true
        _log "Started tmux session 'antigem-bridge'."
      else
        _log "rclone remote '${RCLONE_REMOTE:-gdrive}:' not configured yet; skipping watcher start."
      fi
    fi
  fi

  if ! _ui_alive && [[ -f "$UI_SERVER" ]] && command -v python3 >/dev/null 2>&1; then
    nohup python3 "$UI_SERVER" --port "$UI_PORT" </dev/null >>"$LOCAL_DIR/ui_server.log" 2>&1 &
    _log "Started bridger_ui_server.py on 127.0.0.1:$UI_PORT."
  fi
}

if command -v flock >/dev/null 2>&1; then
  (
    flock -n 9 || exit 0
    _start_services
  ) 9>"$LOCK_FILE"
else
  _start_services
fi

exit 0
