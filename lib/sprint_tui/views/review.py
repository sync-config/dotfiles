from .. import actions
from .. import taskwarrior as tw
from ..formatting import clip, fmt_points, task_description
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class ReviewView(View):
    key = "review"
    title = "Review"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No completed sprint tasks since Saturday.")
        self.data = {}

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.data = tw.review_data()
        self.list.set_items(self.data.get("tasks", []), preserve_uuid=previous_uuid)

    def _selected(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No completed task selected.", error=True)
            return None
        return task

    def doc_selected(self):
        task = self._selected()
        if task:
            actions.open_doc(self.app, self, task)

    def action_menu(self):
        task = self._selected()
        if task:
            actions.open_task_actions(self.app, self, task)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Review refreshed.")

    def _row(self, task, _selected, width):
        end = str(task.get("end", ""))[:16].replace("T", " ")
        project = clip(task.get("project") or "-", 12)
        line = (
            f"{tw.short_uuid(task)}  {end:<16}  {project:<12}  "
            f"{fmt_points(tw.points(task)):>2}  {task_description(task)}"
        )
        return clip(line, width)

    def draw(self, ui, rect):
        week_start = str(self.data.get("week_start", "")).split("T")[0]
        velocity = fmt_points(self.data.get("velocity", 0))
        count = self.data.get("count", 0)
        summary_rect = Rect(rect.x, rect.y, rect.w, 4)
        ui.box(summary_rect, "Sprint Review", active=False)
        line1 = f"Cycle Since Saturday: {week_start}  |  Velocity: {velocity} pts"
        line2 = f"Completed Tasks: {count}"
        ui.put(rect.x + 2, rect.y + 1, line1, ui.attr_accent, rect.w - 4)
        ui.put(rect.x + 2, rect.y + 2, line2, ui.attr_muted, rect.w - 4)

        list_rect = Rect(rect.x, rect.y + 4, rect.w, max(4, rect.h - 4 - 2))
        header = None
        if list_rect.w >= 56:
            header = "UUID      Completed         Project       Pts  Description"
        self.list.draw(
            ui,
            list_rect,
            f"Completed Tasks ({count})",
            self._row,
            self.app,
            on_activate=lambda _task: self.action_menu(),
            header=header,
            active=True,
        )
        buttons = [
            ("Doc", self.doc_selected, "d"),
            ("Actions", self.action_menu, "a/Enter"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("d", "D"):
            self.doc_selected()
            return True
        if key in ("a", "A", "\n", "\r"):
            self.action_menu()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
