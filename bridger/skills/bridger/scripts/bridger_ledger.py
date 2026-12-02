#!/usr/bin/env python3
"""
Bridger v2.5 Execution Ledger & Thinking Stripper.

Compresses raw local agent/CLI/AntiGem output (agy, claude, codex, opencode, harness)
by stripping <thinking>/<thought>/<reasoning> blocks, AntiGem HTML thought comments
and <details> thinking blocks, <antigem-expansion> system blocks, ANSI escape codes,
carriage-return progress-bar spam, and duplicate background task dumps, returning only:
  1. Executed commands / tool calls (including structured AntiGem tool calls & exit codes)
  2. Files changed
  3. Verification gate status
  4. Clean final output (sans thinking & tool dump noise)

Full unfiltered logs (plus any recovered truncated AntiGem step/task logs) are archived
locally under ~/.antigem_bridge/logs/raw/.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ANSI_ESCAPE_RE = re.compile(
    r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~]|\][^\x07\x1B]*(?:\x07|\x1B\\))"
)

THINKING_PAIR_PATTERNS = (
    re.compile(r"<thinking\b[^>]*>.*?</thinking>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<thought\b[^>]*>.*?</thought>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<reasoning\b[^>]*>.*?</reasoning>", re.IGNORECASE | re.DOTALL),
    re.compile(r"\[thinking\].*?\[/thinking\]", re.IGNORECASE | re.DOTALL),
    # AntiGem export formats: HTML comment thoughts, <details> Thinking Process, and <antigem-expansion>
    re.compile(r"<!--\s*thought(?::[^\s>]*)?\s*-->.*?<!--\s*/thought\s*-->", re.IGNORECASE | re.DOTALL),
    re.compile(
        r"<details>\s*<summary>[^<]*?(?:💭|Thinking\s+Process).*?</summary>.*?</details>",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"<antigem-expansion\b[^>]*>.*?</antigem-expansion>", re.IGNORECASE | re.DOTALL),
)

UNCLOSED_THINKING_RE = re.compile(
    r"<(?:thinking|thought|reasoning)\b[^>]*>|\[thinking\]|<!--\s*thought(?::[^\s>]*)?\s*-->",
    re.IGNORECASE,
)

# AntiGem structured tool-call details blocks:
# <details><summary>🔧 <b>run_command</b>: <code>...</code> (exit 0)</summary>...</details>
ANTIGEM_TOOL_DETAILS_RE = re.compile(
    r"<details>\s*<summary>\s*(?:🔧\s*)?<b>([^<]+)</b>\s*:\s*<code>(.*?)</code>\s*(\(exit\s+-?\d+\))?\s*</summary>.*?</details>",
    re.IGNORECASE | re.DOTALL,
)

ANTIGEM_COMMENT_MARKER_RE = re.compile(
    r"<!--\s*tool_call:[^\s>]+\s*-->",
    re.IGNORECASE,
)

TASK_ENDED_MARKER_RE = re.compile(
    r"\n*──\s*Result when the task ended\s*──\n*",
    re.IGNORECASE,
)

FILE_URI_RE = re.compile(
    r"file://(/[^\s\)\"'>]+(?:\.txt|\.log))",
    re.IGNORECASE,
)

PROGRESS_LINE_RE = re.compile(
    r"^(?:remote:\s*)?(?:Counting objects|Compressing objects|Receiving objects|Resolving deltas|Updating files|Unpacking objects)\s*:\s*\d+%",
    re.IGNORECASE,
)

COMMAND_PATTERNS = (
    # Shell prompt lines: "$ git status", "+ pytest -q"
    re.compile(r"^\s*(?:\$|>)\s+([a-zA-Z0-9_./-]+(?:\s+[^\n]{1,180})?)$"),
    # Explicit runner / tool lines
    re.compile(
        r"^\s*(?:Running|Exec|Command|Shell|Bash|Cmd)\s*[:>]\s*(.{2,180})$",
        re.IGNORECASE,
    ),
    # Tool call markers: Tool: Bash(...), [tool] edit_file(...), ● Bash(...)
    re.compile(
        r"^\s*(?:[●•▪▸*-]\s*)?(?:Tool\s*:\s*|\[tool\]\s*)?"
        r"((?:Bash|Shell|Read|Write|Edit|MultiEdit|Patch|Grep|Glob|LS|Search|Fetch|MCP|Task|Subagent|Agent|"
        r"run_command|execute_bash|view_file|write_to_file|replace_file_content)\s*\([^\n]{0,160}\))\s*$",
        re.IGNORECASE,
    ),
)

SPINNER_ONLY_RE = re.compile(r"^[\s⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏|/\\.\-=]+$")
NOISE_LINE_PREFIXES = (
    "[jarvis_runner]",
    "[AntiGem Bridge] Info:",
)


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences, collapse CR overwrites, and deduplicate progress spam."""
    if not text:
        return ""
    cleaned = ANSI_ESCAPE_RE.sub("", text)
    out_lines: list[str] = []
    last_progress_prefix = ""
    for raw_line in cleaned.splitlines():
        if "\r" in raw_line:
            parts = [p for p in raw_line.split("\r") if p.strip()]
            raw_line = parts[-1] if parts else ""
        if SPINNER_ONLY_RE.match(raw_line):
            continue
        m_prog = PROGRESS_LINE_RE.match(raw_line.strip())
        if m_prog:
            prefix = m_prog.group(0).split(":", 1)[0].strip().lower()
            if prefix == last_progress_prefix and out_lines:
                out_lines[-1] = raw_line
            else:
                out_lines.append(raw_line)
                last_progress_prefix = prefix
            continue
        last_progress_prefix = ""
        out_lines.append(raw_line)
    return "\n".join(out_lines)


