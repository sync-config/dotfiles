from . import config
from . import taskwarrior as tw
from .dialogs import InputDialog, MenuDialog
from .formatting import clip, task_description


def set_target_dialog(app, view):
    def _validate(text):
        try:
            value = int(text)
        except ValueError:
            return "Enter a whole number."
        if value <= 0:
            return "Target must be greater than zero."
        return None

    value = InputDialog(
        app,
        "Set Weekly Capacity Target",
        "Target story points for the week",
        initial=str(config.get_target()),
        validator=_validate,
        hint="Enter: Save | Esc: Cancel",
    ).run()
    if value is None:
        return False
    try:
        config.set_target(int(value))
    except OSError as exc:
        app.set_status(str(exc), error=True)
        return False
    view.refresh()
    app.set_status(f"Capacity target set to {value} pts.")
    return True


def set_target_value(app, view, value, message=None):
    target = max(1, int(round(float(value))))
    try:
        config.set_target(target)
    except (OSError, ValueError) as exc:
        app.set_status(str(exc), error=True)
        return False
    view.refresh()
    app.set_status(message or f"Capacity target set to {target} pts.")
    return True


def _after_action(app, view, ok, message, success_text):
    if ok:
        view.refresh()
        app.set_status(success_text)
    else:
        app.set_status(message or "Action failed.", error=True)
    return ok


def complete_task(app, view, task):
    desc = task_description(task)
    ok, message = tw.complete_task(task)
    return _after_action(app, view, ok, message, f"Completed: {desc}")


def add_to_sprint(app, view, task):
    desc = task_description(task)
    ok, message = tw.add_to_sprint(task)
    return _after_action(app, view, ok, message, f"Added to sprint: {desc}")


def remove_from_sprint(app, view, task):
    desc = task_description(task)
    ok, message = tw.remove_from_sprint(task)
    return _after_action(app, view, ok, message, f"Removed from sprint: {desc}")


def defer_task(app, view, task):
    desc = task_description(task)
    ok, message = tw.defer_task(task)
    return _after_action(app, view, ok, message, f"Deferred to tomorrow: {desc}")


def annotate_and_delete_task(app, view, task):
    desc = task_description(task)
    task_id = tw.task_id(task)
    reason = InputDialog(
        app,
        "Annotate & Delete Task",
        f"Reason for #{task_id}: {clip(desc, 44)}",
        validator=lambda text: None if text.strip() else "Enter a reason.",
        hint="Enter: Save reason & delete | Esc: Cancel",
    ).run()
    if reason is None:
        return False
    ok, message = tw.annotate_task(task, reason)
    if not ok:
        app.set_status(message or "Could not add annotation.", error=True)
        return False
    ok, message = tw.delete_task(task)
    if not ok:
        view.refresh()
        detail = message or "unknown error"
        app.set_status(f"Annotation saved, but delete failed: {detail}", error=True)
        return False
    view.refresh()
    app.set_status(f"Annotated and deleted: #{task_id} {desc}")
    return True


def set_priority_dialog(app, view, task):
    options = [
        ("High", "H"),
        ("Medium", "M"),
        ("Low", "L"),
        ("Cancel", None),
    ]
    value = MenuDialog(
        app,
        "Set Priority",
        options,
        subtitle=f"Task #{tw.task_id(task)}: {clip(task_description(task), 44)}",
    ).run()
    if value is None:
        return False
    ok, message = tw.set_priority(task, value)
    return _after_action(
        app,
        view,
        ok,
        message,
        f"Priority set to {value} for #{tw.task_id(task)}",
    )


