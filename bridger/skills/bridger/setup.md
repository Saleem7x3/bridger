# Bridger Setup Guide

## 1. Prerequisites (AntiGem / Termux)

Ensure `rclone`, `tmux`, and `python3` are available, and configure your Google Drive remote named `gdrive`:

```bash
rclone config
```

## 2. Install Bridge Scripts

Copy the scripts from `bridger/skills/bridger/scripts/` into `~/.antigem_bridge/`:

```bash
mkdir -p ~/.antigem_bridge
cp scripts/*.sh scripts/*.py scripts/.env.example ~/.antigem_bridge/
chmod +x ~/.antigem_bridge/antigem_watcher.sh
```

## 3. Optional: Configure Gmail Push Notifications

Copy `~/.antigem_bridge/.env.example` to `~/.antigem_bridge/.env` and fill in your Gmail address and App Password (see `setup-gmail.md`). Never commit `.env` to Git.

## 4. Start the Watcher in tmux

```bash
tmux new -d -s antigem-bridge 'AGENT_BIN=agy WORKSPACE_DIR=$HOME ~/.antigem_bridge/antigem_watcher.sh'
```

## 5. Optional: Register `gemini_bridge_mcp.py`

Add `gemini_bridge_mcp.py` as a stdio MCP server in `~/.gemini/config/mcp_config.json` so local agents can call `send_to_gemini` and `send_gemini_alert`.