def deduplicate_task_ended_blocks(text: str) -> str:
    """Remove duplicated output repeated after AntiGem's '── Result when the task ended ──'."""
    if not text or "Result when the task ended" not in text:
        return text
    parts = TASK_ENDED_MARKER_RE.split(text)
    if len(parts) <= 1:
        return text
    kept = [parts[0]]
    for part in parts[1:]:
        p_norm = part.strip()
        prev_norm = kept[-1].strip()
        # Drop if the post-task block duplicates a substantial suffix/substring of the preceding block
        if p_norm and prev_norm and (p_norm in prev_norm or prev_norm[-min(len(prev_norm), 400):] in p_norm):
            continue
        kept.append(part)
    return "\n".join(kept)


def extract_antigem_tool_calls(text: str) -> tuple[list[str], str]:
    """Extract structured AntiGem <details><summary>🔧 tool calls and strip verbose tool dumps."""
    if not text:
        return [], ""
    found: list[str] = []
    seen: set[str] = set()

    def _collect(match: re.Match[str]) -> str:
        tool_name = html.unescape(match.group(1).strip())
        code_arg = " ".join(html.unescape(match.group(2).strip()).split())[:150]
        exit_part = f" {match.group(3).strip()}" if match.group(3) else ""
        entry = f"{tool_name}: {code_arg}{exit_part}" if code_arg else f"{tool_name}{exit_part}"
        if entry not in seen:
            seen.add(entry)
            found.append(entry)
        return "\n"

    stripped = ANTIGEM_TOOL_DETAILS_RE.sub(_collect, text)
    stripped = ANTIGEM_COMMENT_MARKER_RE.sub("", stripped)
    return found, stripped


def extract_file_uri_pointers(text: str, max_files: int = 8) -> list[Path]:
    """Find unique local file:// step/task log pointers emitted by AntiGem on truncated outputs."""
    if not text:
        return []
    paths: list[Path] = []
    seen: set[str] = set()
    for match in FILE_URI_RE.finditer(text):
        raw_path = match.group(1).rstrip(".,;:")
        if raw_path not in seen:
            seen.add(raw_path)
            paths.append(Path(raw_path))
        if len(paths) >= max_files:
            break
    return paths


