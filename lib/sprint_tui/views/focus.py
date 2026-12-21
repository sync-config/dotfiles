from .. import actions
from .. import taskwarrior as tw
from ..formatting import task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class FocusView(View):
    key = "focus"
    title = "Daily Focus"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No open tasks for today. Enjoy the calm!")
        self.total_open = 0

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.all_open = tw.export_tasks(
            "status:pending", "-routine", "-scrum", "-BLOCKED"
        )
        self.total_open = len(self.all_open)
        tasks = tw.sort_priority(self.all_open)[:3]
        self.list.set_items(tasks, preserve_uuid=previous_uuid)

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

    def open_selected_doc(self):
        task = self._selected()
        if task:
            actions.open_doc(self.app, self, task)

    def open_selected_actions(self):
        task = self._selected()
        if task:
            actions.open_task_actions(self.app, self, task)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Refreshed daily focus.")

    def draw(self, ui, rect):
        list_rect = Rect(rect.x, rect.y, rect.w, max(3, rect.h - 2))
        title = f"Daily Focus (up to 3 highest-priority open tasks, {self.total_open} open)"
        header = None
        if list_rect.w >= 64:
            header = " ID  Pri Pts Project       Description"
        self.list.draw(
            ui,
            list_rect,
            title,
            lambda task, selected, width: task_row(task, width),
            self.app,
            on_activate=lambda _task: self.complete_selected(),
            header=header,
            active=True,
        )
        buttons = [
            ("Complete", self.complete_selected, "c/Enter", "accent"),
            ("Actions", self.open_selected_actions, "a"),
            ("Open Doc", self.open_selected_doc, "d"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("\n", "\r", "c", "C"):
            self.complete_selected()
            return True
        if key in ("a", "A"):
            self.open_selected_actions()
            return True
        if key in ("d", "D"):
            self.open_selected_doc()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
