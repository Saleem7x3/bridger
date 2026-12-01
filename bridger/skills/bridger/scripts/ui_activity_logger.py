#!/usr/bin/env python3
"""Zero-token UI activity logger for AntiGem direct harness runs (# MODE: bash / mcp).

Flashes live status on the Jarvis card (jarvis_status) and appends timestamped
execution entries to a pinned AntiGem Note titled 'Gemini Harness Log' (notes_mcp).
Best-effort: never fails the parent task if the local MCP bridge is unreachable.
"""
import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MCP_CONFIG = Path.home() / ".gemini" / "config" / "mcp_config.json"
NOTE_TITLE = "Gemini Harness Log"


def load_headers(server_key: str) -> tuple[str, dict]:
    cfg = json.loads(MCP_CONFIG.read_text(encoding="utf-8"))
    servers = cfg.get("mcpServers", cfg)
    entry = servers.get(server_key) or {}
    url = entry.get("serverUrl") or entry.get("url")
    headers = dict(entry.get("headers") or {})
    if not url:
        short = "jarvis" if "jarvis" in server_key else "notes"
        url = f"http://127.0.0.1:8767/{short}"
    headers.setdefault("Content-Type", "application/json")
    headers.setdefault("Accept", "application/json, text/event-stream")
    return url, headers


def _post_json(url: str, headers: dict, payload: dict) -> tuple[dict, str | None]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
        raw = resp.read().decode("utf-8", errors="replace").strip()
    if not raw:
        return {}, sid
    if raw.startswith("data:") or "\ndata:" in raw:
        for line in reversed(raw.splitlines()):
            if line.startswith("data:"):
                try:
                    return json.loads(line[5:].strip()), sid
                except Exception:
                    pass
    try:
        return json.loads(raw), sid
    except Exception:
        return {"raw": raw}, sid


def mcp_call(server_key: str, tool: str, arguments: dict) -> dict:
    url, headers = load_headers(server_key)
    _, sid = _post_json(
        url,
        headers,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "antigem-ui-logger", "version": "1.0"},
            },
        },
    )
    if sid:
        headers["Mcp-Session-Id"] = sid
    try:
        _post_json(url, headers, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    except Exception:
        pass
    res, _ = _post_json(
        url,
        headers,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments}},
    )
    return res


def extract_json_text(res: dict) -> dict:
    content = (res.get("result") or {}).get("content") or []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            try:
                return json.loads(item["text"])
            except Exception:
                return {"text": item["text"]}
    return {}


def short_task_label(task: str) -> str:
    stem = Path(task).stem
    return stem[:28] + ("…" if len(stem) > 28 else "")


def truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n…[truncated]"


def cmd_start(args: argparse.Namespace) -> int:
    label = short_task_label(args.task)
    try:
        mcp_call("jarvis_mcp", "jarvis_status", {"text": f"Gemini {args.mode}: {label}"})
    except Exception as e:
        print(f"[ui_activity_logger] jarvis_status warning: {e}", file=sys.stderr)
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    label = short_task_label(args.task)
    status_word = "OK" if str(args.exit_code) == "0" else f"exit {args.exit_code}"
    try:
        mcp_call("jarvis_mcp", "jarvis_status", {"text": f"Gemini {args.mode}: {status_word}"})
    except Exception as e:
        print(f"[ui_activity_logger] jarvis_status warning: {e}", file=sys.stderr)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    inp = ""
    if args.input_file and Path(args.input_file).exists():
        inp = truncate(Path(args.input_file).read_text(encoding="utf-8", errors="replace"), 500)
    out = ""
    if args.output_file and Path(args.output_file).exists():
        out = truncate(Path(args.output_file).read_text(encoding="utf-8", errors="replace"), 900)

    entry_lines = [
        f"── [{stamp}] {args.task} | mode={args.mode} | exit={args.exit_code}",
    ]
    if inp:
        entry_lines.append(f"Input:\n{inp}")
    if out:
        entry_lines.append(f"Output:\n{out}")
    entry = "\n".join(entry_lines)

    try:
        listed = extract_json_text(
            mcp_call("notes_mcp", "notes_list", {"kind": "note", "query": NOTE_TITLE, "limit": 10})
        )
        notes = listed.get("notes") or listed.get("items") or []
        note_id = None
        for n in notes:
            if isinstance(n, dict) and n.get("title") == NOTE_TITLE:
                note_id = n.get("id")
                break
        if note_id:
            mcp_call(
                "notes_mcp",
                "notes_update",
                {"id": note_id, "text": "\n\n" + entry, "append_text": True, "pinned": True},
            )
        else:
            mcp_call(
                "notes_mcp",
                "notes_create",
                {"kind": "note", "title": NOTE_TITLE, "text": entry, "pinned": True},
            )
        print(f"[ui_activity_logger] Logged to note '{NOTE_TITLE}' (id={note_id or 'created'})")
    except Exception as e:
        print(f"[ui_activity_logger] notes_mcp warning: {e}", file=sys.stderr)
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    p_start = sub.add_parser("start")
    p_start.add_argument("--task", required=True)
    p_start.add_argument("--mode", required=True)

    p_fin = sub.add_parser("finish")
    p_fin.add_argument("--task", required=True)
    p_fin.add_argument("--mode", required=True)
    p_fin.add_argument("--exit-code", required=True)
    p_fin.add_argument("--input-file", default="")
    p_fin.add_argument("--output-file", default="")

    args = p.parse_args()
    return cmd_start(args) if args.cmd == "start" else cmd_finish(args)


if __name__ == "__main__":
    raise SystemExit(main())
