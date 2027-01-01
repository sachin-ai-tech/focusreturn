import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from focusreturn.cli import main
from focusreturn.core import Config, WindowInfo, normalize_mode, normalize_process, plan_actions, should_run
from focusreturn.hooks import parse_hook_payload

W = lambda hwnd, proc, **kw: WindowInfo(hwnd=hwnd, title=kw.pop("title", proc), process_name=proc, **kw)
CFG = lambda **kw: Config(editor_processes=["Code.exe"], distraction_processes=["chrome.exe", "Discord.exe"], **kw)

def test_config_defaults_distractions_empty_opt_in():
    assert Config().distraction_processes == []
def test_config_normalizes_process_names():
    c = Config(editor_processes=["Code.EXE", "Cursor"])
    assert c.editor_processes == ["code.exe", "cursor.exe"]
def test_config_rejects_unknown_key():
    try:
        Config.from_dict({"bogus": 1}); assert False
    except ValueError as e:
        assert "bogus" in str(e)
def test_normalize_process():
    assert normalize_process("Code") == "code.exe"
    assert normalize_process("chrome.exe") == "chrome.exe"
def test_normalize_mode_aliases():
    assert normalize_mode("full") == "focus+minimize-distractions"
    assert normalize_mode("notify") == "notify-only"
def test_plan_focus_and_minimize():
    wins = [W(1, "Code.exe"), W(2, "chrome.exe", is_foreground=True), W(3, "Discord.exe")]
    plan = plan_actions(wins, CFG())
    assert plan.focus.hwnd == 1
    assert [w.hwnd for w in plan.minimize] == [2, 3]
def test_plan_never_touches_protected():
    wins = [W(1, "Code.exe"), W(2, "consent.exe", title="Windows Security")]
    cfg = Config(editor_processes=["Code.exe"], distraction_processes=["consent.exe"])
    plan = plan_actions(wins, cfg)
    assert plan.minimize == []
def test_plan_editor_foreground_does_nothing():
    wins = [W(1, "Code.exe", is_foreground=True), W(2, "chrome.exe")]
    assert plan_actions(wins, CFG()).is_empty
def test_plan_notify_only():
    wins = [W(1, "Code.exe"), W(2, "chrome.exe")]
    assert plan_actions(wins, CFG(mode="notify-only")).is_empty
def test_plan_no_editor():
    assert plan_actions([W(2, "chrome.exe")], CFG()).is_empty
def test_should_run_cooldown():
    assert should_run(100, None, 20)
    assert not should_run(110, 100, 20)
    assert should_run(121, 100, 20)
def test_hook_claude_stop():
    e = parse_hook_payload(json.dumps({"hook_event_name": "Stop"}))
    assert e.agent == "claude-code" and e.status == "done"
def test_hook_claude_notification_needs_input():
    e = parse_hook_payload(json.dumps({"hook_event_name": "Notification", "message": "needs permission"}))
    assert e.status == "needs-input"
def test_hook_codex_complete():
    e = parse_hook_payload(json.dumps({"type": "agent-turn-complete"}))
    assert e.agent == "codex" and e.status == "done"
def test_hook_empty_and_plain():
    assert parse_hook_payload("").status == "done"
    assert parse_hook_payload("build failed").status == "error"
