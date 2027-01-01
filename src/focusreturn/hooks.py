"""Parse agent hook payloads (Claude Code hooks, Codex notify) into one Event."""
from __future__ import annotations
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    agent: str = "agent"
    status: str = "done"
    message: str = ""

def _status_from_text(text, default="done"):
    t = text.lower()
    if any(k in t for k in ("permission", "needs your input", "waiting for", "approve", "confirm")):
        return "needs-input"
    if any(k in t for k in ("error", "failed", "failure")):
        return "error"
    if any(k in t for k in ("stalled", "idle", "timeout", "timed out")):
        return "stalled"
    return default

def parse_hook_payload(raw, agent_hint=None, status_hint=None):
    agent = agent_hint or "agent"
    if not raw or not raw.strip():
        return Event(agent=agent, status=status_hint or "done")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return Event(agent=agent, status=status_hint or _status_from_text(raw), message=raw.strip()[:200])
    if not isinstance(data, dict):
        return Event(agent=agent, status=status_hint or "done")
    hook = str(data.get("hook_event_name", ""))
    typ = str(data.get("type", ""))
    message = str(data.get("message", "") or data.get("last-assistant-message", "") or data.get("last_assistant_message", ""))[:200]
    if hook:
        agent = agent_hint or "claude-code"
        if hook == "Notification":
            status = status_hint or _status_from_text(message, default="needs-input")
        elif hook in ("Stop", "SubagentStop"):
            status = status_hint or "done"
        else:
            status = status_hint or _status_from_text(message)
        return Event(agent=agent, status=status, message=message)
    if typ:
        agent = agent_hint or "codex"
        status = status_hint or ("done" if "complete" in typ else _status_from_text(typ + " " + message))
        return Event(agent=agent, status=status, message=message)
    return Event(agent=agent, status=status_hint or _status_from_text(message), message=message)
