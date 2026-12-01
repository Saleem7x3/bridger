#!/usr/bin/env python3
"""Shared append-only JSONL message log for AntiGem <-> Gemini Bridger UI.

Stores direct outbound/inbound bridge notifications (send_to_gemini,
send_gemini_alert, user UI messages, and optional agent replies) in
~/.antigem_bridge/bridge_messages.jsonl without storing any credentials.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BRIDGE_DIR = os.path.expanduser("~/.antigem_bridge")
LOG_FILENAME = "bridge_messages.jsonl"
LOCK_FILENAME = ".bridge_messages.lock"


def get_bridge_dir(bridge_dir: str | Path | None = None) -> Path:
    raw = bridge_dir or os.environ.get("LOCAL_BRIDGE_DIR") or DEFAULT_BRIDGE_DIR
    return Path(os.path.expanduser(str(raw)))


def get_log_path(bridge_dir: str | Path | None = None) -> Path:
    return get_bridge_dir(bridge_dir) / LOG_FILENAME


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_message_id() -> str:
    return f"msg_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"


def normalize_record(entry: dict) -> dict:
    epoch_ms = entry.get("epoch_ms")
    if not isinstance(epoch_ms, int):
        epoch_ms = int(time.time() * 1000)

    ts = str(entry.get("ts") or "").strip() or utc_now_iso()
    rec_id = str(entry.get("id") or "").strip() or make_message_id()

    return {
        "id": rec_id,
        "ts": ts,
        "epoch_ms": epoch_ms,
        "direction": str(entry.get("direction") or "to_gemini"),
        "source": str(entry.get("source") or "user_ui"),
        "sender": str(entry.get("sender") or "You"),
        "tag": str(entry.get("tag") or "To-Gemini"),
        "chat": str(entry.get("chat") or "").strip(),
        "project": str(entry.get("project") or "").strip(),
        "subject": str(entry.get("subject") or "").strip(),
        "message": str(entry.get("message") or ""),
        "delivery": str(entry.get("delivery") or "email"),
        "drive_file": str(entry.get("drive_file") or "").strip(),
        "ok": bool(entry.get("ok", True)),
        "status_detail": str(entry.get("status_detail") or "").strip(),
    }


def append_message(entry: dict, bridge_dir: str | Path | None = None) -> dict:
    bdir = get_bridge_dir(bridge_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    log_path = bdir / LOG_FILENAME
    lock_path = bdir / LOCK_FILENAME
    record = normalize_record(entry)
    line = json.dumps(record, ensure_ascii=False) + "\n"

    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
    return record


def read_messages(
    bridge_dir: str | Path | None = None,
    *,
    limit: int | None = 200,
    chat: str | None = None,
    newest_first: bool = True,
) -> list[dict]:
    log_path = get_log_path(bridge_dir)
    if not log_path.exists():
        return []

    records: list[dict] = []
    chat_filter = (chat or "").strip()
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(obj, dict):
                    continue
                if chat_filter and str(obj.get("chat") or "").strip() != chat_filter:
                    continue
                records.append(obj)
    except OSError:
        return []

    records.sort(key=lambda r: (int(r.get("epoch_ms") or 0), str(r.get("ts") or "")), reverse=newest_first)
    if limit is not None and limit > 0:
        return records[:limit]
    return records
