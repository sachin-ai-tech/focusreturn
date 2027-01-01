"""Config + cooldown-state file handling (plain JSON, stdlib only)."""
from __future__ import annotations
import json, os, sys
from pathlib import Path
from .core import Config

def default_config_path():
    env = os.environ.get("FOCUSRETURN_CONFIG")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "FocusReturn" / "config.json"
    return Path.home() / ".config" / "focusreturn" / "config.json"

def find_config(explicit=None):
    candidates = [Path(explicit)] if explicit else [default_config_path(), Path("focusreturn.json")]
    for path in candidates:
        if path.is_file():
            return Config.from_dict(json.loads(path.read_text(encoding="utf-8"))), path
        if explicit:
            raise FileNotFoundError(f"config file not found: {explicit}")
    return Config(), None

def state_path(config_path):
    if config_path is not None:
        return config_path.with_name(".focusreturn-state.json")
    return Path.home() / ".focusreturn-state.json"

def read_last_run(path):
    try:
        return float(json.loads(path.read_text(encoding="utf-8"))["last_run"])
    except Exception:
        return None

def write_last_run(path, now):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"last_run": now}), encoding="utf-8")
    except OSError:
        pass
