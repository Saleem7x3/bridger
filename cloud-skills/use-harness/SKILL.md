---
name: use-harness
description: Operate inside a disciplined dual-layer engineering harness across the cloud sandbox (Compute Plane) and local Bridger device (Control Plane) using token-budgeted Repo Maps, structured .bridger/state.json checklists, Cloud-First Git Bundle workflows, hidden git checkpoints, git worktree isolation, deterministic # VERIFY: gates, and 3-strike doom-loop protection. Always use by default on every coding, debugging, refactoring, Bridger, repo, or multi-step engineering task.
---
# use-harness

Turn a cloud chatbot session into an IDE-grade agentic harness (modeled on Claude Code, Codex CLI, OpenCode, Gemini CLI/Antigravity, Aider, Cline, and Manus) by enforcing file-backed orientation, Cloud-First iteration, deterministic verification gates, and strict session isolation.

## When to Use

- Multi-file feature development, debugging, refactoring, or release engineering on a local or GitHub-hosted repository.
- Any engineering task where drifting across chat turns, guessing file paths, or skipping verification would waste time.
- Do **not** trigger for quick factual questions, casual chat, or single-line answers.

## Core Principles (The 5 Harness Rules)

1. **Session Isolation (Zero Cross-Thread Bleed):** Anchor strictly to the active workspace's live files, `.bridger/repo_map.md`, `.bridger/state.json`, and `.bridger/decisions.md`. Never assume code paths, method signatures, or test status from earlier chat prose or unrelated memories.
2. **Two-Plane Split (Cloud Compute vs. Local Control):**
   - **Cloud Compute Plane (Cloud Sandbox VM):** For Git-backed repos, clone/pull into the cloud VM and run all multi-file reads, edits, linting, and unit tests at millisecond local speed. Ship a single verified `git bundle` to the local device.
   - **Local Control Plane (Bridger via `# MODE: harness`):** Holds all secrets (`.env`, Git push auth, ADB, local MCP), executes device-bound tasks (`# MODE: harness` / `# AGENT: agy|claude|codex|opencode`), takes automatic hidden git checkpoints (`refs/bridger/checkpoints/<ts>`), and enforces deterministic `# VERIFY:` gates.
3. **Structured JSON State (`.bridger/state.json`):** Never mark a task `"verified"` until its explicit `verify_cmd` has exited `0`. Append concise architectural choices to `.bridger/decisions.md` so fresh sessions resume without re-litigating.
4. **Compact Context & Raw Log Offloading:** Keep chat context lean. Rely on `.bridger/repo_map.md` (~1.5k tokens) for global orientation and `bridger_harness.py`'s compact outbox summary (`SUMMARY`, `DIFF_STAT`, `FIRST_ERRORS`, `LOG_TAIL`)—read full local logs in `.bridger/logs/` only when the first error block is insufficient.
5. **Respect Safety & Doom-Loop Breakers:** If Bridger returns exit code `86` (`DOOM LOOP TRIPPED — 3 identical consecutive failures`), **stop retrying immediately**, inspect the root cause, consider rolling back (`bridger_harness.py rollback --ref <ref>`), and report the blocker to the user.

## Standard 4-Stage Execution Loop

### Stage 1 — Ground (Zero Guessing)
- Check `AntiGem_Bridge/context/<project>/repo_map.md` and `state.json` on Drive (or clone the repo in the Cloud VM and run `python3 bridger_repo_map.py --workdir <repo> --print`).
- Read the actual target files before proposing edits.

### Stage 2 — Plan in Files
- Define concrete acceptance criteria and exact verification commands (`FAIL_TO_PASS` for the new fix/feature + `PASS_TO_PASS` for regression checks).
- For risky local-only refactors, run a read-only `# PHASE: plan` pass before switching to `# PHASE: act`.

### Stage 3 — Tight Edit → Test → Verify Loop
- **Cloud-First (preferred for Git repos):** Edit and run syntax/unit/integration tests directly in the Cloud VM until every check passes, then create a lossless `git bundle` (`git bundle create ... HEAD~N..HEAD`) and queue one `# MODE: harness` task on the local device to apply, verify, and push.
- **Local-First (device-bound / local CLIs):** Queue `# MODE: harness` with:
  ```markdown
  # MODE: harness
  # PROJECT: <project_name>
  # PHASE: act
  # CHECKPOINT: 1
  # VERIFY: <exact_test_or_lint_command>
  ```
  Add `# AGENT: agy|claude|codex|opencode` only when local LLM reasoning is required (omit `# AGENT:` for zero-token harness bash execution). Add `# WORKTREE: <branch>` whenever 2–3 parallel tasks target the same repository.

### Stage 4 — Verify, Ship & Record
- Never report completion until the final verification command exits `0` and any personal-data / secret leak checks pass.
- Update `.bridger/state.json` / `.bridger/decisions.md` (when applicable) and report exact commit SHAs, test results, and checkpoint refs cleanly.

## Gotchas

- Never pass `# ALLOW_DANGEROUS: 1` unless the user explicitly approved a destructive command.
- Always use `# WORKTREE: <unique_branch>` when fanning out parallel tasks (`spawn-subagents` / `spawn-mini-swarm`) against the same Git repo so workers never overwrite each other's files.

## v2.1 Low-Token Workspace & Bundle Protocol

- Start every task by checking `AntiGem_Bridge/workspaces/<project>/BOARD.json` (plus `context/<project>/repo_map.md` when needed) before opening full `outbox/` logs.
- For multi-file Git edits, prefer Cloud-First iteration + 1-shot `# BUNDLE: bundles/<name>.bundle` under `# MODE: harness`.
- When woken by a minimal 1-line Gmail ping, read the pointed `BOARD.json`, `runs/<task>.json` receipt, or `outbox/` file in Drive directly.
