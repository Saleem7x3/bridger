#!/usr/bin/env python3
"""Zero-LLM direct MCP HTTP runner for AntiGem Bridge (# MODE: mcp).

Reads a JSON payload file containing either a single call object or a list of
call objects:
  {"server": "android|browser|jarvis|notes", "tool": "<tool_name>", "args": {...}}

Authenticates to http://127.0.0.1:8767/<server> using headers from
~/.gemini/config/mcp_config.json, executes MCP initialize +
notifications/initialized + tools/call, and prints structured JSON to stdout.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_CONFIG_PATH = os.path.expanduser("~/.gemini/config/mcp_config.json")
PROTOCOL_VERSION = "2024-11-05"

SERVER_ALIASES = {
    "android": ("android_automation_mcp", "http://127.0.0.1:8767/android"),
    "android_automation_mcp": ("android_automation_mcp", "http://127.0.0.1:8767/android"),
    "browser": ("browser_mcp", "http://127.0.0.1:8767/browser"),
    "browser_mcp": ("browser_mcp", "http://127.0.0.1:8767/browser"),
    "jarvis": ("jarvis_mcp", "http://127.0.0.1:8767/jarvis"),
    "jarvis_mcp": ("jarvis_mcp", "http://127.0.0.1:8767/jarvis"),
    "notes": ("notes_mcp", "http://127.0.0.1:8767/notes"),
    "notes_mcp": ("notes_mcp", "http://127.0.0.1:8767/notes"),
    "extension_developer": ("custom_plugin_developer_mcp", "http://127.0.0.1:8767/extension_developer"),
    "custom_plugin_developer_mcp": ("custom_plugin_developer_mcp", "http://127.0.0.1:8767/extension_developer"),
}


class McpRunnerError(Exception):
    """Raised on configuration, payload, transport, or protocol failures."""


def _parse_sse_or_json(raw: str) -> dict | None:
    text = raw.strip()
    if not text:
        return None
    if text.startswith("data:") or "\ndata:" in text:
        last_obj = None
        for line in text.splitlines():
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload and payload != "[DONE]":
                    last_obj = json.loads(payload)
        return last_obj
    return json.loads(text)


class DirectMcpClient:
    """Minimal Streamable HTTP JSON-RPC 2.0 client (stdlib only)."""

    def __init__(self, server_url: str, headers: dict[str, str], timeout: float = 30.0) -> None:
        self.server_url = server_url
        self.base_headers = dict(headers)
        self.timeout = timeout
        self.session_id: str | None = None
        self._next_id = 1

    def _post(
        self,
        method: str,
        params: dict | None = None,
        notify: bool = False,
    ) -> tuple[dict[str, str], dict | None]:
        headers = dict(self.base_headers)
        headers["Content-Type"] = "application/json"
        headers["Accept"] = "application/json, text/event-stream"
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id

        body: dict = {"jsonrpc": "2.0", "method": method}
        if not notify:
            body["id"] = self._next_id
            self._next_id += 1
        if params is not None:
            body["params"] = params

        req = urllib.request.Request(
            self.server_url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                raw = resp.read().decode("utf-8", errors="replace")
                return resp_headers, _parse_sse_or_json(raw)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
            raise McpRunnerError(f"HTTP {exc.code} from {self.server_url}: {detail[:300]}") from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise McpRunnerError(f"Cannot reach {self.server_url}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise McpRunnerError(f"Invalid JSON from {self.server_url}: {exc}") from exc

    def initialize(self) -> None:
        self.session_id = None
        resp_headers, data = self._post(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "antigem-bridge-direct-mcp", "version": "1.0"},
            },
        )
        if not data or "error" in data:
            raise McpRunnerError(f"MCP initialize failed on {self.server_url}: {data}")
        self.session_id = resp_headers.get("mcp-session-id")
        try:
            self._post("notifications/initialized", {}, notify=True)
        except McpRunnerError:
            pass

    def call_tool(self, tool_name: str, arguments: dict) -> dict:
        if self._next_id == 1:
            self.initialize()
        _, data = self._post("tools/call", {"name": tool_name, "arguments": arguments})
        if not data:
            raise McpRunnerError(f"Empty response from tool {tool_name}")
        return data


def load_mcp_config(config_path: str) -> dict:
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except OSError as exc:
        raise McpRunnerError(f"Cannot read MCP config {config_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise McpRunnerError(f"Invalid JSON in MCP config {config_path}: {exc}") from exc

    servers = cfg.get("mcpServers")
    if not isinstance(servers, dict):
        raise McpRunnerError(f"Missing 'mcpServers' object in {config_path}")
    return servers


def resolve_server_endpoint(server_name: str, mcp_servers: dict) -> tuple[str, str, dict[str, str]]:
    key_norm = server_name.strip().lower()
    if key_norm not in SERVER_ALIASES:
        raise McpRunnerError(
            f"Unsupported MCP server {server_name!r}; expected one of: android, browser, jarvis, notes, extension_developer"
        )
    config_key, default_url = SERVER_ALIASES[key_norm]
    entry = mcp_servers.get(config_key)
    if isinstance(entry, dict):
        url = str(entry.get("serverUrl") or default_url)
        raw_headers = entry.get("headers") or {}
        headers = {str(k): str(v) for k, v in raw_headers.items()} if isinstance(raw_headers, dict) else {}
        return config_key, url, headers

    # Fallback: borrow X-Device-Id from any configured 127.0.0.1:8767 server.
    fallback_headers: dict[str, str] = {}
    for candidate in mcp_servers.values():
        if isinstance(candidate, dict) and "127.0.0.1:8767" in str(candidate.get("serverUrl") or ""):
            raw_headers = candidate.get("headers") or {}
            if isinstance(raw_headers, dict) and raw_headers:
                fallback_headers = {str(k): str(v) for k, v in raw_headers.items()}
                break
    return config_key, default_url, fallback_headers


def _unwrap_markdown_json_fence(raw_text: str) -> str:
    stripped = raw_text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if len(lines) >= 2 and lines[0].lstrip().startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return stripped


def load_payload_calls(payload_file: str) -> list[dict]:
    if payload_file == "-":
        raw = sys.stdin.read()
    else:
        try:
            with open(payload_file, "r", encoding="utf-8") as f:
                raw = f.read()
        except OSError as exc:
            raise McpRunnerError(f"Cannot read payload file {payload_file}: {exc}") from exc

    cleaned = _unwrap_markdown_json_fence(raw)
    if not cleaned:
        raise McpRunnerError("Empty MCP payload")

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise McpRunnerError(f"Invalid JSON in payload: {exc}") from exc

    raw_calls = [parsed] if isinstance(parsed, dict) else parsed
    if not isinstance(raw_calls, list) or not raw_calls:
        raise McpRunnerError("Payload must be a JSON object or a non-empty JSON array of call objects")

    calls: list[dict] = []
    for idx, item in enumerate(raw_calls):
        if not isinstance(item, dict):
            raise McpRunnerError(f"Call at index {idx} must be a JSON object")
        server = item.get("server")
        tool = item.get("tool")
        args = item.get("args") if "args" in item else item.get("arguments", {})
        if not isinstance(server, str) or not server.strip():
            raise McpRunnerError(f"Call at index {idx} is missing a non-empty 'server' string")
        if not isinstance(tool, str) or not tool.strip():
            raise McpRunnerError(f"Call at index {idx} is missing a non-empty 'tool' string")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise McpRunnerError(f"Call at index {idx} field 'args' must be a JSON object")
        calls.append({"server": server.strip(), "tool": tool.strip(), "args": args})
    return calls


def _format_tool_response(index: int, server: str, tool: str, response: dict) -> dict:
    if "error" in response:
        return {
            "index": index,
            "server": server,
            "tool": tool,
            "ok": False,
            "isError": True,
            "error": response["error"],
        }

    result = response.get("result")
    if not isinstance(result, dict):
        return {
            "index": index,
            "server": server,
            "tool": tool,
            "ok": True,
            "isError": False,
            "result": result,
        }

    content = result.get("content")
    texts: list[str] = []
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(str(item.get("text") or ""))

    is_error = bool(result.get("isError", False))
    formatted: dict = {
        "index": index,
        "server": server,
        "tool": tool,
        "ok": not is_error,
        "isError": is_error,
    }
    if texts:
        joined = "\n".join(texts)
        formatted["text"] = joined
        try:
            formatted["data"] = json.loads(joined)
        except (ValueError, TypeError):
            pass
    if content is not None:
        formatted["content"] = content
    return formatted


def execute_calls(calls: list[dict], mcp_servers: dict, timeout: float) -> dict:
    clients: dict[str, DirectMcpClient] = {}
    results: list[dict] = []
    succeeded = 0
    failed = 0

    for idx, call in enumerate(calls):
        server = call["server"]
        tool = call["tool"]
        args = call["args"]
        try:
            config_key, url, headers = resolve_server_endpoint(server, mcp_servers)
            client = clients.get(config_key)
            if client is None:
                client = DirectMcpClient(url, headers, timeout=timeout)
                client.initialize()
                clients[config_key] = client
            raw_resp = client.call_tool(tool, args)
            item_result = _format_tool_response(idx, server, tool, raw_resp)
        except McpRunnerError as exc:
            item_result = {
                "index": idx,
                "server": server,
                "tool": tool,
                "ok": False,
                "isError": True,
                "error": str(exc),
            }

        if item_result.get("ok"):
            succeeded += 1
        else:
            failed += 1
        results.append(item_result)

    return {
        "ok": failed == 0,
        "mode": "mcp",
        "total": len(calls),
        "succeeded": succeeded,
        "failed": failed,
        "results": results,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Execute direct MCP tool calls without an LLM.")
    parser.add_argument("--payload-file", required=True, help="Path to JSON payload file (or '-' for stdin)")
    parser.add_argument(
        "--config",
        default=os.environ.get("ANTIGEM_MCP_CONFIG") or DEFAULT_CONFIG_PATH,
        help=f"Path to mcp_config.json (default: {DEFAULT_CONFIG_PATH})",
    )
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP request timeout in seconds")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    config_path = os.path.expanduser(args.config)
    try:
        mcp_servers = load_mcp_config(config_path)
        calls = load_payload_calls(args.payload_file)
    except McpRunnerError as exc:
        err_payload = {
            "ok": False,
            "mode": "mcp",
            "total": 0,
            "succeeded": 0,
            "failed": 1,
            "error": str(exc),
            "results": [],
        }
        print(json.dumps(err_payload, indent=2))
        return 1

    summary = execute_calls(calls, mcp_servers, timeout=args.timeout)
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