def set_points_dialog(app, view, task, allow_quick=True):
    initial = ""
    if allow_quick:
        options = [
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
            ("5", "5"),
            ("Other...", "__custom__"),
            ("Cancel", None),
        ]
        value = MenuDialog(
            app,
            "Set Points",
            options,
            subtitle=f"Task #{tw.task_id(task)}: {clip(task_description(task), 44)}",
        ).run()
        if value is None:
            return False
        if value == "__custom__":
            initial = ""
        else:
            ok, message = tw.set_points(task, value)
            return _after_action(
                app,
                view,
                ok,
                message,
                f"Set {value} points for #{tw.task_id(task)}",
            )

    def _validate(text):
        try:
            number = float(text)
        except ValueError:
            return "Enter a number."
        if number < 0:
            return "Points cannot be negative."
        return None

    text = InputDialog(
        app,
        "Set Points",
        f"Points for #{tw.task_id(task)}: {clip(task_description(task), 40)}",
        initial=str(tw.fmt_points(tw.points(task)) if task.get("points") is not None else initial),
        validator=_validate,
        hint="Enter: Save | Esc: Cancel",
    ).run()
    if text is None:
        return False
    ok, message = tw.set_points(task, text)
    return _after_action(
        app,
        view,
        ok,
        message,
        f"Set {text} points for #{tw.task_id(task)}",
    )


def set_depends_dialog(app, view, task, pending_tasks):
    options = []
    for candidate in pending_tasks:
        if tw.task_uuid(candidate) == tw.task_uuid(task):
            continue
        label = (
            f"#{tw.task_id(candidate)} "
            f"[{tw.priority_label(candidate)}] {task_description(candidate)}"
        )
        options.append((clip(label, 70), tw.task_uuid(candidate)))
    options.append(("Enter ID or UUID manually...", "__manual__"))
    options.append(("Cancel", None))
    value = MenuDialog(
        app,
        "Set Depends",
        options,
        subtitle=f"Choose parent for #{tw.task_id(task)}: {clip(task_description(task), 36)}",
    ).run()
    if value is None:
        return False
    if value == "__manual__":
        value = InputDialog(
            app,
            "Set Depends",
            "Parent task ID or UUID",
            validator=lambda text: None if text.strip() else "Enter an ID or UUID.",
        ).run()
        if not value:
            return False
    ok, message = tw.set_depends(task, value)
    return _after_action(
        app,
        view,
        ok,
        message,
        f"Depends updated for #{tw.task_id(task)}",
    )


def open_doc(app, view, task):
    path, created, error = tw.ensure_doc(task)
    if error or path is None:
        app.set_status(error or "Could not create document.", error=True)
        return None
    action = "Created" if created else "Opened"
    app.set_status(f"{action}: {path}")
    cmd = tw.editor_command(path)
    code = app.run_external(cmd)
    if code == 127:
        app.set_status(f"Editor not found: {cmd[0]}", error=True)
    elif code != 0:
        app.set_status(f"Editor exited with code {code} for {path.name}", error=True)
    else:
        app.set_status(f"Document saved: {path}")
    view.refresh()
    return path


def open_task_actions(app, view, task):
    pending = task.get("status", "pending") == "pending"
    options = []
    if pending:
        options.extend(
            [
                ("Complete task", "complete"),
                ("Open / create document", "doc"),
                ("Defer to tomorrow", "defer"),
                ("Annotate reason & delete", "annotate_delete"),
                ("Set points...", "points"),
                ("Set priority...", "priority"),
            ]
        )
        if "sprint" in (task.get("tags") or []):
            options.append(("Remove from sprint", "unsprint"))
        options.append(("Add to sprint", "sprint"))
    else:
        options.append(("Open / create document", "doc"))
    options.append(("Cancel", None))
    subtitle = (
        f"#{tw.task_id(task)} [{tw.priority_label(task)}] "
        f"{clip(task_description(task), 52)}"
    )
    choice = MenuDialog(app, "Task Actions", options, subtitle=subtitle).run()
    if choice is None:
        return False
    if choice == "complete":
        return complete_task(app, view, task)
    if choice == "doc":
        open_doc(app, view, task)
        return True
    if choice == "defer":
        return defer_task(app, view, task)
    if choice == "annotate_delete":
        return annotate_and_delete_task(app, view, task)
    if choice == "points":
        return set_points_dialog(app, view, task)
    if choice == "priority":
        return set_priority_dialog(app, view, task)
    if choice == "sprint":
        return add_to_sprint(app, view, task)
    if choice == "unsprint":
        return remove_from_sprint(app, view, task)
    return False
