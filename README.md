# Bridger — Use Gemini Neon model in Agentic CLIs like Claude Code & Antigravity🔥

Turn Any Cloud Chatbot into a Local Autonomous Agent (Like Hermes / OpenClaw)

**You type a prompt in Gemini, Claude, or ChatGPT—and your phone/PC does the work.**

> [!TIP]
> **Highlight:** Through Bridger, you can use the **Neon** model in **Antigravity**—letting it drive your local workspaces, terminal, and tools seamlessly.

**Bridger** connects any Drive-connected cloud AI chatbot (**Gemini, Claude, ChatGPT**, etc.) with local agentic CLIs (**Antigravity, Claude Code, Codex, OpenCode, AntiGem**) and your phone's built-in tools. **No VPS, no port forwarding, no webhooks—just Google Drive.**

You do **not** need to memorize terminal commands or manually run `pip install` steps—both your local CLI and your cloud AI can self-configure from this repository in two pastes.

---

## 2-Paste Dual-End Setup (Local CLI + Cloud AI)

Get both ends connected automatically without hand-editing configs or copying folder IDs:

1. **Paste 1 — Local CLI (AntiGem / Termux / Desktop CLI):**
   Paste `https://github.com/Saleem7x3/bridger` into AntiGem, Claude Code, Codex, or OpenCode and ask it to follow [`SETUP_LOCAL.md`](SETUP_LOCAL.md).
   - Asks your default CLI (`agy`, `claude`, `codex`, `opencode`) and reply mode (`drive`, `email`, `both`).
   - Installs scripts into `~/.antigem_bridge/`, enables `ALERT_ON_ERROR=1` (automatic `[AntiGem-Alert]` emails on any non-zero exit when Gmail is configured), and appends the global error/completion reporting rule to `GEMINI.md` / `CLAUDE.md`.
   - Connects `rclone` (`gdrive:`) and mirrors `cloud-skills/` + `SETUP_CLOUD.md` into `gdrive:AntiGem_Bridge/bridger-setup/`.
   - Starts the background watcher and local Mini App UI server (`http://127.0.0.1:8788`, featuring `GET /api/chats` and a live **Target Chat** dropdown).

2. **Paste 2 — Cloud AI (Gemini / Claude / ChatGPT):**
   Paste `https://github.com/Saleem7x3/bridger` into your cloud AI and ask it to follow [`SETUP_CLOUD.md`](SETUP_CLOUD.md).
   - **GitHub-blocked cloud AI fallback:** Just say *"Read `AntiGem_Bridge/bridger-setup/SETUP_CLOUD.md` from my Google Drive and set up Bridger."*
   - Automatically discovers your own `AntiGem_Bridge` Drive folder IDs (zero hardcoded personal IDs).
   - Saves the 4 generalized cloud skill packs from [`cloud-skills/`](cloud-skills/) (`bridger-core`, `spawn-subagents`, `spawn-mini-swarm`, `android-dev`).
   - Registers the chat in `AntiGem_Bridge/chats/<chat_slug>.json` so it appears automatically in the Bridger Mini App's **Target Chat** dropdown.

---

## Step-by-Step Setup Guide (AntiGem Plugin UI)

*(The steps below use **Gemini** as the primary example, and the same workflow works with **Claude**, **ChatGPT**, or any other cloud AI connected to Google Drive.)*

### Step 1: Add the Bridger Plugin in AntiGem

1. Open the **AntiGem** app on your phone.
2. Go to **Settings → Custom AntiGem Plugins → Repositories**.
3. Paste this repository address and add it:
   ```text
   Saleem7x3/bridger
   ```
   *(You can also paste the full link: `https://github.com/Saleem7x3/bridger`)*
4. Find **Bridger** in the list and tap **Install**.

---

### Step 2: Ask AntiGem to Set It Up (Choose Your CLI & Reply Mode)

Instead of typing setup commands yourself, let AntiGem's built-in agent do the heavy lifting:

