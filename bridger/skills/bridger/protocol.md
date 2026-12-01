# Bridger Task File Protocol

Drop `.md` or `.txt` files into `gdrive:AntiGem_Bridge/inbox/`. Optional header lines at the top of the file (within the first 15 lines) control routing, CLI selection, harness guardrails, and reply delivery:

| Header | Values | Purpose |
| --- | --- | --- |
| `# MODE:` | `agent` (default), `bash`, `mcp`, `harness` | Choose agentic CLI, zero-token bash, direct MCP JSON payload, or the full local Bridger Harness runtime (`bridger_harness.py`). |
| `# AGENT:` | `none`, `agy`, `claude`, `codex`, `opencode` | Override `AGENT_BIN` for `agent` or `harness` mode (in `harness` mode, omitting `# AGENT:` defaults to `none` for zero-token shell execution). |
| `# PHASE:` | `act` (default), `plan` | In `harness` mode: `plan` enforces read-only planning; `act` enables edits, checkpoints, and verification gates. |
| `# VERIFY:` | `<shell command>` | Deterministic post-run verification command in `harness` mode (overrides `.bridger/hooks.json` `verify`). Overall exit is non-zero if verification fails. |
| `# CHECKPOINT:` | `1` (default in `harness`), `0` | Snapshot a hidden git checkpoint (`refs/bridger/checkpoints/<ts>_<task>`) before mutating files in `act` mode without polluting `git log`. |
| `# WORKTREE:` | `<branch_name>` | Isolate execution inside `.bridger/worktrees/<branch_name>` so parallel workers (`MAX_WORKERS=3`) can edit the same repo concurrently without collisions. |
| `# ALLOW_DANGEROUS:` | `0` (default), `1` | Override the static dangerous-command guard in `harness` mode (use only with explicit user approval). |
| `# REPLY:` | `drive`, `email`, `both` | Override global `REPLY_MODE` (default `drive`). If `email` fails, Bridger automatically falls back to Drive `outbox/`. |
| `# NOTIFY:` | `none`, `email` | Legacy alias kept for backward compatibility (`none` → `drive`, `email` → `both` when `# REPLY:` is omitted). |
| `# PROJECT:` | `<project_name>` | Scope execution to `~/projects/<project_name>` (or `Gemini Bridge - <project>`). |
| `# CHAT:` | `<chat_slug>` | Route email subjects to `[<Tag>:<chat_slug>]`. |
| `# HOP:` | `N/M` | Track multi-hop sequential workflows. |
| `# BATCH:` | `<batch_id> <total>` | Fan-in batch execution and combined summary notification. |

## Harness Compact Output & Doom-Loop Breaker (`# MODE: harness`)

- **Raw log offloading:** Full stdout/stderr is written locally to `<project>/.bridger/logs/<ts>_<task>.log`, while `outbox/` receives a compact structured report (`Summary`, `Diff Stat`, `First Error Block`, and a capped 40-line `Compact Output Tail`).
- **3-strike doom-loop breaker:** If the same `(project, error_hash)` fails 3 consecutive times in `.bridger/progress.jsonl`, `bridger_harness.py` halts with exit code `86` (`DOOM LOOP TRIPPED`), prints the rollback command, and triggers `[AntiGem-Alert]` when `ALERT_ON_ERROR=1`.
