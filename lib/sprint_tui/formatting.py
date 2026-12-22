import datetime
import textwrap

from . import taskwarrior as tw


def fmt_points(value):
    return tw.fmt_points(value)


def task_priority_short(task):
    return tw.priority_label(task)[:3]


def task_project(task):
    return task.get("project") or "-"


def task_description(task):
    return (task.get("description") or "").strip()


def human_date(value):
    parsed = tw._parse_end_date(value)
    if parsed is None:
        text = str(value or "").strip()
        return text[:10] if text else "-"
    today = datetime.date.today()
    if parsed == today:
        label = "Today"
    elif parsed == today + datetime.timedelta(days=1):
        label = "Tomorrow"
    elif parsed == today - datetime.timedelta(days=1):
        label = "Yesterday"
    else:
        label = f"{parsed.strftime('%a, %b')} {parsed.day}"
    if parsed.year != today.year:
        label += f", {parsed.year}"
    return label


def clip(text, width):
    if width <= 0:
        return ""
    text = str(text)
    if len(text) <= width:
        return text
    if width == 1:
        return text[:1]
    return text[: width - 1] + "~"


def wrap_lines(text, width):
    if width <= 0:
        return []
    lines = []
    for raw in str(text).splitlines() or [""]:
        if not raw:
            lines.append("")
            continue
        wrapped = textwrap.wrap(
            raw,
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
            replace_whitespace=False,
            drop_whitespace=True,
        )
        lines.extend(wrapped or [""])
    return lines


def task_row(task, width):
    tid = tw.task_id(task)
    pri = task_priority_short(task)
    pts = fmt_points(tw.points(task))
    project = clip(task_project(task), 12)
    desc = task_description(task)
    prefix = f"{tid:>3}  {pri:<3}  {pts:>2}  {project:<12}  "
    return clip(prefix + desc, width)


def task_details(task, width):
    tags = ",".join(task.get("tags") or []) or "-"
    depends = task.get("depends") or "-"
    doc = task.get("doc") or "-"
    due = str(task.get("due", ""))[:16] or "-"
    status = task.get("status") or "-"
    lines = [
        f"ID       : {tw.task_id(task)}",
        f"UUID     : {tw.short_uuid(task)}",
        f"Status   : {status}",
        f"Project  : {task_project(task)}",
        f"Priority : {tw.priority_label(task)}",
        f"Points   : {fmt_points(tw.points(task))}",
        f"Urgency  : {tw.urgency(task):.2f}",
        f"Due      : {due}",
        f"Tags     : {tags}",
        f"Depends  : {depends}",
        f"Doc      : {doc}",
        "Description:",
    ]
    lines.extend(wrap_lines(task_description(task), max(10, width)))
    return lines


def compact_task_line(task, width):
    tid = tw.task_id(task)
    pts = fmt_points(tw.points(task))
    pri = task_priority_short(task)
    project = clip(task_project(task), 12)
    due = str(task.get("due", ""))[:10] or "-"
    prefix = f"{tid:>3}  {pri:<3}  {pts:>2}  {project:<12}  {due:<10}  "
    return clip(prefix + task_description(task), width)


def book_row(task, width):
    fields = tw.book_fields(task)
    title = fields["title"]
    done = fields["done"]
    total = fields["total"]
    pace = fields["pace"]
    next_start = min(total, done + 1) if total else 0
    next_end = min(total, done + pace) if total else 0
    progress = f"{done}/{total}" if total else f"{done}/?"
    pct = f"{int(done * 100 / total):>3}%" if total else "  ?%"
    prefix = f"{progress:>9}  {pct}  {pace:>2}p/d  {next_start}-{next_end:<4}  "
    return clip(prefix + title, width)


def book_details(task, width):
    fields = tw.book_fields(task)
    total = fields["total"]
    done = fields["done"]
    pace = fields["pace"]
    next_start = min(total, done + 1) if total else 0
    next_end = min(total, done + pace) if total else 0
    pct = f"{done * 100 / total:.1f}%" if total else "-"
    lines = [
        f"Title    : {fields['title']}",
        f"Progress : {done}/{total} ({pct})",
        f"Pace     : {pace} pages/day",
        f"Next     : {next_start}-{next_end}",
        "",
        "Description:",
    ]
    lines.extend(wrap_lines(task_description(task), max(10, width)))
    return lines
