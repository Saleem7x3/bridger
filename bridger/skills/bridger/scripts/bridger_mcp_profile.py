#!/usr/bin/env python3
"""
Bridger v2.4 — AntiGem MCP Profile Manager & Token-Burn Auditor.

Reduces AntiGem per-turn input token overhead (often 50k-70k+ tokens/turn when
15+ MCP servers are enabled simultaneously) by safely toggling `"disabled"` in
~/.gemini/config/mcp_config.json without ever removing URLs, headers, or OAuth.

Commands:
  audit                 Measure tool count & estimated schema tokens per server
  status                Show enabled vs. disabled servers & current profile
  set <lean|full>       Switch between lean (bridge/core only) and full profiles
  enable <server>       Enable a single MCP server
  disable <server>      Disable a single MCP server
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

DEFAULT_MCP_CONFIG = Path.home() / ".gemini" / "config" / "mcp_config.json"

LEAN_KEEP_SERVERS = frozenset(
    {
        "jarvis_mcp",
        "gemini_bridge_mcp",
        "bridger",
        "notes_mcp",
        "mini_app_developer_mcp",
        "drive",
    }
)


def load_mcp_config(cfg_path: Path) -> dict:
    if not cfg_path.is_file():
        raise FileNotFoundError(f"MCP config not found: {cfg_path}")
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {cfg_path}")
    return data


def save_mcp_config_atomic(cfg_path: Path, data: dict) -> Path:
    bak_path = cfg_path.with_name(cfg_path.name + ".bak")
    if cfg_path.is_file() and not bak_path.is_file():
        shutil.copy2(cfg_path, bak_path)
    tmp_path = cfg_path.with_name(f".{cfg_path.name}.tmp.{os.getpid()}")
    tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp_path, cfg_path)
    return bak_path


def _rpc_http(url: str, headers: dict | None, method: str, params: dict, rid: int, timeout: float = 3.0) -> dict:
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if isinstance(headers, dict):
        h.update(headers)
    req = urllib.request.Request(
        url,
        data=json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}).encode("utf-8"),
        headers=h,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    for line in raw.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    return json.loads(raw)


def audit_servers(cfg_path: Path, probe_http: bool = True) -> dict:
    cfg = load_mcp_config(cfg_path)
    srvs = cfg.get("mcpServers") or {}
    rows: list[dict] = []
    enabled_tools = 0
    enabled_bytes = 0
    enabled_count = 0
    disabled_count = 0

    for name, s in sorted(srvs.items()):
        if not isinstance(s, dict):
            continue
        disabled = bool(s.get("disabled", False))
        if disabled:
            disabled_count += 1
        else:
            enabled_count += 1

        url = s.get("serverUrl") or s.get("url") or ""
        row: dict = {
            "name": name,
            "disabled": disabled,
            "in_lean": name in LEAN_KEEP_SERVERS,
            "type": "local_http" if (url and "127.0.0.1" in url) else ("stdio" if s.get("command") else "remote"),
            "tools": None,
            "schema_bytes": None,
            "est_tokens": None,
        }
        if probe_http and row["type"] == "local_http":
            try:
                _rpc_http(
                    url,
                    s.get("headers"),
                    "initialize",
                    {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "bridger-audit", "version": "2.4.0"}},
                    1,
                )
                tools = _rpc_http(url, s.get("headers"), "tools/list", {}, 2).get("result", {}).get("tools", [])
                b = len(json.dumps(tools))
                row["tools"] = len(tools)
                row["schema_bytes"] = b
                row["est_tokens"] = b // 4
                if not disabled:
                    enabled_tools += len(tools)
                    enabled_bytes += b
            except Exception as exc:
                row["error"] = type(exc).__name__
        rows.append(row)

    # Determine effective profile
    non_lean_enabled = [r["name"] for r in rows if not r["disabled"] and not r["in_lean"]]
    lean_disabled = [r["name"] for r in rows if r["disabled"] and r["in_lean"]]
    if not non_lean_enabled and not lean_disabled:
        profile = "lean"
    elif disabled_count == 0:
        profile = "full"
    else:
        profile = "custom"

    return {
        "ok": True,
        "profile": profile,
        "enabled_count": enabled_count,
        "disabled_count": disabled_count,
        "enabled_local_tools": enabled_tools,
        "enabled_local_schema_bytes": enabled_bytes,
        "est_tokens_per_turn": enabled_bytes // 4,
        "servers": rows,
    }


def apply_profile(cfg_path: Path, profile: str, extra_keep: list[str] | None = None) -> dict:
    cfg = load_mcp_config(cfg_path)
    srvs = cfg.get("mcpServers")
    if not isinstance(srvs, dict):
        raise ValueError("mcpServers object missing from config")

    keep = set(LEAN_KEEP_SERVERS)
    if extra_keep:
        keep.update(x.strip() for x in extra_keep if x.strip())

    changed: list[str] = []
    for name, s in srvs.items():
        if not isinstance(s, dict):
            continue
        target_disabled = False if profile == "full" else (name not in keep)
        cur_disabled = bool(s.get("disabled", False))
        if cur_disabled != target_disabled:
            s["disabled"] = target_disabled
            changed.append(f"{name}:{'disabled' if target_disabled else 'enabled'}")

    bak_path = save_mcp_config_atomic(cfg_path, cfg)
    return {
        "ok": True,
        "profile": profile,
        "changed": changed,
        "backup": str(bak_path),
    }


def toggle_server(cfg_path: Path, server_name: str, enable: bool) -> dict:
    cfg = load_mcp_config(cfg_path)
    srvs = cfg.get("mcpServers") or {}
    if server_name not in srvs or not isinstance(srvs[server_name], dict):
        raise KeyError(f"MCP server not found: {server_name}")
    srvs[server_name]["disabled"] = not enable
    save_mcp_config_atomic(cfg_path, cfg)
    return {"ok": True, "server": server_name, "enabled": enable}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Manage AntiGem MCP profiles to control per-turn token burn.")
    p.add_argument("--config", default=str(DEFAULT_MCP_CONFIG))
    p.add_argument("--json", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("audit", help="Probe local HTTP MCP servers and report tool/token overhead")
    sub.add_parser("status", help="Show current enabled/disabled servers without probing HTTP")

    p_set = sub.add_parser("set", help="Apply a profile preset")
    p_set.add_argument("profile", choices=("lean", "full"))
    p_set.add_argument("--keep", action="append", default=[], help="Extra server name(s) to keep enabled in lean mode")

    p_en = sub.add_parser("enable", help="Enable a single MCP server")
    p_en.add_argument("server")

    p_dis = sub.add_parser("disable", help="Disable a single MCP server")
    p_dis.add_argument("server")

    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg_path = Path(args.config).expanduser()
    try:
        if args.cmd == "audit":
            res = audit_servers(cfg_path, probe_http=True)
        elif args.cmd == "status":
            res = audit_servers(cfg_path, probe_http=False)
        elif args.cmd == "set":
            res = apply_profile(cfg_path, args.profile, extra_keep=args.keep)
        elif args.cmd == "enable":
            res = toggle_server(cfg_path, args.server, enable=True)
        elif args.cmd == "disable":
            res = toggle_server(cfg_path, args.server, enable=False)
        else:
            return 2
    except Exception as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"[bridger_mcp_profile] ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        if args.cmd in ("audit", "status"):
            print(f"Profile: {res['profile']} (enabled={res['enabled_count']}, disabled={res['disabled_count']})")
            if args.cmd == "audit":
                print(
                    f"Enabled local HTTP MCP tools: {res['enabled_local_tools']} "
                    f"(~{res['est_tokens_per_turn']} input tokens/turn)"
                )
            for r in res["servers"]:
                st = "OFF" if r["disabled"] else "ON "
                tok = f" | tools={r['tools']} (~{r['est_tokens']} tok/turn)" if r["tools"] is not None else f" | {r['type']}"
                print(f"  [{st}] {r['name']}{tok}")
        elif args.cmd == "set":
            print(f"Applied profile '{res['profile']}' ({len(res['changed'])} changes; backup: {res['backup']})")
        else:
            print(f"Server '{res['server']}' -> {'enabled' if res['enabled'] else 'disabled'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
