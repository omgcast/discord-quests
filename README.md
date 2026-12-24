## Disclaimer
Educational / manual-use project only. User manually selects the game, presses START, and closes it. Use at your own risk.

Manual process stub for Discord Quests.  
**Not an auto-solver, not an API bypass, no token grabbing, no automation.** Everything is started and stopped manually by the user.

![Preview](assets/preview.png)

# Discord Quest Completer

A Python (`tkinter`) GUI utility for emulating game launches from Discord's detectable catalog during quests. It copies itself into a temporary folder or `steamapps`, launches a stub window with the target executable path/title, and cleans up created artifacts on stop.

## Features

- **Discord game database**: fetches `https://discord.com/api/v9/applications/detectable`, caches it in `games_db.json` (v2) with executable paths and `steam_app_id`, and supports manual refresh (`↻`).
- **Search & executable selection**: instant title filtering, executable path dropdown (`executables`), and active `PID` display.
- **Steam Mode**:
  - uses `steam_app_id` from the database or looks it up via the Steam Store API;
  - locates an installed Steam client (registry / standard paths) or creates a local `%LOCALAPPDATA%\Steam` (updating `SteamPath` in `HKCU\Software\Valve\Steam` on Windows);
  - writes `appmanifest_<appid>.acf` and places the stub under `steamapps/common/...`.
- **Direct mode**: runs the stub from `%TEMP%\discord_quest_stub`.
- **FUN mode**: collapsible panel with animation, switch counter, and automatic random game rotation at a configurable interval (skips slow Steam AppID lookups if missing from the DB).
- **Auto-cleanup**: terminates the process on `STOP` and window close (`taskkill /f /pid ... /t` on Windows, or `terminate`/`kill`) and removes stubs, manifests, and empty directories created by the app.
- **Languages**: toggle `EN` / `RU` in the top bar.

## Usage

```bash
python main.py
```

[**Release**]( https://github.com/omgcast/discord-quests/releases)
