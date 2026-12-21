from .. import actions
from .. import taskwarrior as tw
from ..formatting import fmt_points, task_details, task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class SprintTasksView(View):
    key = "tasks"
    title = "Sprint Tasks"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList(
            "No active sprint tasks. Open Planning to add backlog tasks."
        )
        self.data = {}

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.data = tw.dashboard_data()
        self.list.set_items(self.data["tasks"], preserve_uuid=previous_uuid)

    def _selected(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No task selected.", error=True)
            return None
        return task

    def complete_selected(self):
        task = self._selected()
        if task:
            actions.complete_task(self.app, self, task)

    def doc_selected(self):
        task = self._selected()
        if task:
            actions.open_doc(self.app, self, task)

    def defer_selected(self):
        task = self._selected()
        if task:
            actions.defer_task(self.app, self, task)

    def remove_selected(self):
        task = self._selected()
        if task:
            actions.remove_from_sprint(self.app, self, task)

    def action_menu(self):
        task = self._selected()
        if task:
            actions.open_task_actions(self.app, self, task)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Refreshed sprint tasks.")

    def draw(self, ui, rect):
        target = self.data.get("target", 0)
        committed = self.data.get("committed", 0)
        velocity = self.data.get("velocity", 0)
        health = self.data.get("health", "")
        tasks = self.data.get("tasks", [])

        summary_rect = Rect(rect.x, rect.y, rect.w, 3)
        ui.box(summary_rect, "Sprint Overview", active=False)
        summary = (
            f"Target: {target} pts | Committed: {fmt_points(committed)} pts | "
            f"Velocity (Sat+): {fmt_points(velocity)} pts | Health: {health}"
        )
        ui.put(rect.x + 2, rect.y + 1, summary, ui.attr_accent, rect.w - 4)

        main_y = rect.y + 3
        main_h = max(4, rect.h - 3)
        left_w = max(34, int(rect.w * 0.52))
        if left_w > rect.w - 24:
            left_w = max(24, rect.w // 2)
        right_w = max(1, rect.w - left_w)
        list_rect = Rect(rect.x, main_y, left_w, main_h)
        detail_rect = Rect(rect.x + left_w, main_y, right_w, main_h)

        header = None
        if list_rect.w >= 48:
            header = " ID  Pri Pts Project       Description"
        self.list.draw(
            ui,
            list_rect,
            f"Active Sprint Tasks ({len(tasks)})",
            lambda task, selected, width: task_row(task, width),
            self.app,
            on_activate=lambda _task: self.action_menu(),
            header=header,
            active=True,
        )

        ui.box(detail_rect, "Task Details", active=False)
        inner = detail_rect.inner(1)
        task = self.list.selected_item()
        buttons_top = detail_rect.bottom - 4
        if task:
            details = task_details(task, inner.w)
            available = max(0, buttons_top - inner.y)
            for idx, line in enumerate(details[:available]):
                ui.put(inner.x, inner.y + idx, line, 0, inner.w)
        else:
            ui.put(
                inner.x,
                inner.y,
                "Select an active sprint task.",
                ui.attr_muted,
                inner.w,
            )
        buttons = [
            ("Complete", self.complete_selected, "c"),
            ("Doc", self.doc_selected, "d"),
            ("Defer", self.defer_selected, "t"),
            ("Remove", self.remove_selected, "x"),
            ("Actions", self.action_menu, "a/Enter"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(inner.x, buttons_top, inner.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("c", "C"):
            self.complete_selected()
            return True
        if key in ("d", "D"):
            self.doc_selected()
            return True
        if key in ("t", "T"):
            self.defer_selected()
            return True
        if key in ("x", "X"):
            self.remove_selected()
            return True
        if key in ("a", "A", "\n", "\r"):
            self.action_menu()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
