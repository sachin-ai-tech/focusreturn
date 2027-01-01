"""FocusReturn CLI: one-shot, no daemon."""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
from . import __version__
from .config import default_config_path, find_config, read_last_run, state_path, write_last_run
from .core import STATUSES, Config, WindowInfo, normalize_mode, plan_actions, should_run
from .hooks import parse_hook_payload
from .windows import WindowsOnlyError, focus_window, is_windows, list_windows, minimize_window, notify_beep

def _load_windows(args):
    if getattr(args, "windows_json", None):
        data = json.loads(Path(args.windows_json).read_text(encoding="utf-8"))
        return [WindowInfo.from_dict(d) for d in data]
    return list_windows()

def cmd_done(args):
    raw = sys.stdin.read() if args.stdin_hook else (args.payload or None)
    event = parse_hook_payload(raw, agent_hint=args.agent, status_hint=args.status)
    try:
        config, config_path = find_config(args.config)
    except (OSError, ValueError) as exc:
        print(f"focusreturn: config error: {exc}", file=sys.stderr)
        return 2
    if args.mode:
        config.mode = normalize_mode(args.mode)
    now = time.time()
    spath = state_path(config_path)
    if not args.dry_run and not should_run(now, read_last_run(spath), config.cooldown_seconds):
        print(f"focusreturn: cooldown active ({config.cooldown_seconds:g}s), skipping")
        return 0
    label = {"done": "finished", "needs-input": "needs your input", "stalled": "looks stalled", "error": "hit an error"}[event.status]
    print(f"focusreturn: {event.agent} {label}" + (f" - {event.message}" if event.message else ""))
    if config.mode == "notify-only":
        if not args.dry_run:
            notify_beep()
            write_last_run(spath, now)
        print("  mode=notify-only: no windows changed")
        return 0
    try:
        windows = _load_windows(args)
    except WindowsOnlyError:
        print("  window control needs Windows; only --dry-run with --windows-json can simulate here", file=sys.stderr)
        return 3
    except (OSError, ValueError) as exc:
        print(f"focusreturn: could not read windows: {exc}", file=sys.stderr)
        return 2
    plan = plan_actions(windows, config, status=event.status)
    for note in plan.notes:
        print(f"  note: {note}")
    if plan.is_empty:
        print("  nothing to do")
        return 0
    verb = "would minimize" if args.dry_run else "minimizing"
    for win in plan.minimize:
        ok = True if args.dry_run else minimize_window(win.hwnd)
        print(f"  {verb}: {win.label()}" + ("" if ok else " (failed)"))
    if plan.focus is not None:
        if args.dry_run:
            print(f"  would focus: {plan.focus.label()}")
        else:
            ok = focus_window(plan.focus)
            print(f"  focus: {plan.focus.label()}" + ("" if ok else " (Windows refused foreground change; window was still raised)"))
    if not args.dry_run:
        write_last_run(spath, now)
    return 0

def cmd_list_windows(args):
    try:
        windows = _load_windows(args)
    except WindowsOnlyError:
        print("list-windows needs Windows (or --windows-json to simulate)", file=sys.stderr)
        return 3
    if args.json:
        print(json.dumps([vars(w) for w in windows], indent=2))
    else:
        for w in windows:
            flags = ("F" if w.is_foreground else "-") + ("M" if w.minimized else "-")
            print(f"[{flags}] {w.label()}")
        if not windows:
            print("(no titled windows found)")
    return 0

def cmd_doctor(args):
    print(f"focusreturn {__version__}")
    print(f"platform: {sys.platform} ({'Windows' if is_windows() else 'not Windows'})")
    print(f"python: {sys.version.split()[0]}")
    try:
        config, path = find_config(args.config)
        print(f"config: {path or 'built-in defaults (no file found)'}")
        print(f"  mode={config.mode} cooldown={config.cooldown_seconds:g}s")
        print(f"  editors: {', '.join(config.editor_processes) or '(none)'}")
        print(f"  distractions (opt-in): {', '.join(config.distraction_processes) or '(none set)'}")
    except (OSError, ValueError) as exc:
        print(f"config: ERROR {exc}")
        return 2
    if is_windows():
        try:
            print(f"visible titled windows: {len(list_windows())}")
        except Exception as exc:
            print(f"window enumeration: ERROR {exc}")
            return 3
    print("doctor: ok")
    return 0

def cmd_init(args):
    path = Path(args.config) if args.config else default_config_path()
    if path.exists() and not args.force:
        print(f"config already exists: {path} (use --force to overwrite)")
        return 1
    example = Config(distraction_processes=["chrome.exe", "Discord.exe", "Spotify.exe"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(example.to_dict(), indent=2) + chr(10), encoding="utf-8")
    print(f"wrote {path}")
    print("Edit distraction_processes to YOUR list - only those apps are ever minimized.")
    return 0

def build_parser():
    p = argparse.ArgumentParser(prog="focusreturn", description="When your coding agent finishes, bring your editor back.")
    p.add_argument("--version", action="version", version=f"focusreturn {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("done", help="agent finished/stalled: run the return-to-editor plan")
    d.add_argument("--agent")
    d.add_argument("--status", choices=STATUSES)
    d.add_argument("--mode")
    d.add_argument("--config")
    d.add_argument("--dry-run", action="store_true")
    d.add_argument("--stdin-hook", action="store_true")
    d.add_argument("--payload")
    d.add_argument("--windows-json")
    d.set_defaults(func=cmd_done)
    lw = sub.add_parser("list-windows", help="show visible windows and their process names")
    lw.add_argument("--json", action="store_true")
    lw.add_argument("--windows-json")
    lw.set_defaults(func=cmd_list_windows)
    doc = sub.add_parser("doctor", help="check platform, config and window access")
    doc.add_argument("--config")
    doc.set_defaults(func=cmd_doctor)
    ini = sub.add_parser("init", help="write a starter config you can edit")
    ini.add_argument("--config")
    ini.add_argument("--force", action="store_true")
    ini.set_defaults(func=cmd_init)
    return p

def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    raise SystemExit(main())
