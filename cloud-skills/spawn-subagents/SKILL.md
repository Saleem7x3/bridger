---
name: spawn-subagents
description: Fan out medium multi-step tasks (2 to 4 independent subtasks) across parallel subagents that execute on the local device via bridger-core using zero-token bash or MCP modes by default, escalating to agent mode only when local reasoning is required. Use whenever a user request has multiple distinct steps, files, repos, or checks that can run concurrently without needing two-tier subagent nesting.
---
# spawn-subagents

Decompose a multi-step task with 2 to 4 independent subtasks into parallel subagents, each delegating work through the `bridger-core` workflow at zero local-LLM cost whenever possible.

## When to Use

- The user requests a task with 2 to 4 independent steps (for example: auditing a repository while checking device vitals, running tests across two modules, or combining a shell build with an Android or Browser MCP check).
- Subtasks can run in parallel without each subtask needing its own internal subagent fan-out.
- For larger workloads with 4+ heavy subtasks where each branch itself contains multiple parallel sub-components, use `spawn-mini-swarm` instead.

## Steps

1. **Decompose into independent subtasks**:
   - Split the user's request into 2 to 3 parallel branches to match Bridger's `MAX_WORKERS=3` concurrency cap on the local device.
   - Assign each branch a unique sequential task filename (`task_<nnn>_<slug>.md`) so parallel tasks never collide in `inbox/` or `outbox/`.

2. **Default to direct harness modes**:
   - Use `# MODE: bash` for deterministic shell, git, file, build, or test commands (zero local agent tokens).
   - Use `# MODE: mcp` for direct Android, Browser, Notes, or Jarvis MCP calls (zero local agent tokens; consult `MCP_TOOLS_CATALOG.md` in `AntiGem_Bridge` for exact tool names and parameters).
   - Use `# MODE: agent` only for branches that genuinely require local multi-file exploration or adaptive multi-screen UI reasoning.

3. **Run parallel subagents**:
   - Launch one subagent per branch concurrently, giving each subagent a self-contained brief with its exact task file content, headers (`# MODE`, `# REPLY` / `# NOTIFY`, optional `# PROJECT`, `# CHAT`), and instructions to follow the `bridger-core` Drive discovery, upload, polling, and full result-reading workflow.
   - Use short polling intervals (~15 seconds) for direct `bash`/`mcp` branches and longer intervals (~30 seconds) for `agent` branches.

4. **Collect and synthesize**:
   - Wait until every spawned subagent completes, read all completed subagent reports, and combine them into one clear, unified summary for the user.

## Gotchas

- Never give two parallel subagents the same task filename, or their `inbox/` and `outbox/` files will collide.
- Keep concurrent local branches at 2 to 3 at a time so they fit cleanly within `MAX_WORKERS=3` without straining mobile RAM.
- Partition write access strictly—or use `# MODE: harness` with a unique `# WORKTREE: <branch>` per branch—so parallel branches never collide on the same working tree.

## Low-Token Pass-by-Reference Receipts (v2.1)

- Have each branch orient from `AntiGem_Bridge/workspaces/<project>/BOARD.json` and return only the compact 6-field JSON receipt (`ok`, `exit_code`, `sha`, `files_changed`, `verify_passed`, `error_1line`) from `workspaces/<project>/runs/<task>.json`—opening full `outbox/*_result.md` logs only when `ok: false`.
