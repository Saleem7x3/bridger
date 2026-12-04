---
name: bridger
description: Turn any Drive-connected cloud chatbot (Gemini, Claude, ChatGPT) into a local autonomous agent connected to Antigravity, Claude Code, Codex, OpenCode, and AntiGem tools via Google Drive and optional Gmail notifications.
---

# Bridger — Cloud AI ↔ Local Agentic CLI Bridge

Bridger connects any Drive-connected cloud AI chatbot (Gemini, Claude, ChatGPT) to local agentic CLIs (`agy`, `claude`, `codex`, `opencode`), shell scripts, and AntiGem MCP tools (`127.0.0.1:8767`) with zero VPS, port forwarding, or webhooks.

## Guided Setup Behavior (When a User Asks You to Set Up Bridger)

1. Ask the user two quick questions before configuring `~/.antigem_bridge/.env`:
   - **Default CLI:** Which local CLI should Bridger run by default — **Antigravity (`agy`)**, **Claude Code (`claude`)**, **Codex (`codex`)**, or **OpenCode (`opencode`)**?
   - **Reply mode (heavily recommend Email):** Recommend **`email` (fastest) or `both`** with `EMAIL_FORMAT=minimal` (sends only a tiny 1-line wake-up ping so the cloud AI wakes immediately and checks Drive workspace/outbox). Keep **`drive`** (Drive timer trick) available as a zero-Gmail fallback.
2. Check prerequisites (`rclone`, `tmux`, `python3`) and ask permission before installing any missing packages.
3. Copy the scripts from `bridger/scripts/` into `~/.antigem_bridge/` without overwriting an existing `~/.antigem_bridge/.env`.
4. Help the user sign in to Google Drive (`rclone config`, remote `gdrive`) using the **same Google account** as their cloud AI.
5. Only if the user chose `email` or `both`, walk them through creating a 16-character Google App Password (see `bridger/setup-gmail.md`) and saving `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and optional `GMAIL_TO_ADDRESS` (or multiple pairs `GMAIL_ADDRESS_2`/`GMAIL_APP_PASSWORD_2` or `GMAIL_ACCOUNTS` when serving multiple cloud Gemini accounts) in `~/.antigem_bridge/.env` (`chmod 600`).
6. Run `~/.antigem_bridge/install_autostart.sh --install` once to register `gemini_bridge_mcp.py` and install the zero-touch auto-start hooks so Bridger starts automatically on every AntiGem session with no manual commands.

## Reference Guides

- [Setup & Multi-CLI Config](bridger/setup.md)
- [Task Protocol (`# MODE`, `# AGENT`, `# REPLY`)](bridger/protocol.md)
- [Gmail App Password Setup](bridger/setup-gmail.md)
