import datetime
import os
import re
import shlex
import uuid as uuidlib
from pathlib import Path

from . import config

from .taskwarrior_core import (
    _as_int,
    _clean_message,
    _run_task,
    completed_since_saturday,
    export_tasks,
    fmt_points,
    short_uuid,
    sort_priority,
    sort_urgency,
    sum_points,
    task_action,
    task_uuid,
)
def planning_backlog():
    tasks = export_tasks("-sprint", "-routine", "status:pending")
    return sort_urgency(tasks)


def focus_tasks():
    tasks = export_tasks(
        "status:pending", "-routine", "-scrum", "-BLOCKED"
    )
    return sort_priority(tasks)[:3]


# --- Daily ceremony ---------------------------------------------------------

def daily_data():
    scrum = export_tasks("+scrum", "status:pending", "+READY")
    routines = export_tasks("+routine", "status:pending", "+READY", "-scrum")
    priorities = export_tasks(
        "+sprint", "-routine", "-scrum", "status:pending", "-BLOCKED"
    )
    priorities = sort_priority(priorities)[:5]
    daily_task = None
    daily_candidates = export_tasks(
        "+scrum", 'description~"Sprint Daily"', "status:pending", "+READY"
    )
    if daily_candidates:
        daily_task = daily_candidates[0]
    return {
        "scrum": sort_urgency(scrum),
        "routines": sort_urgency(routines),
        "priorities": priorities,
        "daily_task": daily_task,
    }


def run_daily_scrum():
    candidates = export_tasks(
        "+scrum", 'description~"Sprint Daily"', "status:pending", "+READY"
    )
    if not candidates:
        return None, "No pending Sprint Daily task found."
    task = candidates[0]
    ok, message = task_action(task_uuid(task), "done")
    if not ok:
        return None, message
    config.mark_daily_checked()
    return task, f"Completed Sprint Daily: {task.get('description', '')}"


# --- Review / Retro / Refine ------------------------------------------------

def review_data():
    completed, week_start = completed_since_saturday()
    completed = sorted(completed, key=lambda task: str(task.get("end", "")), reverse=True)
    return {
        "week_start": week_start,
        "velocity": sum_points(completed),
        "count": len(completed),
        "tasks": completed,
    }


def append_retro(good, bad, actions):
    target = config.get_target()
    week_start = config.get_saturday_sow()
    completed, _ = completed_since_saturday()
    velocity = sum_points(completed)
    date_str = datetime.date.today().strftime("%Y-%m-%d")
    block = (
        f"## Sprint Retro: {date_str}\n"
        f"- **Cycle Start:** {week_start}\n"
        f"- **Velocity:** Delivered {fmt_points(velocity)} / {target} target pts\n"
        f"- **Went Well:** {good}\n"
        f"- **Issues:** {bad}\n"
        f"- **Action Plan:** {actions}\n"
        "\n"
    )
    try:
        config.RETRO_FILE.parent.mkdir(parents=True, exist_ok=True)
        with config.RETRO_FILE.open("a", encoding="utf-8") as handle:
            handle.write(block)
    except OSError as exc:
        return False, str(exc)
    return True, str(config.RETRO_FILE)


def unpointed_tasks():
    tasks = export_tasks("status:pending", 'points:""')
    return sort_urgency(tasks)


def pending_tasks():
    return sort_urgency(export_tasks("status:pending"))


# --- Task actions -----------------------------------------------------------

def complete_task(task):
    return task_action(task_uuid(task), "done")


def annotate_task(task, text):
    annotation = (text or "").strip()
    if not annotation:
        return False, "Annotation reason is required."
    return task_action(task_uuid(task), "annotate", annotation)


def delete_task(task):
    return task_action(task_uuid(task), "delete")


def add_to_sprint(task):
    return task_action(task_uuid(task), "modify", "+sprint")


def remove_from_sprint(task):
    return task_action(task_uuid(task), "modify", "-sprint")


def defer_task(task):
    return task_action(task_uuid(task), "modify", "wait:tomorrow", "due:tomorrow")


