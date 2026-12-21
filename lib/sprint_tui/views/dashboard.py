from .. import actions
from .. import taskwarrior as tw
from ..formatting import compact_task_line, fmt_points, task_details, task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class DashboardView(View):
    key = "dashboard"
    title = "Dashboard"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No active sprint tasks.")
        self.backlog_list = SelectableList("No pending tasks found.")
        self.active_list_key = "tasks"
        self.data = {}

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        previous_backlog = self.backlog_list.selected_item()
        previous_backlog_uuid = (
            tw.task_uuid(previous_backlog) if previous_backlog else None
        )
        self.data = tw.dashboard_data()
        self.data["weekly_velocity"] = tw.weekly_velocity(8)
        self.list.set_items(self.data["tasks"], preserve_uuid=previous_uuid)
        self.backlog_list.set_items(
            tw.pending_tasks(),
            preserve_uuid=previous_backlog_uuid,
        )

    def active_list(self):
        if self.active_list_key == "backlog":
            return self.backlog_list
        return self.list

    def set_target_dialog(self):
        actions.set_target_dialog(self.app, self)

    def set_target_from_week(self, week):
        points = float(week.get("points", 0) or 0)
        label = str(week.get("label", "-"))
        if points <= 0:
            self.app.set_status(
                f"No delivered points in week {label}; target unchanged.",
                error=True,
            )
            return
        value = max(1, int(round(points)))
        actions.set_target_value(
            self.app,
            self,
            value,
            f"Capacity target set to {value} pts from week {label}.",
        )

    def _selected(self):
        task = self.active_list().selected_item()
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
        self.app.set_status("Dashboard refreshed.")

    def open_help(self):
        self.app.switch_view("help")

    def quit_app(self):
        self.app.switch_view("quit")

    def _button_rows_needed(self, ui, width, buttons):
        rows = 1
        cursor = 0
        for item in buttons:
            label = item[0]
            key_hint = item[2] if len(item) >= 3 else None
            needed = ui.button_width(label, key_hint)
            if cursor > 0 and cursor + needed > width:
                rows += 1
                cursor = 0
            cursor += needed + 1
        return rows

    def draw(self, ui, rect):
        target = self.data.get("target", 0)
        committed = self.data.get("committed", 0)
        velocity = self.data.get("velocity", 0)
        health = self.data.get("health", "")
        tasks = self.data.get("tasks", [])

        if rect.w >= 68:
            card_w = max(12, (rect.w - 3) // 4)
            cards = [
                ("Capacity Target", f"{target} pts", ui.attr_accent),
                ("Committed Scope", f"{fmt_points(committed)} pts", ui.attr_accent),
                ("Velocity (Sat+)", f"{fmt_points(velocity)} pts", ui.attr_accent),
                ("Sprint Health", health, self._health_attr(ui, health)),
            ]
            for idx, (title, value, attr) in enumerate(cards):
                card_x = rect.x + idx * (card_w + 1)
                if idx == 3:
                    card_w = max(12, rect.w - (3 * (card_w + 1)))
                card = Rect(card_x, rect.y, card_w, 5)
                ui.box(card, title, active=idx == 0)
                ui.put(
                    card.x + 2,
                    card.y + 2,
                    value[: card.w - 4],
                    attr,
                    card.w - 4,
                )
                if idx == 0:
                    ui.register_click(
                        card, lambda _event: self.set_target_dialog()
                    )
                elif idx == 1:
                    self._draw_capacity_bar(
                        ui,
                        card.x + 2,
                        card.y + 3,
                        card.w - 4,
                        committed,
                        target,
                    )
            list_y = rect.y + 5
        else:
            summary = Rect(rect.x, rect.y, rect.w, 4)
            ui.box(summary, "Sprint Health", active=False)
            line = (
                f"Target: {target} | Committed: {fmt_points(committed)} | "
                f"Velocity: {fmt_points(velocity)} | {health}"
            )
            ui.put(summary.x + 2, summary.y + 1, line, ui.attr_accent, summary.w - 4)
            list_y = rect.y + 4

        buttons = [
            ("Complete", self.complete_selected, "c"),
            ("Doc", self.doc_selected, "d"),
            ("Actions", self.action_menu, "a/Enter"),
            ("Defer", self.defer_selected, "f"),
            ("Remove", self.remove_selected, "x"),
            ("Set Target", self.set_target_dialog, "t"),
            ("Refresh", self.refresh_and_status, "r"),
            ("Help", self.open_help, "h"),
            ("Quit", self.quit_app, "q"),
        ]
        button_rows = self._button_rows_needed(ui, rect.w, buttons)
        button_top = rect.bottom - 1 - button_rows

        available = max(0, button_top - list_y)
        backlog_h = max(5, min(9, available // 2))
        main_y = list_y + backlog_h
        main_h = max(4, button_top - main_y)

        chart_w = max(30, min(38, int(rect.w * 0.39)))
        chart_w = min(chart_w, max(24, rect.w - 28))
        backlog_w = max(1, rect.w - chart_w)
        backlog_rect = Rect(rect.x, list_y, backlog_w, backlog_h)
        chart_rect = Rect(rect.x + backlog_w, list_y, chart_w, backlog_h)
        backlog_header = (
            f"{'ID':>3}  {'Pri':<3}  {'Pts':>2}  {'Project':<12}  "
            f"{'Due':<10}  Description"
            if backlog_rect.w >= 64
            else None
        )
        self.backlog_list.draw(
            ui,
            backlog_rect,
            f"Backlog (All Pending Tasks: {len(self.backlog_list.items)})",
            lambda task, selected, width: compact_task_line(task, width),
            self.app,
            on_select=lambda _task: setattr(self, "active_list_key", "backlog"),
            on_activate=lambda _task: self.action_menu(),
            header=backlog_header,
            active=self.active_list_key == "backlog",
        )
        self._draw_velocity_chart(ui, chart_rect)

        left_w = max(34, int(rect.w * 0.52))
        if left_w > rect.w - 24:
            left_w = max(24, rect.w // 2)
        right_w = max(1, rect.w - left_w)
        list_rect = Rect(rect.x, main_y, left_w, main_h)
        detail_rect = Rect(rect.x + left_w, main_y, right_w, main_h)
        header = " ID  Pri Pts Project       Description" if list_rect.w >= 48 else None
        self.list.draw(
            ui,
            list_rect,
            f"Active Sprint Tasks ({len(tasks)})",
            lambda task, selected, width: task_row(task, width),
            self.app,
            on_select=lambda _task: setattr(self, "active_list_key", "tasks"),
            on_activate=lambda _task: self.action_menu(),
            header=header,
            active=self.active_list_key == "tasks",
        )

        ui.box(detail_rect, "Task Details", active=False)
        inner = detail_rect.inner(1)
        task = self.active_list().selected_item()
        if task:
            details = task_details(task, inner.w)
            for idx, line in enumerate(details[: max(0, inner.h)]):
                ui.put(inner.x, inner.y + idx, line, 0, inner.w)
        else:
            ui.put(
                inner.x,
                inner.y,
                "Select a task in Backlog or Active Sprint Tasks.",
                ui.attr_muted,
                inner.w,
            )

        ui.button_row(rect.x, button_top, rect.w, buttons)

    def _draw_capacity_bar(self, ui, x, y, width, committed, target):
        if width <= 0:
            return
        ratio = committed / target if target > 0 else 0
        filled = max(0, min(width, int(round(ratio * width))))
        if committed > target:
            attr = ui.attr_error
        elif committed == target:
            attr = ui.attr_success
        else:
            attr = ui.attr_warning
        ui.put(x, y, "█" * filled + "░" * (width - filled), attr, width)

    def _draw_velocity_chart(self, ui, rect):
        ui.box(rect, "Velocity Chart (click a bar)", active=False)
        inner = rect.inner(1)
        if inner.w <= 0 or inner.h <= 0:
            return
        weeks = self.data.get("weekly_velocity") or []
        if not weeks:
            ui.put(inner.x, inner.y, "No velocity history yet.", ui.attr_muted, inner.w)
            return
        target = self.data.get("target", 0)
        recent = weeks[-4:]
        avg = sum(float(w.get("points", 0) or 0) for w in recent) / max(1, len(recent))
        peak = max(float(w.get("points", 0) or 0) for w in weeks)
        summary = (
            f"Avg4: {tw.fmt_points(avg)}  Peak: {tw.fmt_points(peak)}  "
            f"Target: {target}"
        )
        ui.put(inner.x, inner.y, summary, ui.attr_accent, inner.w)
        if inner.h < 5:
            return
        max_bars = max(1, inner.w // 6)
        shown = weeks[-max_bars:]
        group_w = max(5, inner.w // len(shown))
        used_w = group_w * len(shown)
        start_x = inner.x + max(0, (inner.w - used_w) // 2)
        bar_w = max(1, group_w - 2)
        bar_h = max(1, inner.h - 4)
        values_y = inner.y + 1
        bars_top = inner.y + 2
        labels_y = bars_top + bar_h
        hint_y = inner.y + inner.h - 1
        max_val = max(
            [1.0] + [max(0.0, float(w.get("points", 0) or 0)) for w in shown]
        )
        for idx, week in enumerate(shown):
            points = max(0.0, float(week.get("points", 0) or 0))
            height = 0
            if points > 0:
                height = max(1, int(round(points / max_val * bar_h)))
                height = min(bar_h, height)
            gx = start_x + idx * group_w
            bar_x = gx + max(0, (group_w - bar_w) // 2)
            value_text = tw.fmt_points(points)
            value_x = gx + max(0, (group_w - len(value_text)) // 2)
            is_current = idx == len(shown) - 1
            ui.put(
                value_x,
                values_y,
                value_text[:group_w],
                ui.attr_accent if points > 0 else ui.attr_muted,
                min(group_w, inner.right - value_x),
            )
            for row_idx in range(bar_h):
                if row_idx >= bar_h - height:
                    ui.put(
                        bar_x,
                        bars_top + row_idx,
                        "█" * bar_w,
                        ui.attr_accent,
                        bar_w,
                    )
            label = str(week.get("label", ""))
            label_x = gx + max(0, (group_w - len(label)) // 2)
            ui.put(
                label_x,
                labels_y,
                label[:group_w],
                ui.attr_selected if is_current else ui.attr_muted,
                min(group_w, inner.right - label_x),
            )

            def _click(_event, week_data=week):
                self.set_target_from_week(week_data)

            ui.register_click(
                Rect(
                    gx,
                    values_y,
                    group_w,
                    max(1, hint_y - values_y),
                ),
                _click,
            )
        ui.put(
            inner.x,
            hint_y,
            "Click bar = set target to week's pts",
            ui.attr_muted,
            inner.w,
        )

    def _health_attr(self, ui, health):
        if health == "OVER-COMMITTED":
            return ui.attr_error
        if health == "BALANCED":
            return ui.attr_success
        return ui.attr_warning

    def handle_key(self, key):
        if key in ("1",):
            self.active_list_key = "backlog"
            return True
        if key in ("2",):
            self.active_list_key = "tasks"
            return True
        if self.active_list().handle_key(key):
            return True
        if key in ("c", "C"):
            self.complete_selected()
            return True
        if key in ("d", "D"):
            self.doc_selected()
            return True
        if key in ("a", "A", "\n", "\r"):
            self.action_menu()
            return True
        if key in ("f", "F"):
            self.defer_selected()
            return True
        if key in ("x", "X"):
            self.remove_selected()
            return True
        if key in ("t", "T"):
            self.set_target_dialog()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        if key in ("h", "H"):
            self.open_help()
            return True
        if key in ("q", "Q"):
            self.quit_app()
            return True
        return False
