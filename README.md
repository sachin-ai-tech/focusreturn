# FocusReturn

**When your coding agent finishes, FocusReturn brings your editor back.**

You start Claude Code / Codex, wander off to the browser while it works, and miss the moment it finishes — or stops to ask you something. FocusReturn is a small Windows utility you wire into your agent's "done" hook: it minimizes only the distraction apps you listed and brings your editor window to the front.

- Windows only, Python 3.10+, zero dependencies (Win32 via ctypes)
- One-shot CLI, no daemon. Nothing runs in the background.
- It never closes or kills anything. Minimize and focus only. System windows are hard-protected.
- Distractions are opt-in. Default config minimizes nothing.
- Free and open source (MIT).

## Honest status
Early 0.1.0. Decision logic is unit-tested (27 tests), but not yet verified on a real Windows desktop by the author — try --dry-run and list-windows first and report what you see. Windows may refuse foreground steal; FocusReturn reports when it does.

## Install
pip install git+https://github.com/sachin-ai-tech/focusreturn
focusreturn init
focusreturn doctor
focusreturn list-windows
focusreturn done --agent claude-code --status done --dry-run

Modes: notify-only, focus-editor, focus+minimize-distractions (default). Cooldown default 20s.

## Hook it up
Claude Code (.claude/settings.json): Stop and Notification hooks run: focusreturn done --stdin-hook
Codex (~/.codex/config.toml): notify = ["focusreturn", "done", "--agent", "codex", "--payload"] (written from documented interface, not yet verified live; plain focusreturn done --agent codex --status done also works)

## Commands
focusreturn done [--agent X] [--status Y] [--dry-run]
focusreturn list-windows [--json]
focusreturn doctor
focusreturn init [--force]

## Why
Grumbo (paid, macOS-only) showed the idea is useful. FocusReturn is an independent clean-room Windows take — free, MIT, hook-driven. No shared code or branding.

MIT licence.
