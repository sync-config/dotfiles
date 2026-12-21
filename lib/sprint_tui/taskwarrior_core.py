import datetime
import json
import os
import re
import shlex
import subprocess
import uuid as uuidlib
from pathlib import Path

from . import config


def _run_task(*args):
    cmd = [
        "task",
        "rc.confirmation=no",
        "rc.verbose=nothing",
        *[str(arg) for arg in args],
    ]
    return subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


def _clean_message(result):
    lines = []
    for line in (result.stderr or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("TASKRC override"):
            continue
        if stripped.startswith("TASKDATA override"):
            continue
        if stripped.startswith("Configuration override"):
            continue
        lines.append(stripped)
    if not lines:
        for line in (result.stdout or "").splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(stripped)
    return lines[-1] if lines else ""


def task_action(*args):
    result = _run_task(*args)
    if result.returncode != 0:
        return False, _clean_message(result) or "task command failed"
    return True, (result.stdout or "").strip()


def export_tasks(*filters):
    result = _run_task("rc.json.array=on", *filters, "export")
    if result.returncode != 0:
        return []
    raw = (result.stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return data
    return []


def _as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def priority_label(task):
    value = str(task.get("priority", "") or "").strip().lower()
    if value in ("h", "high"):
        return "high"
    if value in ("m", "medium"):
        return "medium"
    if value in ("l", "low"):
        return "low"
    return "none"


def priority_rank(task):
    label = priority_label(task)
    return {"high": 0, "medium": 1, "low": 2}.get(label, 3)


def urgency(task):
    return _as_float(task.get("urgency"), 0.0)


def points(task):
    return _as_float(task.get("points"), 0.0)


def fmt_points(value):
    number = _as_float(value, 0.0)
    if number == int(number):
        return str(int(number))
    return f"{number:g}"


def sum_points(tasks):
    return sum(points(task) for task in tasks)


def sort_urgency(tasks):
    return sorted(tasks, key=urgency, reverse=True)


def sort_priority(tasks):
    return sorted(tasks, key=lambda task: (priority_rank(task), -urgency(task)))


def task_id(task):
    return str(task.get("id", "-"))


def task_uuid(task):
    return str(task.get("uuid", ""))


def short_uuid(task, length=8):
    return task_uuid(task)[:length]


def is_blocked(task):
    depends = task.get("depends")
    return bool(depends)


# --- Sprint queries ---------------------------------------------------------

def active_sprint_tasks():
    tasks = export_tasks("+sprint", "-routine", "status:pending")
    return sort_urgency(tasks)


def committed_points():
    return sum_points(export_tasks("+sprint", "-routine", "status:pending"))


def completed_since_saturday():
    week_start = config.get_saturday_sow()
    tasks = export_tasks(
        "+sprint", "-routine", "status:completed", f"end.after:{week_start}"
    )
    return tasks, week_start


def _parse_end_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in (
        "%Y%m%dT%H%M%SZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y%m%dT%H%M%S",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            parsed = datetime.datetime.strptime(text, fmt)
            if fmt.endswith("Z"):
                parsed = parsed.replace(tzinfo=datetime.timezone.utc).astimezone()
            return parsed.date()
        except ValueError:
            continue
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        return None


def weekly_velocity(weeks=8):
    weeks = max(1, int(weeks))
    current_start = datetime.date.fromisoformat(config.get_saturday_sow()[:10])
    starts = [
        current_start - datetime.timedelta(days=7 * offset)
        for offset in range(weeks - 1, -1, -1)
    ]
    totals = {start: 0.0 for start in starts}
    for task in export_tasks("+sprint", "-routine", "status:completed"):
        ended = _parse_end_date(task.get("end"))
        if ended is None:
            continue
        start = ended - datetime.timedelta(days=(ended.weekday() - 5) % 7)
        if start in totals:
            totals[start] += points(task)
    return [
        {
            "start": start.isoformat(),
            "label": start.strftime("%m/%d"),
            "points": totals[start],
        }
        for start in starts
    ]


def dashboard_data():
    target = config.get_target()
    sprint_tasks = active_sprint_tasks()
    committed = sum_points(sprint_tasks)
    completed, week_start = completed_since_saturday()
    velocity = sum_points(completed)
    if committed > target:
        health = "OVER-COMMITTED"
    elif committed == target:
        health = "BALANCED"
    else:
        health = "UNDER CAPACITY"
    return {
        "target": target,
        "committed": committed,
        "velocity": velocity,
        "health": health,
        "week_start": week_start,
        "tasks": sprint_tasks,
        "completed": completed,
    }