def strip_thinking(text: str) -> tuple[str, bool]:
    """Strip <thinking>/<thought>/<reasoning>, AntiGem HTML thoughts, and expansion blocks safely.

    Returns (cleaned_text, truncated_thinking_flag).
    If an opening thinking tag has no closing tag, preserves any clear post-answer
    marker or the last 15 non-empty lines so the response is never silently wiped.
    """
    if not text:
        return "", False

    cleaned = text
    for pat in THINKING_PAIR_PATTERNS:
        cleaned = pat.sub("\n", cleaned)

    truncated = False
    match = UNCLOSED_THINKING_RE.search(cleaned)
    if match:
        truncated = True
        before = cleaned[: match.start()].strip()
        after = cleaned[match.end() :]
        boundary = re.search(
            r"(?im)^(?:##\s+|Final\s+(?:Answer|Output|Summary)\s*:|Result\s*:|Summary\s*:)",
            after,
        )
        if boundary:
            tail = after[boundary.start() :].strip()
        else:
            non_empty = [ln for ln in after.splitlines() if ln.strip()]
            tail = "\n".join(non_empty[-15:]).strip()
        cleaned = "\n\n".join(p for p in (before, tail) if p)

    # Collapse excessive blank lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, truncated


def extract_commands_and_tools(text: str, max_items: int = 40) -> list[str]:
    """Extract deduplicated executed commands and tool calls from agent output."""
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    in_code_block = False
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        for pat in COMMAND_PATTERNS:
            m = pat.match(raw_line)
            if m:
                item = " ".join(m.group(1).strip().split())[:180]
                if item and item not in seen:
                    seen.add(item)
                    found.append(item)
                break
        if len(found) >= max_items:
            break
    return found


def archive_raw_log(
    raw_text: str,
    task_name: str,
    raw_logs_dir: Path,
    recover_file_uris: bool = True,
    max_recovered_bytes: int = 250_000,
) -> Path:
    """Persist full unfiltered output locally (plus any existing AntiGem truncated step logs)."""
    raw_logs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(task_name).stem)[:50] or "task"
    target = raw_logs_dir / f"{stamp}_{safe_stem}.log"

    sections = [raw_text]
    if recover_file_uris and raw_text:
        for uri_path in extract_file_uri_pointers(raw_text):
            try:
                if uri_path.is_file():
                    data = uri_path.read_text(encoding="utf-8", errors="replace")
                    if len(data) > max_recovered_bytes:
                        data = data[:max_recovered_bytes] + "\n... [recovered log capped] ...\n"
                    sections.append(f"\n\n=== RECOVERED ANTIGEM LOG: {uri_path} ===\n{data}")
            except OSError:
                continue

    target.write_text("".join(sections), encoding="utf-8", errors="replace")
    return target


