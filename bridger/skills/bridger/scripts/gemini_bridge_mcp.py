#!/usr/bin/env python3
"""Minimal JSON-RPC 2.0 stdio MCP server for AntiGem <-> Gemini Gmail notifications.

Exposes:
  - send_to_gemini(message: str, project: str = "", chat: str = "")
  - send_gemini_alert(summary: str, task: str = "", chat: str = "")
"""

import json
import os
import re
import subprocess
import sys

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "gemini_bridge_mcp", "version": "2.3.0"}
DEFAULT_GMAIL_PUSH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gmail_push.py")
CHAT_SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]+$")

TOOLS = [
    {
        "name": "send_to_gemini",
        "description": (
            "Send an email notification tagged [To-Gemini] (or [To-Gemini:<chat>]) "
            "via gmail_push.py with a message, optional project context, and optional chat slug."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Message body to send to Gemini.",
                },
                "project": {
                    "type": "string",
                    "description": "Optional project name or context.",
                    "default": "",
                },
                "chat": {
                    "type": "string",
                    "description": (
                        "Optional Gemini chat routing slug ([a-zA-Z0-9_-]+) to send "
                        "[To-Gemini:<chat>]. Omit for global [To-Gemini]."
                    ),
                    "default": "",
                },
            },
            "required": ["message"],
        },
    },
    {
        "name": "send_gemini_alert",
        "description": (
            "Send an alert email tagged [AntiGem-Alert] (or [AntiGem-Alert:<chat>]) "
            "via gmail_push.py when a task or bridge error requires attention."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Alert summary details.",
                },
                "task": {
                    "type": "string",
                    "description": "Optional task filename or identifier.",
                    "default": "",
                },
                "chat": {
                    "type": "string",
                    "description": (
                        "Optional Gemini chat routing slug ([a-zA-Z0-9_-]+) to send "
                        "[AntiGem-Alert:<chat>]. Omit for global [AntiGem-Alert]."
                    ),
                    "default": "",
                },
            },
            "required": ["summary"],
        },
    },
]


def _get_gmail_push_path() -> str:
    return os.path.expanduser(os.environ.get("GMAIL_PUSH") or DEFAULT_GMAIL_PUSH)


def _run_gmail_push(tag: str, subject_suffix: str, body: str, chat: str = "") -> tuple[int, str]:
    gmail_push_path = _get_gmail_push_path()
    cmd = [
        sys.executable,
        gmail_push_path,
        "--tag",
        tag,
        "--subject-suffix",
        subject_suffix,
        "--body",
        body,
    ]
    if chat:
        cmd.extend(["--chat", chat])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    combined = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part.strip())
    return proc.returncode, combined or f"gmail_push.py exited with code {proc.returncode}"


def _make_suffix(primary: str, fallback_text: str, default_label: str) -> str:
    clean_primary = " ".join(primary.splitlines()).strip()
    if clean_primary:
        return clean_primary[:80]
    for line in fallback_text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped[:80]
    return default_label


def _normalize_chat(raw_chat: object) -> tuple[str | None, str | None]:
    if raw_chat is None:
        return "", None
    if not isinstance(raw_chat, str):
        return None, "Parameter 'chat' must be a string."
    chat = raw_chat.strip()
    if chat and not CHAT_SLUG_RE.fullmatch(chat):
        return None, "Parameter 'chat' must match [a-zA-Z0-9_-]+."
    return chat, None


try:
    import bridge_log
except ImportError:  # pragma: no cover - optional if deployed standalone
    bridge_log = None


def _log_bridge_event(
    tag: str,
    chat: str,
    context: str,
    suffix: str,
    message: str,
    rc: int,
    output: str,
) -> None:
    if bridge_log is None:
        return
    try:
        effective_tag = f"{tag}:{chat}" if chat else tag
        subject = f"[{effective_tag}] {suffix}" if suffix else f"[{effective_tag}]"
        bridge_log.append_message(
            {
                "direction": "to_gemini",
                "source": "agent_mcp",
                "sender": "Agent (MCP)",
                "tag": tag,
                "chat": chat,
                "project": context,
                "subject": subject,
                "message": message,
                "delivery": "email",
                "ok": rc == 0,
                "status_detail": output[:500],
            }
        )
    except Exception:
        pass


def _dispatch_notification(
    tag: str,
    primary_text: object,
    primary_name: str,
    context_text: object,
    context_label: str,
    default_suffix: str,
    raw_chat: object = "",
) -> dict:
    if not isinstance(primary_text, str) or not primary_text.strip():
        return {
            "content": [{"type": "text", "text": f"Parameter '{primary_name}' must be a non-empty string."}],
            "isError": True,
        }
    chat, chat_err = _normalize_chat(raw_chat)
    if chat_err:
        return {
            "content": [{"type": "text", "text": chat_err}],
            "isError": True,
        }
    context = str(context_text or "").strip()
    suffix = _make_suffix(context, primary_text, default_suffix)
    body = f"{context_label}: {context}\n\n{primary_text}" if context else primary_text
    rc, output = _run_gmail_push(tag, suffix, body, chat=chat or "")
    _log_bridge_event(
        tag=tag,
        chat=chat or "",
        context=context,
        suffix=suffix,
        message=primary_text.strip(),
        rc=rc,
        output=output,
    )
    return {
        "content": [{"type": "text", "text": output}],
        "isError": rc != 0,
    }


def send_to_gemini(message: str, project: str = "", chat: str = "") -> dict:
    return _dispatch_notification(
        tag="To-Gemini",
        primary_text=message,
        primary_name="message",
        context_text=project,
        context_label="Project",
        default_suffix="Message from AntiGem",
        raw_chat=chat,
    )


def send_gemini_alert(summary: str, task: str = "", chat: str = "") -> dict:
    return _dispatch_notification(
        tag="AntiGem-Alert",
        primary_text=summary,
        primary_name="summary",
        context_text=task,
        context_label="Task",
        default_suffix="Bridge Alert",
        raw_chat=chat,
    )


def handle_tool_call(name: str, arguments: dict) -> dict:
    if name == "send_to_gemini":
        return send_to_gemini(
            arguments.get("message"),
            arguments.get("project", ""),
            arguments.get("chat", ""),
        )

    if name == "send_gemini_alert":
        return send_gemini_alert(
            arguments.get("summary"),
            arguments.get("task", ""),
            arguments.get("chat", ""),
        )

    return {
        "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
        "isError": True,
    }


def handle_request(req: dict) -> dict | None:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params")

    if not isinstance(method, str):
        if req_id is not None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid Request"},
            }
        return None

    # JSON-RPC notifications have no id and must not receive a response.
    if req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        if not isinstance(params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params for tools/call"},
            }
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Expected tool name and object arguments"},
            }
        try:
            result = handle_tool_call(tool_name, arguments)
        except Exception as exc:  # noqa: BLE001
            result = {
                "content": [{"type": "text", "text": f"Tool execution error: {exc}"}],
                "isError": True,
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _ensure_bridger_running() -> None:
    """Trigger idempotent bridger_autostart.sh completely detached so MCP stdio stays clean."""
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridger_autostart.sh")
    if not os.path.isfile(script):
        return
    try:
        subprocess.Popen(
            ["bash", script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        pass


def main() -> int:
    _ensure_bridger_running()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        if not isinstance(req, dict):
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
