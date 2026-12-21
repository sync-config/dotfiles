from .. import actions
from .. import taskwarrior as tw
from ..formatting import task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class RefineView(View):
    key = "refine"
    title = "Refinement"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No pending tasks are missing story points.")

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        tasks = tw.unpointed_tasks()
        self.list.set_items(tasks, preserve_uuid=previous_uuid)

    def _selected(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No refinement task selected.", error=True)
            return None
        return task

    def set_points_selected(self):
        task = self._selected()
        if task:
            actions.set_points_dialog(self.app, self, task)

    def set_depends_selected(self):
        task = self._selected()
        if task:
            actions.set_depends_dialog(self.app, self, task, tw.pending_tasks())

    def add_selected(self):
        task = self._selected()
        if task:
            actions.add_to_sprint(self.app, self, task)

    def action_menu(self):
        task = self._selected()
        if task:
            actions.open_task_actions(self.app, self, task)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Refinement backlog refreshed.")

    def draw(self, ui, rect):
        summary_rect = Rect(rect.x, rect.y, rect.w, 3)
        ui.box(summary_rect, "Backlog Refinement", active=False)
        ui.put(
            rect.x + 2,
            rect.y + 1,
            f"Pending tasks missing Story Points: {len(self.list.items)}",
            ui.attr_accent,
            rect.w - 4,
        )
        list_rect = Rect(rect.x, rect.y + 3, rect.w, max(4, rect.h - 3 - 2))
        header = " ID  Pri Pts Project       Description" if list_rect.w >= 48 else None
        self.list.draw(
            ui,
            list_rect,
            "Tasks Missing Story Points (double-click to set points)",
            lambda task, selected, width: task_row(task, width),
            self.app,
            on_activate=lambda _task: self.set_points_selected(),
            header=header,
            active=True,
        )
        buttons = [
            ("Set Points", self.set_points_selected, "p", "accent"),
            ("Set Depends", self.set_depends_selected, "d"),
            ("Add to Sprint", self.add_selected, "a"),
            ("Actions", self.action_menu, "m"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("p", "P"):
            self.set_points_selected()
            return True
        if key in ("d", "D"):
            self.set_depends_selected()
            return True
        if key in ("a", "A"):
            self.add_selected()
            return True
        if key in ("m", "M", "\n", "\r"):
            self.action_menu()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
