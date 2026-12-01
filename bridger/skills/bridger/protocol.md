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
| `# BUNDLE:` | `<drive_rel_path>` | In `harness` mode: download a 1-shot `git bundle` from `AntiGem_Bridge/bundles/` (or explicit Drive path) and run `bridger_harness.py apply-bundle` with hidden checkpoint + `# VERIFY:`. |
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

## Hybrid Shared Workspace & Ultra-Minimal Email Wake-Up (v2.1)

- **Shared Blackboard (`workspaces/<project>/BOARD.json`):** Atomically overwritten after every task (~20 lines: `project`, `branch`, `last_sha`, `last_task`, `last_ok`, `updated_at`, `blockers`, `next_step`, `recent_runs`). Fresh chats orient here in ~200 tokens instead of scanning old `outbox/` logs.
- **6-Field Pass-by-Reference Receipt (`workspaces/<project>/runs/<task>.json`):** Strict 6 keys (`ok`, `exit_code`, `sha`, `files_changed`, `verify_passed`, `error_1line`) passed between cloud subagents/swarms.
- **Ultra-Minimal Email Wake-Up (`EMAIL_FORMAT=minimal`, default):** Gmail notifications send only a single compact wake-up line (`exit=<code> | task=<name> | outbox=outbox/<file> | board=workspaces/<proj>/BOARD.json | receipt=workspaces/<proj>/runs/<stem>.json`). The cloud agent then reads the relevant Drive location (`BOARD.json`, `runs/<stem>.json`, or `outbox/`) just as it would in Drive-only mode. Set `EMAIL_FORMAT=verbose` in `.env` for 25-line inline previews.
- **24h Auto-Archive:** Every 6 hours, `antigem_watcher.sh` moves `outbox/` files older than `OUTBOX_ARCHIVE_HOURS` (default `24`) into `outbox/archive/YYYY-MM-DD/`.
