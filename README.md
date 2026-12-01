# Bridger — AntiGem Plugin Repository

Official AntiGem plugin repository for **Bridger**, an asynchronous Google Drive & MCP bridge connecting cloud Gemini with local AntiGem agents (`bash`, direct `mcp`, and Jarvis UI `agent` modes).

## Install in AntiGem

1. Open **Settings → Custom AntiGem Plugins → Repositories** in AntiGem.
2. Add this repository:
   ```
   Saleem7x3/bridger
   ```
3. Browse and install **Bridger** (`v1.0.0`).

## Repository Layout

```text
bridger/
├── antigem-plugins.json
├── README.md
└── bridger/
    ├── manifest.json
    ├── icon.svg
    └── skills/
        ├── bridger.md
        └── bridger/
            ├── protocol.md
            ├── setup.md
            ├── setup-gmail.md
            └── scripts/
                ├── antigem_watcher.sh
                ├── jarvis_runner.py
                ├── direct_mcp_runner.py
                ├── gmail_push.py
                ├── gemini_bridge_mcp.py
                ├── ui_activity_logger.py
                └── .env.example
```

## Release Checklist

1. Update files inside `bridger/`.
2. Raise `version` in both `bridger/manifest.json` and `antigem-plugins.json`.
3. Commit and push to `main`.
