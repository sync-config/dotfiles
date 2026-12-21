import datetime

from .. import taskwarrior as tw
from ..dialogs import TextAreaDialog
from ..formatting import fmt_points, wrap_lines
from ..ui import Rect
from .base import View


class RetroView(View):
    key = "retro"
    title = "Retrospective"

    def __init__(self, app):
        super().__init__(app)
        self.fields = {
            "good": "",
            "bad": "",
            "actions": "",
        }
        self.summary = {}

    def refresh(self):
        data = tw.dashboard_data()
        self.summary = {
            "week_start": data["week_start"],
            "target": data["target"],
            "velocity": data["velocity"],
        }

    def _edit_field(self, key, title, label):
        result = TextAreaDialog(
            self.app,
            title,
            label,
            initial=self.fields.get(key, ""),
        ).run()
        if result is not None:
            self.fields[key] = result
            self.app.set_status(f"{title} updated.")

    def edit_good(self):
        self._edit_field("good", "Went Well", "What went well this week?")

    def edit_bad(self):
        self._edit_field("bad", "Needs Improvement", "What needs improvement?")

    def edit_actions(self):
        self._edit_field("actions", "Action Plan", "Concrete action item for next sprint:")

    def save(self):
        ok, message = tw.append_retro(
            self.fields["good"],
            self.fields["bad"],
            self.fields["actions"],
        )
        if ok:
            self.fields = {"good": "", "bad": "", "actions": ""}
            self.app.set_status(f"Retrospective logged into: {message}")
        else:
            self.app.set_status(message, error=True)

    def reset(self):
        self.fields = {"good": "", "bad": "", "actions": ""}
        self.app.set_status("Retrospective form cleared.")

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Retrospective data refreshed.")

    def _draw_field(self, ui, rect, title, key, active=False):
        ui.box(rect, title, active=active)
        inner = rect.inner(1)
        value = self.fields.get(key, "").strip()
        if not value:
            ui.put(
                inner.x,
                inner.y,
                "(empty - click or press key to edit)",
                ui.attr_muted,
                inner.w,
            )
        else:
            lines = wrap_lines(value, inner.w)
            for idx, line in enumerate(lines[: max(0, inner.h - 1)]):
                ui.put(inner.x, inner.y + idx, line, 0, inner.w)
            if len(lines) > inner.h:
                ui.put(
                    inner.x,
                    inner.bottom - 1,
                    "...",
                    ui.attr_muted,
                    inner.w,
                )

        def _click(_event):
            if key == "good":
                self.edit_good()
            elif key == "bad":
                self.edit_bad()
            else:
                self.edit_actions()

        ui.register_click(rect, _click)

    def draw(self, ui, rect):
        week_start = str(self.summary.get("week_start", "")).split("T")[0]
        target = self.summary.get("target", 0)
        velocity = fmt_points(self.summary.get("velocity", 0))
        summary_rect = Rect(rect.x, rect.y, rect.w, 4)
        ui.box(summary_rect, "Sprint Retrospective", active=False)
        ui.put(
            rect.x + 2,
            rect.y + 1,
            f"Week Ending: {datetime.date.today().strftime('%Y-%m-%d')}  |  "
            f"Target: {target} pts  |  Delivered: {velocity} pts",
            ui.attr_accent,
            rect.w - 4,
        )
        ui.put(
            rect.x + 2,
            rect.y + 2,
            f"Cycle Start: {week_start}",
            ui.attr_muted,
            rect.w - 4,
        )

        fields_top = rect.y + 4
        available_h = max(9, rect.h - 4 - 2)
        field_h = max(4, available_h // 3)
        field_rects = []
        y = fields_top
        for idx, (key, title) in enumerate(
            (
                ("good", "Went Well (click or press 1)"),
                ("bad", "Needs Improvement (click or press 2)"),
                ("actions", "Action Plan (click or press 3)"),
            )
        ):
            h = field_h if idx < 2 else max(4, available_h - 2 * field_h)
            field_rect = Rect(rect.x, y, rect.w, h)
            self._draw_field(ui, field_rect, title, key, active=False)
            field_rects.append(field_rect)
            y += h

        buttons = [
            ("Save Retro", self.save, "s", "accent"),
            ("Reset Form", self.reset, "x"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(rect.x, rect.bottom - 2, rect.w, buttons)

    def handle_key(self, key):
        if key in ("1",):
            self.edit_good()
            return True
        if key in ("2",):
            self.edit_bad()
            return True
        if key in ("3",):
            self.edit_actions()
            return True
        if key in ("s", "S"):
            self.save()
            return True
        if key in ("x", "X"):
            self.reset()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