1. Open a new chat in AntiGem.
2. Select the Bridger skill by typing `/plu:bridger:bridger` (or simply paste `https://github.com/Saleem7x3/bridger` into the chat).
3. Tell AntiGem your preferences in plain English, for example:
   > *"Please set up the Bridger plugin for me step by step using Claude Code as my default CLI and Drive-only replies. Pause whenever you need me to sign in or approve something."*

AntiGem will configure:
* **Your default local CLI** — **Antigravity (`agy`)**, **Claude Code (`claude`)**, **Codex (`codex`)**, or **OpenCode (`opencode`)** (and you can still switch per task anytime).
* **Your reply mode (`REPLY_MODE`)**:
  * **Google Drive only (`drive`, default):** Results are saved straight to `AntiGem_Bridge/outbox/` — works out of the box with **zero Gmail setup**.
  * **Gmail (`email`):** Sends results directly to your inbox (automatically falls back to Drive if Gmail isn't reachable).
  * **Both (`both`):** Saves full output to Drive `outbox/` and sends a Gmail push notification.
* **Automatic error alerts (`ALERT_ON_ERROR=1`, default):** Whenever Gmail credentials are present in `.env`, any non-zero exit code automatically fires an `[AntiGem-Alert]` (or `[AntiGem-Alert:<chat_slug>]`) email even in Drive-only mode.

You can toggle reply mode or switch CLIs anytime simply by telling AntiGem (e.g., *"Switch Bridger to both Drive and Email replies"* or *"Use OpenCode as my default Bridger CLI"*).

---

### Step 3: Sign In to Google Drive (Important!)

During setup, AntiGem will ask you to connect **Google Drive** so Bridger can create and watch your `AntiGem_Bridge` folder (`inbox/`, `running/`, `outbox/`, `chats/`, and `bridger-setup/`).

* **What to expect:** A Google sign-in link will open in your browser (`rclone config` OAuth). Sign in and tap **Allow** to connect your Drive—this browser sign-in (plus Step 4 below if you enable Gmail) is the only manual browser step; creating folders and mirroring files are handled automatically.
* **Tip — Automate browser steps with a Browser MCP:** If your local CLI has a **Browser MCP** enabled (such as AntiGem's built-in Browser MCP, Playwright MCP, or Chrome DevTools MCP), pasting this repo lets the agent open the `rclone` OAuth URL and walk through the browser clicks automatically, pausing only if Google asks for your password or 2FA.
* **Important — Use the same Google account:** Make sure you sign in with the **exact same Google account** connected to your cloud AI (Gemini, Claude, or ChatGPT).
  * *Why this matters:* If you connect a different Google account and share the `AntiGem_Bridge` folder between two accounts, Google Drive's ownership rules can prevent Bridger from clearing finished tasks out of `inbox/` (causing tasks to run more than once) and can cause notification emails to route to the wrong inbox.

---

### Step 4: Optional — Set Up Gmail & Your Gmail App Password

*Skip this step if you are using the default **Drive-only** reply mode!*

If you want Bridger to **email** you (or wake up email-triggered cloud Gemini sessions) when tasks finish or hit an error, you'll need a **16-character Gmail App Password** (Google blocks regular account passwords for automated sign-ins):

1. Open your **Google Account** settings (`myaccount.google.com`) and go to **Security**.
2. Make sure **2-Step Verification** is turned **On** (required before App Passwords appear).
3. Search for **App passwords** in your Google Account settings.
4. Create a new App Password, name it **Bridger**, and copy the 16-character code.
5. Give AntiGem your **Gmail address**, that **16-character App Password**, and (optionally) a different **recipient email address** if you want notifications delivered to another inbox.

> **Tip — Automate this step with a Browser MCP too:** If you select `email` or `both` (or want automatic error alerts) and your local agent has a **Browser MCP**, it can open `https://myaccount.google.com/apppasswords`, generate the **Bridger** App Password, and save it straight into `~/.antigem_bridge/.env` (`chmod 600`)—only pausing if Google prompts for your password or 2FA.
>
> **Security note:** Your Gmail App Password is stored locally in a private `.env` file on your phone. Never share that file or upload it to GitHub.

---

### Step 5: Start the Bridge & Run a Quick Test

1. Ask AntiGem to start the background bridge watcher for you.
2. If Android asks about **battery optimization** or **background activity**, allow AntiGem to run in the background so Android doesn't pause the bridge when your screen turns off.
3. **Quick test:** Open Gemini (or Claude / ChatGPT connected to the same Google Drive account) and follow [`SETUP_CLOUD.md`](SETUP_CLOUD.md) (or ask it to drop a small test task into your `AntiGem_Bridge/inbox/` folder). Within about 10–30 seconds, your phone will pick it up, run it with your chosen CLI, and reply via Drive, Email, or both.

---

## What Bridger Can Do Once Connected

* **Works with Any Drive-Connected Cloud AI:** Trigger tasks from Gemini, Claude, ChatGPT, or any assistant that can read and write Google Drive files.
* **Drives Any Local Agentic CLI:** Route tasks to **Antigravity (`agy`)**, **Claude Code (`claude`)**, **Codex (`codex`)**, or **OpenCode (`opencode`)**—globally or per task.
* **Dual-Layer Agentic Harness (`# MODE: harness` + `harness-mode`):** Combines fast Cloud-Sandbox iteration (`git bundle` transport) with a local Control Plane offering token-budgeted Repo Maps (`bridger_repo_map.py`), `.bridger/state.json` checklists, hidden git checkpoints & rollback, `git worktree` parallel isolation, deterministic `# VERIFY:` hooks, raw log offloading, and a 3-strike doom-loop breaker.
* **Generalized Cloud Skill Packs (`cloud-skills/`):** Drop-in orchestration skills for single tasks (`bridger-core`), IDE-grade engineering loops (`harness-mode`), parallel fan-out (`spawn-subagents`), two-tier swarms (`spawn-mini-swarm`), and cloud/phone Android builds (`android-dev`).
* **Per-Chat Routing & Live Target Chat Dropdown:** Cloud chats register in `AntiGem_Bridge/chats/<chat_slug>.json`, sync locally, and populate the **Target Chat** selector in the Bridger Mini App UI (`http://127.0.0.1:8788`).
* **Toggleable Replies (`drive` / `email` / `both`) + `ALERT_ON_ERROR=1`:** Start immediately with Drive-only replies, or turn on Gmail notifications and automatic error alerts.
* **Fast Zero-Token Tasks:** Run quick shell commands or direct phone, browser, and notes MCP tools without spending extra AI tokens.
* **Automatic Activity Logging:** Logs background activity to your `Gemini Harness Log` note in AntiGem.

---

## Keeping Bridger Updated

Whenever a new version of Bridger is released:
1. Open **Settings → Custom AntiGem Plugins** in AntiGem.
2. Tap **Update** on **Bridger**—your existing settings and saved `.env` credentials stay intact.

---

## Important Watch-Outs at a Glance

| Watch-out | Why it matters | What to do |
| --- | --- | --- |
| **Different Google accounts** | Sharing `AntiGem_Bridge` between two accounts can cause duplicate runs or misrouted emails. | Sign in to Drive on your phone with the same Google account connected to your cloud AI. |
| **Normal Gmail password fails** | Google rejects regular passwords for automated SMTP sign-in. | Only needed for `email`/`both` modes or `ALERT_ON_ERROR=1`: turn on 2-Step Verification and generate a 16-character **App Password**. |
| **Phone sleeps in the background** | Android may pause background tasks to save battery. | Allow unrestricted background battery usage for AntiGem. |
| **Keeping secrets private** | `.env` and local tokens give access to your email/device. | Never commit `.env` or `csrf_token.txt` to any public repository. |
