from .. import actions
from .. import taskwarrior as tw
from ..formatting import clip, task_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class DocsView(View):
    key = "docs"
    title = "Docs"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No pending tasks found.")
        self._preview_uuid = None
        self._preview_lines = []
        self._preview_path = None

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.list.set_items(tw.pending_tasks(), preserve_uuid=previous_uuid)
        self._preview_uuid = None

    def _selected(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No task selected.", error=True)
            return None
        return task

    def open_selected(self):
        task = self._selected()
        if task:
            actions.open_doc(self.app, self, task)
            self._preview_uuid = None

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Documents refreshed.")

    def _row(self, task, _selected, width):
        marker = "D" if task.get("doc") else "-"
        return clip(f"[{marker}] " + task_row(task, max(1, width - 4)), width)

    def _load_preview(self, task):
        uuid_value = tw.task_uuid(task)
        if uuid_value == self._preview_uuid:
            return
        self._preview_uuid = uuid_value
        path = tw.doc_path(task)
        self._preview_path = path
        if path.exists():
            self._preview_lines = tw.read_doc_lines(path)
        else:
            self._preview_lines = []

    def draw(self, ui, rect):
        left_w = max(34, int(rect.w * 0.52))
        if left_w > rect.w - 30:
            left_w = max(30, rect.w // 2)
        right_w = max(1, rect.w - left_w)
        list_rect = Rect(rect.x, rect.y, left_w, rect.h)
        preview_rect = Rect(rect.x + left_w, rect.y, right_w, rect.h)

        header = "    ID  Pri Pts Project       Description" if list_rect.w >= 48 else None
        self.list.draw(
            ui,
            list_rect,
            f"Pending Tasks ({len(self.list.items)})",
            self._row,
            self.app,
            on_select=lambda _task: setattr(self, "_preview_uuid", None),
            on_activate=lambda _task: self.open_selected(),
            header=header,
            active=True,
        )

        ui.box(preview_rect, "Document Preview", active=False)
        inner = preview_rect.inner(1)
        task = self.list.selected_item()
        buttons_top = preview_rect.bottom - 3
        if task:
            self._load_preview(task)
            path = self._preview_path
            available = max(0, buttons_top - inner.y - 2)
            ui.put(
                inner.x,
                inner.y,
                clip(str(path), inner.w),
                ui.attr_muted,
                inner.w,
            )
            if self._preview_lines:
                for idx, line in enumerate(self._preview_lines[:available]):
                    ui.put(inner.x, inner.y + 2 + idx, line[: inner.w], 0, inner.w)
            else:
                ui.put(
                    inner.x,
                    inner.y + 2,
                    "(no document yet - click Open / Create Doc)",
                    ui.attr_muted,
                    inner.w,
                )
        else:
            ui.put(inner.x, inner.y, "Select a task.", ui.attr_muted, inner.w)
        buttons = [
            ("Open / Create Doc", self.open_selected, "o/Enter", "accent"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(inner.x, buttons_top, inner.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            self._preview_uuid = None
            return True
        if key in ("o", "O", "\n", "\r"):
            self.open_selected()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
