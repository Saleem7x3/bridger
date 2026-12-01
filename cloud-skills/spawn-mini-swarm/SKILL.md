---
name: spawn-mini-swarm
description: Orchestrate a two-tier Mini Swarm for large, complex multi-step tasks (4+ subtasks across multiple repos, modules, or domains) where parallel cloud subagents each trigger parallel local Bridger agent tasks that in turn spawn internal local subagents. Use whenever a task has many distinct sub-components that benefit from hierarchical parallel decomposition and local autonomous reasoning.
---
# spawn-mini-swarm

Execute large, deeply parallel workloads using a two-tier swarm: launch parallel Swarm Lead subagents in the cloud, have each Swarm Lead queue a `# MODE: agent` task via `bridger-core`, and instruct each local agent to spawn its own internal subagents in parallel before returning a merged report.

## When to Use

- The user requests a complex multi-step project, multi-repo audit, large refactor, or cross-domain investigation containing 4+ distinct subtasks that naturally group into 2 or 3 parallel branches.
- Each branch requires local autonomous reasoning (for example: multi-file code analysis, iterative edits, or combining file inspection with live Android or Browser MCP tools).
- For smaller 2 to 4 step tasks that can run directly via bash or MCP without local LLM reasoning, use `spawn-subagents` instead to save local tokens.

## Steps

1. **Design a two-tier task tree**:
   - Group all subtasks into 2 to 3 top-level branches (respecting Bridger's `MAX_WORKERS=3` concurrency cap on the local device).
   - Inside each branch, define 2 to 3 crisp, non-overlapping internal subtasks (for example A1, A2, B1, B2) with strict read-only or file-ownership boundaries so internal subagents never edit the same file concurrently.
   - Assign each branch a unique sequential filename (`task_<nnn>_swarm_<branch>.md`).

2. **Launch parallel Swarm Lead subagents**:
   - Spawn one Swarm Lead subagent per top-level branch concurrently.
   - Instruct each Swarm Lead to follow the `bridger-core` workflow using `# MODE: agent` (with `# REPLY: drive` by default, or `# REPLY: both` + `# CHAT: <chat_slug>` when Gmail Mode is requested).
   - In each branch's task prompt, explicitly instruct the local agent to spawn its internal subtasks in parallel, wait for all internal subagents to finish, and print a consolidated summary confirming all internal subagents completed along with each subagent's findings.

3. **Coordinate completion and merge results**:
   - Wait for all Swarm Lead subagents to complete, read every branch's full report, and synthesize the findings from every tier into one structured final answer for the user.

## Gotchas

- Never allow two parallel branches or internal subagents to write to the same working tree simultaneously. Use `# MODE: harness` + `# CHECKPOINT: 1` + a unique `# WORKTREE: <branch>` per branch (or partition write ownership strictly by directory).
- Keep top-level local branches to at most 3 (`MAX_WORKERS=3`) and internal local subagents to 2 to 3 per branch so the device stays responsive and within RAM limits.
- Explicitly instruct each local agent to wait for all of its internal subagents to finish before returning, so partial results are never uploaded early.

## Low-Token Pass-by-Reference Receipts (v2.1)

- Have each branch orient from `AntiGem_Bridge/workspaces/<project>/BOARD.json` and return only the compact 6-field JSON receipt (`ok`, `exit_code`, `sha`, `files_changed`, `verify_passed`, `error_1line`) from `workspaces/<project>/runs/<task>.json`—opening full `outbox/*_result.md` logs only when `ok: false`.
