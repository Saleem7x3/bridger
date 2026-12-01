# Bridger Setup Guide

## 1. Prerequisites (AntiGem / Termux)

Ensure `rclone`, `tmux`, and `python3` are available, and connect Google Drive as `gdrive`:

```bash
rclone config
```

Sign in with the **same Google account** connected to your cloud AI (Gemini, Claude, or ChatGPT).

## 2. Install Scripts & Configure `.env`

```bash
mkdir -p ~/.antigem_bridge
cp scripts/*.sh scripts/*.py scripts/.env.example ~/.antigem_bridge/
chmod +x ~/.antigem_bridge/antigem_watcher.sh
cp -n ~/.antigem_bridge/.env.example ~/.antigem_bridge/.env
chmod 600 ~/.antigem_bridge/.env
```

### Toggle Reply Mode (`REPLY_MODE`)
Edit `~/.antigem_bridge/.env`:
- `REPLY_MODE=drive` *(default)* — Writes results to `AntiGem_Bridge/outbox/` only (no Gmail App Password needed).
- `REPLY_MODE=email` — Sends results via Gmail (falls back to Drive `outbox/` if SMTP fails).
- `REPLY_MODE=both` — Writes to `outbox/` and sends a Gmail notification.

If using `email` or `both`, set `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and optionally `GMAIL_TO_ADDRESS` (see `setup-gmail.md`).

### Choose Default Agentic CLI (`AGENT_BIN`)
Set `AGENT_BIN` in `~/.antigem_bridge/.env` (or override per task with `# AGENT:`):

| CLI | `AGENT_BIN` | Watcher Command | Optional MCP Config (for mid-task alerts) |
| --- | --- | --- | --- |
| Antigravity | `agy` | `jarvis_runner.py` (AntiGem UI) | `~/.gemini/config/mcp_config.json` |
| Claude Code | `claude` | `claude -p "<prompt>"` | `~/.claude.json` (`claude mcp add bridger -- python3 ~/.antigem_bridge/gemini_bridge_mcp.py`) |
| Codex | `codex` | `codex exec "<prompt>"` | `~/.codex/config.toml` (`[mcp_servers.bridger]`) |
| OpenCode | `opencode` | `opencode run "<prompt>"` | `~/.config/opencode/opencode.json` |

## 3. Start the Watcher in tmux

```bash
tmux new -d -s antigem-bridge 'WORKSPACE_DIR=$HOME ~/.antigem_bridge/antigem_watcher.sh'
```
