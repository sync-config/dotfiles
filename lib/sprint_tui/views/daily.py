from .. import actions
from .. import taskwarrior as tw
from ..formatting import clip, compact_task_line, human_date, task_description
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class DailyView(View):
    key = "daily"
    title = "Daily Scrum"

    def __init__(self, app):
        super().__init__(app)
        self.lists = {
            "scrum": SelectableList("No Scrum ceremonies scheduled for today."),
            "routines": SelectableList("No habits or routines ready."),
            "priorities": SelectableList("No sprint priorities for today."),
        }
        self.active_pane = "priorities"
        self.daily_task = None

    def refresh(self):
        data = tw.daily_data()
        self.daily_task = data.get("daily_task")
        for pane, key in (
            ("scrum", "scrum"),
            ("routines", "routines"),
            ("priorities", "priorities"),
        ):
            widget = self.lists[pane]
            previous = widget.selected_item()
            previous_uuid = tw.task_uuid(previous) if previous else None
            widget.set_items(data[key], preserve_uuid=previous_uuid)

    def active_list(self):
        return self.lists[self.active_pane]

    def active_task(self):
        task = self.active_list().selected_item()
        if not task:
            self.app.set_status("No task selected in active pane.", error=True)
            return None
        return task

    def set_active(self, pane, item=None):
        self.active_pane = pane

    def selected_task_for(self, pane, item=None):
        widget = self.lists[pane]
        if item is not None:
            return item
        return widget.selected_item()

    def complete_selected(self):
        task = self.active_task()
        if task:
            actions.complete_task(self.app, self, task)

    def defer_selected(self):
        task = self.active_task()
        if task:
            actions.defer_task(self.app, self, task)

    def action_menu(self, task=None):
        if task is None:
            task = self.active_task()
        if task:
            actions.open_task_actions(self.app, self, task)

    def run_daily(self):
        task, message = tw.run_daily_scrum()
        self.refresh()
        self.app.set_status(message, error=task is None)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Daily scrum data refreshed.")

    def draw(self, ui, rect):
        available_h = max(6, rect.h - 2)
        top_h = max(6, int(available_h * 0.42))
        bottom_h = max(4, available_h - top_h)
        left_w = max(28, rect.w // 2)
        right_w = max(1, rect.w - left_w)

        scrum_rect = Rect(rect.x, rect.y, left_w, top_h)
        routines_rect = Rect(rect.x + left_w, rect.y, right_w, top_h)
        priorities_rect = Rect(
            rect.x, rect.y + top_h, rect.w, bottom_h
        )

        scrum = self.lists["scrum"]
        scrum.draw(
            ui,
            scrum_rect,
            f"Scrum Ceremonies Today ({len(scrum.items)})",
            lambda task, _sel, width: clip(
                f"#{tw.task_id(task)}  {task_description(task)}  due:"
                f"{human_date(task.get('due'))}",
                width,
            ),
            self.app,
            on_select=lambda _task: self.set_active("scrum"),
            on_activate=lambda task: self.action_menu(task),
            active=self.active_pane == "scrum",
        )

        routines = self.lists["routines"]
        routines.draw(
            ui,
            routines_rect,
            f"Habits & Routines ({len(routines.items)})",
            lambda task, _sel, width: clip(
                f"#{tw.task_id(task)} [{(task.get('project') or '-')[:10]}] "
                f"{task_description(task)} due:{human_date(task.get('due'))}",
                width,
            ),
            self.app,
            on_select=lambda _task: self.set_active("routines"),
            on_activate=lambda task: self.action_menu(task),
            active=self.active_pane == "routines",
        )

        priorities = self.lists["priorities"]
        priorities.draw(
            ui,
            priorities_rect,
            f"Top Priorities for Today ({len(priorities.items)})",
            lambda task, _sel, width: compact_task_line(task, width),
            self.app,
            on_select=lambda _task: self.set_active("priorities"),
            on_activate=lambda task: self.action_menu(task),
            active=self.active_pane == "priorities",
        )

        buttons = [
            ("Run Daily Scrum", self.run_daily, "s", "accent"),
            ("Complete", self.complete_selected, "c"),
            ("Defer", self.defer_selected, "t"),
            ("Actions", self.action_menu, "a/Enter"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if key in ("1", "2", "3"):
            self.active_pane = {
                "1": "scrum",
                "2": "routines",
                "3": "priorities",
            }[key]
            return True
        if self.active_list().handle_key(key):
            return True
        if key in ("s", "S"):
            self.run_daily()
            return True
        if key in ("c", "C"):
            self.complete_selected()
            return True
        if key in ("t", "T"):
            self.defer_selected()
            return True
        if key in ("a", "A", "\n", "\r"):
            self.action_menu()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
