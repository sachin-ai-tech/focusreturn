"""Pure decision logic for FocusReturn. No OS calls here."""
from __future__ import annotations
from dataclasses import dataclass, field

MODES = ("notify-only", "focus-editor", "focus+minimize-distractions")
MODE_ALIASES = {"notify": "notify-only", "focus": "focus-editor", "focus+minimize": "focus+minimize-distractions", "full": "focus+minimize-distractions"}
STATUSES = ("done", "needs-input", "stalled", "error")
PROTECTED_PROCESSES = frozenset({"consent.exe", "credentialuibroker.exe", "logonui.exe", "lockapp.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe", "searchhost.exe", "textinputhost.exe", "dwm.exe", "csrss.exe", "winlogon.exe", "wininit.exe", "lsass.exe", "smss.exe", "fontdrvhost.exe", "ctfmon.exe"})
PROTECTED_TITLE_HINTS = ("windows security", "credential", "sign-in options", "lock screen")

def normalize_process(name):
    base = str(name).strip().replace("/", chr(92)).rsplit(chr(92), 1)[-1].lower()
    if base and not base.endswith(".exe"):
        base += ".exe"
    return base

def normalize_mode(mode):
    m = str(mode).strip().lower()
    m = MODE_ALIASES.get(m, m)
    if m not in MODES:
        raise ValueError(f"unknown mode {mode!r}; expected one of {', '.join(MODES)}")
    return m

@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str = ""
    process_name: str = ""
    pid: int = 0
    visible: bool = True
    minimized: bool = False
    is_foreground: bool = False
    class_name: str = ""
    @property
    def process(self):
        return normalize_process(self.process_name)
    @classmethod
    def from_dict(cls, d):
        return cls(hwnd=int(d.get("hwnd", 0)), title=str(d.get("title", "")), process_name=str(d.get("process_name", d.get("process", ""))), pid=int(d.get("pid", 0)), visible=bool(d.get("visible", True)), minimized=bool(d.get("minimized", False)), is_foreground=bool(d.get("is_foreground", d.get("foreground", False))), class_name=str(d.get("class_name", "")))
    def label(self):
        return f"{self.process_name or '?'}: {self.title or '(untitled)'} [hwnd={self.hwnd}]"

@dataclass
class Config:
    editor_processes: list = field(default_factory=lambda: ["Code.exe", "Cursor.exe", "Windsurf.exe", "WindowsTerminal.exe", "idea64.exe", "pycharm64.exe", "webstorm64.exe", "devenv.exe"])
    distraction_processes: list = field(default_factory=list)
    mode: str = "focus+minimize-distractions"
    cooldown_seconds: float = 20.0
    only_when_editor_not_foreground: bool = True
    protected_processes: list = field(default_factory=list)
    def __post_init__(self):
        self.mode = normalize_mode(self.mode)
        self.editor_processes = [normalize_process(p) for p in self.editor_processes]
        self.distraction_processes = [normalize_process(p) for p in self.distraction_processes]
        self.protected_processes = [normalize_process(p) for p in self.protected_processes]
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be >= 0")
    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict):
            raise ValueError("config must be a JSON object")
        known = {"editor_processes", "distraction_processes", "mode", "cooldown_seconds", "only_when_editor_not_foreground", "protected_processes"}
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"unknown config key(s): {', '.join(sorted(unknown))}")
        for key in ("editor_processes", "distraction_processes", "protected_processes"):
            if key in d and (not isinstance(d[key], list) or not all(isinstance(x, str) for x in d[key])):
                raise ValueError(f"{key} must be a list of process-name strings")
        return cls(**d)
    def to_dict(self):
        return {"editor_processes": list(self.editor_processes), "distraction_processes": list(self.distraction_processes), "mode": self.mode, "cooldown_seconds": self.cooldown_seconds, "only_when_editor_not_foreground": self.only_when_editor_not_foreground, "protected_processes": list(self.protected_processes)}

@dataclass
class Plan:
    focus: object = None
    minimize: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    @property
    def is_empty(self):
        return self.focus is None and not self.minimize

def is_protected(win, config):
    if win.process in PROTECTED_PROCESSES or win.process in config.protected_processes:
        return True
    title = win.title.lower()
    return any(hint in title for hint in PROTECTED_TITLE_HINTS)

def plan_actions(windows, config, status="done"):
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}; expected one of {', '.join(STATUSES)}")
    plan = Plan()
    if config.mode == "notify-only":
        plan.notes.append("mode=notify-only: no window changes")
        return plan
    editors = [w for w in windows if w.process in config.editor_processes and w.visible]
    editor = next((w for w in editors if not w.minimized), None) or (editors[0] if editors else None)
    if editor is None:
        plan.notes.append("no editor window found; nothing to focus")
        return plan
    if config.only_when_editor_not_foreground and editor.is_foreground:
        plan.notes.append("editor already in foreground; leaving windows alone")
        return plan
    plan.focus = editor
    if config.mode == "focus+minimize-distractions":
        for win in windows:
            if win.hwnd == editor.hwnd or win.process in config.editor_processes:
                continue
            if win.process not in config.distraction_processes:
                continue
            if not win.visible or win.minimized:
                continue
            if is_protected(win, config):
                plan.notes.append(f"protected, not minimizing: {win.label()}")
                continue
            plan.minimize.append(win)
    return plan

def should_run(now, last_run, cooldown_seconds):
    if last_run is None or cooldown_seconds <= 0:
        return True
    return (now - last_run) >= cooldown_seconds
