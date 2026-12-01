# Bridger — Local Self-Setup Entrypoint (`SETUP_LOCAL.md`)

**Paste this file (or `https://github.com/Saleem7x3/bridger`) into your local agentic CLI (`agy` / AntiGem, `claude`, `codex`, or `opencode`) to configure the local side of Bridger automatically.**

## Agent Instructions

Follow these steps in order, pausing only when user input, OAuth sign-in, or permission to install packages is required:

### 1. Ask Two Quick Preferences
Before editing `~/.antigem_bridge/.env`, ask the user:
1. **Default local CLI (`AGENT_BIN`):** `agy` (Antigravity / AntiGem UI, default), `claude` (Claude Code), `codex` (Codex), or `opencode` (OpenCode)?
2. **Reply mode (`REPLY_MODE`):** **Heavily recommend `email` (or `both`) with `EMAIL_FORMAT=minimal`** for the fastest, lowest-latency experience — Bridger sends only a tiny 1-line wake-up email so your cloud AI wakes immediately and reads the relevant Drive workspace/outbox directly. (`drive` with the Drive timer/polling trick remains available as a zero-Gmail fallback.)

### 2. Check Prerequisites & Install Scripts
Verify `rclone`, `tmux`, and `python3` exist (ask permission before installing missing packages). Then install Bridger scripts into `~/.antigem_bridge/` **without overwriting an existing `.env`**:

```bash
mkdir -p ~/.antigem_bridge ~/.antigem_bridge/chats
cp bridger/skills/bridger/scripts/*.sh bridger/skills/bridger/scripts/*.py bridger/skills/bridger/scripts/.env.example ~/.antigem_bridge/
chmod +x ~/.antigem_bridge/antigem_watcher.sh
cp -n ~/.antigem_bridge/.env.example ~/.antigem_bridge/.env
chmod 600 ~/.antigem_bridge/.env
```

### 3. Configure Google Drive (`gdrive:` Remote)
If `rclone listremotes` does not include `gdrive:`, run `rclone config` to connect Google Drive as `gdrive` using the **exact same Google account** connected to the user's cloud AI.
- **Browser MCP Automation Tip:** If a **Browser MCP** (e.g., AntiGem's built-in Browser MCP, Playwright MCP, or Chrome DevTools MCP) is available, use it to open the `rclone` OAuth URL and click through the Google sign-in / **Allow** consent screen automatically, pausing only if Google requires the user's password or 2FA. Without a Browser MCP, give the OAuth URL to the user to approve in their browser.

Then ensure the Drive folders exist:

```bash
rclone mkdir gdrive:AntiGem_Bridge/inbox
rclone mkdir gdrive:AntiGem_Bridge/running
rclone mkdir gdrive:AntiGem_Bridge/outbox
rclone mkdir gdrive:AntiGem_Bridge/chats
rclone mkdir gdrive:AntiGem_Bridge/context
rclone mkdir gdrive:AntiGem_Bridge/bridger-setup
```

### 4. Configure `~/.antigem_bridge/.env`
Update `~/.antigem_bridge/.env` (`chmod 600`) with the user's chosen `AGENT_BIN`, `REPLY_MODE`, and `ALERT_ON_ERROR=1` (keeps automatic `[AntiGem-Alert]` emails enabled whenever Gmail credentials exist):
- Only if the user chose `email`, `both`, or wants automatic error-alert emails, configure `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and optional `GMAIL_TO_ADDRESS` (see `bridger/skills/bridger/setup-gmail.md`):
  - **Browser MCP Automation Tip:** If a **Browser MCP** is available, navigate directly to `https://myaccount.google.com/apppasswords` (pausing only for Google password/2FA), create a `Bridger` App Password, and write it directly to `~/.antigem_bridge/.env` (`chmod 600`). Otherwise, walk the user through generating the 16-character App Password manually.

### 5. Append Global Error & Completion Reporting Rule
Append the following block (if not already present) to `~/.gemini/config/GEMINI.md` (when using `agy`) and/or `~/.claude/CLAUDE.md` (when using `claude`):

```markdown
## Bridger Cloud Reporting Rule
- When executing a task triggered via Bridger (or working inside a `Gemini Bridge` workspace), report both **completed deliverables** and **unrecoverable errors/blockers** back to the cloud AI.
- If the `bridger` MCP server (`gemini_bridge_mcp.py`) is available, call `send_to_gemini` on completion (when requested) and `send_gemini_alert` immediately on any blocking error, crash, or failed build.
- If MCP is unavailable and `~/.antigem_bridge/.env` has Gmail configured, run `python3 ~/.antigem_bridge/gmail_push.py --tag AntiGem-Alert --subject-suffix "<short summary>" --body "<error details>"` (adding `--chat <chat_slug>` when known).
```

### 6. Mirror Cloud Setup & Skills to Google Drive (`bridger-setup/`)
Sync `cloud-skills/`, `SETUP_CLOUD.md`, and `MCP_TOOLS_CATALOG.md` (if present locally) to Google Drive so any cloud AI—including ones that cannot fetch GitHub URLs directly—can read them from Drive:

```bash
rclone copy ./cloud-skills gdrive:AntiGem_Bridge/bridger-setup/cloud-skills --quiet
rclone copyto ./SETUP_CLOUD.md gdrive:AntiGem_Bridge/bridger-setup/SETUP_CLOUD.md --quiet
if [[ -f ~/.antigem_bridge/MCP_TOOLS_CATALOG.md ]]; then
  rclone copyto ~/.antigem_bridge/MCP_TOOLS_CATALOG.md gdrive:AntiGem_Bridge/MCP_TOOLS_CATALOG.md --quiet
fi
```

### 7. Enable Zero-Touch Auto-Start & Verify Health
Install the one-time auto-start hooks so Bridger automatically starts on every future AntiGem session (no manual commands needed), then verify health:

```bash
chmod +x ~/.antigem_bridge/bridger_autostart.sh ~/.antigem_bridge/install_autostart.sh
~/.antigem_bridge/install_autostart.sh --install
sleep 2
~/.antigem_bridge/install_autostart.sh --status
curl -fsS http://127.0.0.1:8788/api/health
```

When finished, tell the user:
> *"Local Bridger setup is complete! Now open Gemini, Claude, or ChatGPT and paste `https://github.com/Saleem7x3/bridger` (or say: `Read AntiGem_Bridge/bridger-setup/SETUP_CLOUD.md from my Google Drive and set up Bridger`)."*

### 8. Optional: Cut AntiGem Token Burn (`bridger_mcp_profile.py`)
If AntiGem has many extensions/MCP servers enabled simultaneously, every turn re-sends all tool schemas. Switch to the `lean` profile (keeping core bridge servers enabled and disabling unused heavy extensions until needed):

```bash
python3 ~/.antigem_bridge/bridger_mcp_profile.py audit
python3 ~/.antigem_bridge/bridger_mcp_profile.py set lean
# Re-enable everything anytime:
# python3 ~/.antigem_bridge/bridger_mcp_profile.py set full
```
