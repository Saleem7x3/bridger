# Bridger Task File Protocol

Drop `.md` or `.txt` files into `gdrive:AntiGem_Bridge/inbox/`. Optional header lines at the top of the file control routing, CLI selection, and reply delivery:

| Header | Values | Purpose |
| --- | --- | --- |
| `# MODE:` | `agent` (default), `bash`, `mcp` | Choose agentic CLI, zero-token bash script, or direct MCP JSON payload. |
| `# AGENT:` | `agy`, `claude`, `codex`, `opencode` | Override the default `AGENT_BIN` for `# MODE: agent`. |
| `# REPLY:` | `drive`, `email`, `both` | Override global `REPLY_MODE` (default `drive`). If `email` fails, Bridger automatically falls back to Drive `outbox/`. |
| `# NOTIFY:` | `none`, `email` | Legacy alias kept for backward compatibility (`none` → `drive`, `email` → `both` when `# REPLY:` is omitted). |
| `# PROJECT:` | `<project_name>` | Scope execution to `~/projects/<project_name>` (or `Gemini Bridge - <project>`). |
| `# CHAT:` | `<chat_slug>` | Route email subjects to `[<Tag>:<chat_slug>]`. |
| `# HOP:` | `N/M` | Track multi-hop sequential workflows. |
| `# BATCH:` | `<batch_id> <total>` | Fan-in batch execution and combined summary notification. |
