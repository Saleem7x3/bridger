---
name: bridger
description: Asynchronous Google Drive & MCP bridge connecting cloud Gemini with local AntiGem agents across bash, direct MCP, and Jarvis UI execution modes.
---

# Bridger — AntiGem ↔ Cloud Gemini Bridge

Bridger connects cloud AI assistants (such as Gemini) to your local AntiGem environment on Android/Termux using an asynchronous Google Drive queue (`rclone`), local MCP servers (`127.0.0.1:8767`), and optional Gmail push notifications.

## Bundled Scripts (`bridger/scripts/`)

- **`antigem_watcher.sh`** — Polls `gdrive:AntiGem_Bridge/inbox` for `.md`/`.txt` task files, supports parallel workers (`MAX_WORKERS`), dispatches `# MODE: bash | mcp | agent`, and uploads results to `outbox/`.
- **`jarvis_runner.py`** — Talks to `jarvis_mcp` over Streamable HTTP JSON-RPC (`127.0.0.1:8767/jarvis`) for UI-visible AntiGem tasks, project-scoped workspaces (`Gemini Bridge - <project>`), and `"Stop polling"` backoff.
- **`direct_mcp_runner.py`** — Zero-LLM runner for `# MODE: mcp` tasks targeting `android`, `browser`, `jarvis`, `notes`, and `extension_developer` MCP servers.
- **`gmail_push.py`** — Sends status and alert notifications (`To-Gemini`, `AntiGem-Done`, `AntiGem-Alert`) with optional per-chat routing (`--chat <slug>`).
- **`gemini_bridge_mcp.py`** — Stdio MCP server exposing `send_to_gemini` and `send_gemini_alert` tools to local agents.
- **`ui_activity_logger.py`** — Logs `bash` and `mcp` task start/finish events into the AntiGem `Gemini Harness Log` note.

## Reference Guides

- [Setup & Installation](bridger/setup.md) — `rclone`, `tmux`, `.env` configuration, and MCP registration.
- [Task Protocol](bridger/protocol.md) — `# MODE`, `# PROJECT`, `# AGENT`, `# CHAT`, `# NOTIFY`, `# HOP`, and `# BATCH` headers.
- [Gmail Push Setup](bridger/setup-gmail.md) — App Password and Gmail SMTP configuration.
