#!/usr/bin/env python3
"""Push tagged bridge notifications via Gmail SMTP SSL.

Loads GMAIL_ADDRESS and GMAIL_APP_PASSWORD from ~/.antigem_bridge/.env.
If .env is missing or incomplete, prints a setup notice to stderr and exits 0
(or exits 1 when --strict is specified).
"""

import argparse
from email.message import EmailMessage
import os
import re
import smtplib
import sys

DEFAULT_ENV_PATH = os.path.expanduser("~/.antigem_bridge/.env")
ALLOWED_TAGS = ("To-Gemini", "AntiGem-Done", "AntiGem-Alert")
CHAT_SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


def parse_env_file(env_path: str) -> dict[str, str]:
    """Parse KEY=VALUE lines from an env file, ignoring comments and blank lines."""
    values: dict[str, str] = {}
    with open(env_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):].strip()
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
                val = val[1:-1]
            if key:
                values[key] = val
    return values


def resolve_chat_notify_email(chat_slug: str, env_path: str) -> str:
    """Look up optional per-chat notify_email in <bridge_dir>/chats/<chat_slug>.json."""
    clean = (chat_slug or "").strip()
    if not clean or not CHAT_SLUG_RE.fullmatch(clean):
        return ""
    bridge_dir = os.path.dirname(os.path.abspath(os.path.expanduser(env_path)))
    chat_json = os.path.join(bridge_dir, "chats", f"{clean}.json")
    if not os.path.isfile(chat_json):
        return ""
    try:
        import json
        with open(chat_json, "r", encoding="utf-8") as f:
            obj = json.load(f)
        if isinstance(obj, dict):
            cand = str(obj.get("notify_email") or obj.get("email") or "").strip()
            if cand and EMAIL_RE.fullmatch(cand):
                return cand
    except Exception:
        pass
    return ""


def load_credentials(env_path: str) -> tuple[str, str, str] | None:
    """Return (gmail_address, app_password, to_address) or None if missing/incomplete."""
    if not os.path.exists(env_path):
        return None
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            if not f.read().strip():
                return None
        parsed = parse_env_file(env_path)
    except OSError:
        return None

    address = parsed.get("GMAIL_ADDRESS", "").strip()
    password = parsed.get("GMAIL_APP_PASSWORD", "").strip()
    to_address = parsed.get("GMAIL_TO_ADDRESS", "").strip() or address
    if not address or not password:
        return None
    return address, password, to_address


def validate_tag(value: str) -> str:
    """Validate --tag as <base_tag> or <base_tag>:<chat_slug>."""
    if ":" in value:
        base_tag, chat_slug = value.split(":", 1)
        if base_tag in ALLOWED_TAGS and CHAT_SLUG_RE.fullmatch(chat_slug):
            return value
    elif value in ALLOWED_TAGS:
        return value
    allowed_str = ", ".join(ALLOWED_TAGS)
    raise argparse.ArgumentTypeError(
        f"Invalid tag {value!r}; expected one of ({allowed_str}) optionally followed by ':<slug>' matching [a-zA-Z0-9_-]+"
    )


def validate_chat(value: str) -> str:
    """Validate --chat as empty or matching [a-zA-Z0-9_-]+."""
    if value == "":
        return ""
    if CHAT_SLUG_RE.fullmatch(value):
        return value
    raise argparse.ArgumentTypeError(
        f"Invalid chat slug {value!r}; expected [a-zA-Z0-9_-]+"
    )


def resolve_tag(tag: str, chat: str = "") -> str:
    """Append :<chat> to tag when chat is provided and tag is not already scoped."""
    clean_chat = (chat or "").strip()
    if clean_chat and ":" not in tag:
        return f"{tag}:{clean_chat}"
    return tag


def build_subject(tag: str, subject_suffix: str, chat: str = "") -> str:
    """Format email subject as '[<tag>] <subject_suffix>' (or '[<tag>:<chat>] <subject_suffix>')."""
    effective_tag = resolve_tag(tag, chat)
    clean_suffix = " ".join((subject_suffix or "").splitlines()).strip()
    if clean_suffix:
        return f"[{effective_tag}] {clean_suffix}"
    return f"[{effective_tag}]"


