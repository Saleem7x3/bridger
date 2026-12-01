# Bridger Task File Protocol

Drop `.md` or `.txt` files into `gdrive:AntiGem_Bridge/inbox/`. Optional header lines at the top of the file control routing and execution:

| Header | Values | Purpose |
| --- | --- | --- |
| `# MODE:` | `agent` (default), `bash`, `mcp` | Choose UI agent, zero-LLM bash script, or direct MCP JSON payload. |
| `# PROJECT:` | `<project_name>` | Scope execution to `~/projects/<project_name>` (or `Gemini Bridge - <project>`). |
| `# AGENT:` | `agy`, `claude`, `codex`, `opencode` | Override default agent CLI for `# MODE: agent`. |
| `# CHAT:` | `<chat_slug>` | Route completion/alert emails to `[<Tag>:<chat_slug>]`. |
| `# NOTIFY:` | `email`, `none` | Control completion email notifications (errors always alert). |
| `# HOP:` | `N/M` | Track multi-hop sequential workflows. |
| `# BATCH:` | `<batch_id> <index>/<total>` | Fan-in batch execution and combined summary notification. |

Completed outputs are uploaded to `gdrive:AntiGem_Bridge/outbox/<task_name>_result.md`.
