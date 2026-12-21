from .. import actions
from .. import config
from .. import taskwarrior as tw
from ..formatting import fmt_points, task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class PlanningView(View):
    key = "planning"
    title = "Planning"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No ready backlog tasks available.")
        self.target = 0
        self.committed = 0

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.target = config.get_target()
        backlog = tw.planning_backlog()
        self.committed = tw.committed_points()
        self.list.set_items(backlog, preserve_uuid=previous_uuid)

    def _selected(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No backlog task selected.", error=True)
            return None
        return task

    def add_selected(self):
        task = self._selected()
        if task:
            actions.add_to_sprint(self.app, self, task)

    def action_menu(self):
        task = self._selected()
        if task:
            actions.open_task_actions(self.app, self, task)

    def set_target_dialog(self):
        actions.set_target_dialog(self.app, self)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Planning backlog refreshed.")

    def draw(self, ui, rect):
        remaining = self.target - self.committed
        summary_rect = Rect(rect.x, rect.y, rect.w, 3)
        ui.box(summary_rect, "Sprint Planning", active=False)
        summary = (
            f"Weekly Capacity: {self.target} pts | Selected: "
            f"{fmt_points(self.committed)} pts | Remaining: "
            f"{fmt_points(remaining)} pts | Backlog: {len(self.list.items)} ready items"
        )
        ui.put(rect.x + 2, rect.y + 1, summary, ui.attr_accent, rect.w - 4)

        list_rect = Rect(
            rect.x,
            rect.y + 3,
            rect.w,
            max(4, rect.h - 3 - 2),
        )
        header = " ID  Pri Pts Project       Description" if list_rect.w >= 48 else None
        self.list.draw(
            ui,
            list_rect,
            "Ready Backlog (click to select, double-click to add to sprint)",
            lambda task, selected, width: task_row(task, width),
            self.app,
            on_activate=lambda _task: self.add_selected(),
            header=header,
            active=True,
        )
        buttons = [
            ("Add to Sprint", self.add_selected, "a/Enter", "accent"),
            ("Actions", self.action_menu, "m"),
            ("Set Target", self.set_target_dialog, "t"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("a", "A", "\n", "\r"):
            self.add_selected()
            return True
        if key in ("m", "M"):
            self.action_menu()
            return True
        if key in ("t", "T"):
            self.set_target_dialog()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
