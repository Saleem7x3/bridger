# Bridger — Turn Any Cloud Chatbot into a Local Autonomous Agent (Like Hermes / OpenClaw)

**You type a prompt in Gemini, Claude, or ChatGPT—and your phone actually does the work.**

**Bridger** connects any Drive-connected cloud AI chatbot (**Gemini, Claude, ChatGPT**, etc.) with local agentic CLIs (**Antigravity, Claude Code, Codex, OpenCode, AntiGem**) and your phone's built-in tools. **No VPS, no port forwarding, no webhooks—just Google Drive.**

You do **not** need to memorize terminal commands or manually run `pip install` steps—AntiGem can install and configure almost everything for you.

---

## Step-by-Step Setup Guide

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

### Step 2: Ask AntiGem to Set It Up for You

Instead of typing setup commands yourself, let AntiGem's built-in agent do the heavy lifting:

1. Open a new chat in AntiGem.
2. Select the Bridger skill by typing `/plu:bridger:bridger` (or simply paste `https://github.com/Saleem7x3/bridger` into the chat).
3. Send a message like:
   > *"Please set up the Bridger plugin for me step by step, install anything that's missing, and pause whenever you need me to sign in or approve something."*

AntiGem will guide you through the setup, ask for your permission before installing any needed packages, and configure the background bridge and MCP connection automatically.

---

### Step 3: Sign In to Google Drive (Important!)

During setup, AntiGem will ask you to connect **Google Drive** so Bridger can create and watch your `AntiGem_Bridge` folder (`inbox/`, `running/`, and `outbox/`).

* **What to expect:** A Google sign-in link will open in your browser. Sign in and tap **Allow** to connect your Drive.
* **Important — Use the same Google account:** Make sure you sign in with the **exact same Google account** connected to your cloud AI (Gemini, Claude, or ChatGPT).
  * *Why this matters:* If you connect a different Google account and share the `AntiGem_Bridge` folder between two accounts, Google Drive's ownership rules can prevent Bridger from clearing finished tasks out of `inbox/` (causing tasks to run more than once) and can cause notification emails to route to the wrong inbox.

---

### Step 4: Set Up Gmail & Your Gmail App Password (Important!)

Bridger uses Gmail to notify you (and wake up your cloud AI sessions) the moment a task finishes or runs into an error.

Because Google blocks normal account passwords for third-party sign-ins, you'll need a **16-character Gmail App Password**:

1. Open your **Google Account** settings (`myaccount.google.com`) and go to **Security**.
2. Make sure **2-Step Verification** is turned **On** (Google requires this before App Passwords become available).
3. Search for **App passwords** in your Google Account settings.
4. Create a new App Password, give it a clear name like **Bridger**, and copy the 16-character password Google shows you.
5. When AntiGem asks for your Gmail details during setup, provide:
   * Your **Gmail address**
   * That **16-character App Password** (not your normal Gmail login password)
   * The **recipient email address** where you want bridge notifications delivered (normally the same Gmail address connected to your cloud AI)

> **Security note:** Your Gmail App Password is stored locally in a private `.env` file on your phone. Never share that file or upload it to GitHub.

---

### Step 5: Start the Bridge & Run a Quick Test

1. Ask AntiGem to start the background bridge watcher for you.
2. If Android asks about **battery optimization** or **background activity**, allow AntiGem to run in the background so Android doesn't pause the bridge when your screen turns off.
3. **Quick test:** Open Gemini (or Claude / ChatGPT connected to the same Google Drive account) and ask it to drop a small test task into your `AntiGem_Bridge/inbox/` folder. Within about 10–30 seconds, your phone will pick it up, run it, place the result in `AntiGem_Bridge/outbox/`, and send a notification email if Gmail is enabled.

---

## What Bridger Can Do Once Connected

* **Works with Any Drive-Connected Cloud AI:** Trigger tasks from Gemini, Claude, ChatGPT, or any assistant that can read and write Google Drive files.
* **Drives Local Agentic CLIs:** Route tasks to Antigravity (`agy`), Claude Code, Codex, or OpenCode right inside AntiGem—including project-scoped workspaces.
* **Fast Zero-Token Tasks:** Run quick shell commands or direct phone, browser, and notes MCP tools without spending extra AI tokens.
* **Automatic Activity & Alerts:** Logs background activity to your `Gemini Harness Log` note in AntiGem and emails you immediately on completion or errors.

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
| **Normal Gmail password fails** | Google rejects regular passwords for automated SMTP sign-in. | Turn on 2-Step Verification and generate a 16-character **App Password**. |
| **Phone sleeps in the background** | Android may pause background tasks to save battery. | Allow unrestricted background battery usage for AntiGem. |
| **Keeping secrets private** | `.env` and local tokens give access to your email/device. | Never commit `.env` or `csrf_token.txt` to any public repository. |