def resolve_body(body: str | None, body_file: str | None) -> str:
    """Resolve email body from --body, --body-file, or stdin."""
    if body is not None:
        return body
    if body_file is not None:
        with open(body_file, "r", encoding="utf-8") as f:
            return f.read()
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return ""


def send_gmail(
    address: str,
    app_password: str,
    subject: str,
    body: str,
    to_address: str | None = None,
) -> None:
    """Send an email to to_address (defaulting to address) via Gmail SMTP SSL."""
    recipient = (to_address or "").strip() or address
    msg = EmailMessage()
    msg["From"] = address
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body or "")

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as server:
        server.login(address, app_password)
        server.send_message(msg)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send tagged bridge notifications via Gmail SMTP SSL.")
    parser.add_argument(
        "--tag",
        required=True,
        type=validate_tag,
        help="Notification tag (To-Gemini, AntiGem-Done, AntiGem-Alert, or <tag>:<chat_slug>)",
    )
    parser.add_argument(
        "--chat",
        default="",
        type=validate_chat,
        help="Optional chat routing slug ([a-zA-Z0-9_-]+) appended as [<tag>:<slug>] if --tag has no ':'",
    )
    parser.add_argument("--subject-suffix", default="", help="Text appended after [<tag>]")
    parser.add_argument("--to", default="", help="Explicit recipient email override (precedence over chats/<slug>.json and .env)")
    body_group = parser.add_mutually_exclusive_group()
    body_group.add_argument("--body", default=None, help="Message body text")
    body_group.add_argument("--body-file", default=None, help="Path to file containing message body")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without sending via SMTP")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if .env is missing/incomplete")
    parser.add_argument(
        "--env-file",
        default=os.environ.get("GMAIL_ENV_FILE") or DEFAULT_ENV_PATH,
        help=f"Path to .env file (default: {DEFAULT_ENV_PATH})",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    subject = build_subject(args.tag, args.subject_suffix, args.chat)

    try:
        body = resolve_body(args.body, args.body_file)
    except OSError as exc:
        print(f"[gmail_push] Cannot read body file: {exc}", file=sys.stderr)
        return 1

    env_path = os.path.expanduser(args.env_file)
    creds = load_credentials(env_path)
    if creds is None:
        print(
            f"[gmail_push] Setup notice: {env_path} is missing, empty, or lacks "
            "GMAIL_ADDRESS / GMAIL_APP_PASSWORD. Copy ~/.antigem_bridge/.env.example "
            "to ~/.antigem_bridge/.env and configure a Google App Password "
            "(see ~/projects/gemini-bridge/SETUP_GMAIL.md).",
            file=sys.stderr,
        )
        if args.dry_run:
            print(f"[gmail_push] DRY RUN (unconfigured): Subject={subject!r}, BodyBytes={len(body.encode('utf-8'))}")
        return 1 if args.strict else 0

    address, app_password, default_to = creds
    explicit_to = (getattr(args, "to", "") or "").strip()
    if explicit_to and EMAIL_RE.fullmatch(explicit_to):
        to_address = explicit_to
    else:
        chat_slug = args.chat or (args.tag.split(":", 1)[1] if ":" in args.tag else "")
        to_address = resolve_chat_notify_email(chat_slug, args.env_file) or default_to
    if args.dry_run:
        print(f"[gmail_push] DRY RUN")
        print(f"From: {address}")
        print(f"To: {to_address}")
        print(f"Subject: {subject}")
        print("Body:")
        print(body)
        return 0

    try:
        send_gmail(address, app_password, subject, body, to_address=to_address)
    except (smtplib.SMTPException, OSError) as exc:
        print(f"[gmail_push] Failed to send email: {exc}", file=sys.stderr)
        return 1

    print(f"[gmail_push] Sent {subject!r} to {to_address}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