def build_execution_ledger(
    raw_output: str,
    *,
    agent: str = "none",
    mode: str = "agent",
    exit_code: int = 0,
    verify_cmd: str = "",
    verify_exit: int = 0,
    diff_stat: str = "",
    files_changed: list[str] | None = None,
    raw_log_path: str = "",
    swarm: bool = False,
    max_final_chars: int = 3500,
) -> dict:
    """Build a low-token Execution Ledger from raw agent/harness/AntiGem output."""
    no_ansi = strip_ansi(raw_output or "")
    cleaned, truncated_thinking = strip_thinking(no_ansi)
    antigem_tools, cleaned = extract_antigem_tool_calls(cleaned)
    cleaned = deduplicate_task_ended_blocks(cleaned)
    inline_commands = extract_commands_and_tools(cleaned)

    commands: list[str] = []
    seen_cmds: set[str] = set()
    for item in (*antigem_tools, *inline_commands):
        if item and item not in seen_cmds:
            seen_cmds.add(item)
            commands.append(item)

    # Remove noisy runner status lines and collapse blank lines from final output
    final_lines = [
        ln
        for ln in cleaned.splitlines()
        if not any(ln.strip().startswith(pref) for pref in NOISE_LINE_PREFIXES)
    ]
    final_output = re.sub(r"\n{3,}", "\n\n", "\n".join(final_lines)).strip()
    if len(final_output) > max_final_chars:
        final_output = (
            "... [truncated; full raw log archived locally] ...\n"
            + final_output[-max_final_chars:]
        )

    verify_label = "n/a"
    if verify_cmd:
        verify_label = f"{'PASS' if verify_exit == 0 else 'FAIL'} (exit {verify_exit})"

    md_parts = [
        "### Execution Ledger",
        (
            f"- **Mode:** `{mode}` | **Agent:** `{agent}` | "
            f"**Swarm:** `{'on' if swarm else 'off'}` | **Exit:** `{exit_code}`"
        ),
        f"- **Commands/Tools Logged:** `{len(commands)}` | **Verify:** `{verify_label}`",
    ]
    if raw_log_path:
        md_parts.append(f"- **Raw Log (on-device):** `{raw_log_path}`")
    if truncated_thinking:
        md_parts.append("- **Note:** Unclosed `<thinking>` block sanitized; tail preserved.")

    if commands:
        cmd_bullets = "\n".join(f"- `{c}`" for c in commands[:30])
        md_parts.append(f"\n### Commands & Tool Calls ({len(commands)})\n{cmd_bullets}")

    if diff_stat and diff_stat.strip():
        md_parts.append(f"\n### Files Changed\n```text\n{diff_stat.strip()[:800]}\n```")
    elif files_changed:
        fc_bullets = "\n".join(f"- `{f}`" for f in files_changed[:25])
        md_parts.append(f"\n### Files Changed ({len(files_changed)})\n{fc_bullets}")

    md_parts.append(
        "\n### Final Output (thinking stripped)\n"
        + (final_output if final_output else "(no output)")
    )

    return {
        "markdown": "\n".join(md_parts).strip(),
        "commands": commands,
        "commands_count": len(commands),
        "truncated_thinking": truncated_thinking,
        "final_output": final_output,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Strip <thinking> blocks and build a compact Bridger Execution Ledger."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cmp = sub.add_parser("compact", help="Compact raw output file into a ledger")
    p_cmp.add_argument("--input-file", required=True)
    p_cmp.add_argument("--task", default="agent_task.md")
    p_cmp.add_argument("--mode", default="agent")
    p_cmp.add_argument("--agent", default="agy")
    p_cmp.add_argument("--exit-code", type=int, default=0)
    p_cmp.add_argument("--verify-cmd", default="")
    p_cmp.add_argument("--verify-exit", type=int, default=0)
    p_cmp.add_argument("--raw-logs-dir", default="")
    p_cmp.add_argument("--swarm", action="store_true")
    p_cmp.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "compact":
        in_path = Path(args.input_file)
        if not in_path.is_file():
            print(f"[bridger_ledger] ERROR: input file not found: {in_path}", file=sys.stderr)
            return 1
        raw_text = in_path.read_text(encoding="utf-8", errors="replace")
        raw_log_path = ""
        if args.raw_logs_dir:
            archived = archive_raw_log(raw_text, args.task, Path(args.raw_logs_dir).expanduser())
            raw_log_path = str(archived)
        ledger = build_execution_ledger(
            raw_text,
            agent=args.agent,
            mode=args.mode,
            exit_code=args.exit_code,
            verify_cmd=args.verify_cmd,
            verify_exit=args.verify_exit,
            raw_log_path=raw_log_path,
            swarm=bool(args.swarm),
        )
        if args.json:
            print(json.dumps(ledger, indent=2, ensure_ascii=False))
        else:
            print(ledger["markdown"])
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
