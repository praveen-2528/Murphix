"""
Murphix Productivity
====================
Long-term memory, to-do list and alarms for the agent.
Data lives in murphix_data/ as JSON - fully local, fully portable.
"""

import os
import json
import re
import threading
import time
from datetime import datetime

DATA_DIR = "murphix_data"
MEMORY_FILE = os.path.join(DATA_DIR, "memory.json")
TODOS_FILE = os.path.join(DATA_DIR, "todos.json")
ALARMS_FILE = os.path.join(DATA_DIR, "alarms.json")

os.makedirs(DATA_DIR, exist_ok=True)


def _load(path, default):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def _save(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Save failed ({path}): {e}")


# ============================================================
# LONG-TERM MEMORY - "remember that my name is Praveen"
# ============================================================

def remember_fact(key, value):
    """Stores a lasting fact about the user ('my name', 'favorite folder'...)."""
    try:
        mem = _load(MEMORY_FILE, {})
        mem[str(key).strip().lower()] = str(value).strip()
        _save(MEMORY_FILE, mem)
        print(f"🧠 Remembered: {key} = {value}")
        return f"Remembered: {key} = {value}"
    except Exception as e:
        return f"Error saving memory: {e}"


def recall_fact(key=None):
    """Recalls a stored fact, or lists everything remembered."""
    try:
        mem = _load(MEMORY_FILE, {})
        if not mem:
            return "I don't have anything in long-term memory yet. Tell me things like 'remember my name is Praveen'."
        if key:
            k = str(key).strip().lower()
            if k in mem:
                return f"{k}: {mem[k]}"
            # fuzzy: key contained in a stored key or vice versa
            for mk, mv in mem.items():
                if k in mk or mk in k:
                    return f"{mk}: {mv}"
            return f"I don't have '{key}' in memory. Ask me to remember it!"
        lines = ["Things I remember:"]
        for mk, mv in mem.items():
            lines.append(f"  - {mk}: {mv}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error reading memory: {e}"


def forget_fact(key):
    """Removes a stored fact."""
    try:
        mem = _load(MEMORY_FILE, {})
        k = str(key).strip().lower()
        if k in mem:
            removed = mem.pop(k)
            _save(MEMORY_FILE, mem)
            return f"Forgot: {k} (was '{removed}')"
        for mk in list(mem.keys()):
            if k in mk or mk in k:
                removed = mem.pop(mk)
                _save(MEMORY_FILE, mem)
                return f"Forgot: {mk} (was '{removed}')"
        return f"I don't have '{key}' in memory."
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# TO-DO LIST
# ============================================================

def create_todo(task, priority="normal"):
    """Adds a task to your to-do list. priority: low | normal | high"""
    try:
        todos = _load(TODOS_FILE, [])
        todos.append({
            "task": str(task).strip(),
            "priority": str(priority).lower(),
            "done": False,
            "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        _save(TODOS_FILE, todos)
        print(f"📌 Todo added: {task}")
        return f"Added to your list ({len(todos)} open): '{task}'"
    except Exception as e:
        return f"Error adding todo: {e}"


def list_todos(show_done=False):
    """Shows your to-do list."""
    try:
        todos = _load(TODOS_FILE, [])
        active = [t for t in todos if not t.get("done")]
        done = [t for t in todos if t.get("done")]
        if not active and not (show_done and done):
            return "Your to-do list is empty. Want to add something?"
        lines = ["Your to-dos:"]
        for i, t in enumerate(active, 1):
            pr = f" [{t['priority']}]" if t.get("priority", "normal") != "normal" else ""
            lines.append(f"  {i}. {t['task']}{pr}")
        if show_done and done:
            lines.append(f"({len(done)} completed)")
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing todos: {e}"


def complete_todo(task):
    """Marks a to-do as done. 'task' can be its number (1 = first) or name."""
    try:
        todos = _load(TODOS_FILE, [])
        active = [t for t in todos if not t.get("done")]
        target = None
        if str(task).strip().isdigit():
            idx = int(str(task).strip()) - 1
            if 0 <= idx < len(active):
                target = active[idx]
        if target is None:
            q = str(task).strip().lower()
            for t in active:
                if q in t["task"].lower():
                    target = t
                    break
        if target is None:
            return f"No open to-do matches '{task}'."
        target["done"] = True
        target["done_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save(TODOS_FILE, todos)
        return f"Completed: '{target['task']}'"
    except Exception as e:
        return f"Error completing todo: {e}"


def clear_completed_todos():
    """Removes all completed to-dos from the list."""
    try:
        todos = _load(TODOS_FILE, [])
        remaining = [t for t in todos if not t.get("done")]
        removed = len(todos) - len(remaining)
        _save(TODOS_FILE, remaining)
        return f"Cleared {removed} completed to-do(s). {len(remaining)} still open."
    except Exception as e:
        return f"Error: {e}"


# ============================================================
# ALARMS
# ============================================================

def _parse_time(time_str):
    """Parses '7:30 AM', '19:30', '7pm' -> (HH, MM) 24h."""
    s = str(time_str).strip().upper().replace(".", "")
    m = re.search(r"(\d{1,2})[:.](\d{2})\s*(AM|PM)?", s) or re.search(r"(\d{1,2})\s*(AM|PM)", s)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2)) if m.lastindex >= 2 and m.group(2).isdigit() else 0
    ap = m.group(m.lastindex) if m.group(m.lastindex) in ("AM", "PM") else None
    if ap == "PM" and hh != 12:
        hh += 12
    if ap == "AM" and hh == 12:
        hh = 0
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    return hh, mm


def set_alarm(time_str, label="Alarm"):
    """Sets an alarm for today/tomorrow at the given time ('7:30 AM', '19:45')."""
    try:
        parsed = _parse_time(time_str)
        if not parsed:
            return f"Couldn't understand the time '{time_str}'. Try '7:30 AM' or '19:45'."
        hh, mm = parsed
        now = datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            from datetime import timedelta
            target += timedelta(days=1)  # tomorrow
        alarms = _load(ALARMS_FILE, [])
        alarm = {"label": str(label), "time": target.isoformat(), "fired": False}
        alarms.append(alarm)
        _save(ALARMS_FILE, alarms)

        delay = (target - now).total_seconds()
        def _fire():
            time.sleep(delay)
            print(f"⏰ ALARM: {label}")
            # mark fired
            als = _load(ALARMS_FILE, [])
            for a in als:
                if a.get("time") == alarm["time"] and a.get("label") == alarm["label"]:
                    a["fired"] = True
            _save(ALARMS_FILE, als)

        threading.Thread(target=_fire, daemon=True).start()
        when = target.strftime("%I:%M %p") + ("" if target.date() == now.date() else " (tomorrow)")
        print(f"⏰ Alarm set: {label} at {when}")
        return f"Alarm set for {when}: '{label}'"
    except Exception as e:
        return f"Error setting alarm: {e}"


def list_alarms():
    """Shows pending alarms."""
    try:
        alarms = [a for a in _load(ALARMS_FILE, []) if not a.get("fired")]
        if not alarms:
            return "No alarms set."
        lines = ["Pending alarms:"]
        for a in alarms:
            t = datetime.fromisoformat(a["time"]).strftime("%I:%M %p %a")
            lines.append(f"  - {t}: {a['label']}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"


def remove_alarm(label):
    """Removes an alarm by label (fuzzy)."""
    try:
        alarms = _load(ALARMS_FILE, [])
        q = str(label).strip().lower()
        kept, removed = [], []
        for a in alarms:
            if q in a.get("label", "").lower() and not a.get("fired"):
                removed.append(a)
            else:
                kept.append(a)
        if not removed:
            return f"No pending alarm matches '{label}'."
        _save(ALARMS_FILE, kept)
        return f"Removed {len(removed)} alarm(s): " + ", ".join(a["label"] for a in removed)
    except Exception as e:
        return f"Error: {e}"