def set_points(task, value):
    return task_action(task_uuid(task), "modify", f"points:{value}")


def set_depends(task, parent):
    return task_action(task_uuid(task), "modify", f"depends:{parent}")


def set_priority(task, value):
    return task_action(task_uuid(task), "modify", f"priority:{value}")


# --- Books ------------------------------------------------------------------

BOOK_TAG = "sprint_book"


def books():
    tasks = export_tasks(f"+{BOOK_TAG}", "status:pending")
    return sort_urgency(tasks)


def book_fields(task):
    title = task.get("sbook_title") or task.get("description", "")
    done = _as_int(task.get("sbook_done"), 0)
    total = _as_int(task.get("sbook_total"), 0)
    pace = _as_int(task.get("sbook_pace"), 0)
    return {
        "title": title,
        "done": done,
        "total": total,
        "pace": pace,
    }


def add_book(title, total_pages):
    title = (title or "").strip()
    if not title:
        return False, "Book title is required."
    try:
        total = int(total_pages)
    except (TypeError, ValueError):
        return False, "Total pages must be a number."
    if total <= 0:
        return False, "Total pages must be greater than zero."
    pace = (total + 29) // 30
    key = uuidlib.uuid4().hex
    result = _run_task(
        "add",
        f"Reading: {title}",
        "project:Health",
        "+routine",
        "+sprint",
        f"+{BOOK_TAG}",
        f"sbook_title:{title}",
        f"sbook_key:{key}",
        f"sbook_total:{total}",
        "sbook_done:0",
        f"sbook_pace:{pace}",
        "due:today",
    )
    if result.returncode != 0:
        return False, _clean_message(result) or "Failed to add book."
    return True, f"Started '{title}'. Pace: {pace} pages/day."


def update_book_progress(task, done):
    fields = book_fields(task)
    try:
        done_value = int(done)
    except (TypeError, ValueError):
        return False, "Progress must be a number."
    if done_value < 0:
        return False, "Progress cannot be negative."
    if fields["total"] and done_value > fields["total"]:
        return False, f"Progress cannot exceed total pages ({fields['total']})."
    result = task_action(task_uuid(task), "modify", f"sbook_done:{done_value}")
    if not result[0]:
        return result
    return True, f"Updated '{fields['title']}' progress to {done_value}/{fields['total']}."


# --- Documents --------------------------------------------------------------

def doc_dir():
    return config.DOCS_DIR


def _safe_filename(value):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", value or "General")


def doc_path(task):
    existing = (task.get("doc") or "").strip()
    if existing:
        return Path(existing).expanduser()
    project = task.get("project") or "General"
    filename = f"{short_uuid(task)}-{_safe_filename(project)}.md"
    return doc_dir() / filename


def ensure_doc(task):
    path = doc_path(task)
    created = False
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        description = task.get("description", "")
        project = task.get("project") or "General"
        task_uuid_value = task_uuid(task)
        created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        template = (
            f"# Task: {description}\n"
            "\n"
            f"- **Project:** {project}\n"
            f"- **UUID:** `{task_uuid_value}`\n"
            f"- **Created at:** {created_at}\n"
            "\n"
            "---\n"
            "\n"
            "## Objective & Description\n"
            f"- {description}\n"
            "\n"
            "## Acceptance Criteria (Definition of Done)\n"
            "- [ ] Criteria 1:\n"
            "- [ ] Criteria 2:\n"
            "\n"
            "## Implementation Notes & Logs\n"
            "\n"
            "\n"
            "## References & Links\n"
            "\n"
        )
        try:
            path.write_text(template, encoding="utf-8")
            created = True
        except OSError as exc:
            return None, False, str(exc)
    if created or not task.get("doc"):
        task_action(task_uuid(task), "modify", f"doc:{path}")
    return path, created, None


def read_doc_lines(path, max_lines=400):
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return lines[:max_lines]


def editor_command(path):
    editor = (os.environ.get("EDITOR") or "nvim").strip()
    parts = shlex.split(editor) or ["nvim"]
    return parts + [str(path)]
