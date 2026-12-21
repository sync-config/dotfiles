from .. import taskwarrior as tw
from ..dialogs import FormDialog
from ..formatting import book_details, book_row
from ..ui import Rect
from ..widgets import SelectableList
from .base import View


class BooksView(View):
    key = "books"
    title = "Books"

    def __init__(self, app):
        super().__init__(app)
        self.list = SelectableList("No active reading books. Click Add Book to start one.")

    def refresh(self):
        previous = self.list.selected_item()
        previous_uuid = tw.task_uuid(previous) if previous else None
        self.list.set_items(tw.books(), preserve_uuid=previous_uuid)

    def add_book_dialog(self):
        def _title_validator(text):
            return None if text.strip() else "Book title is required."

        def _pages_validator(text):
            try:
                value = int(text)
            except ValueError:
                return "Enter a whole number."
            if value <= 0:
                return "Total pages must be greater than zero."
            return None

        values = FormDialog(
            self.app,
            "Add Book",
            [
                {
                    "key": "title",
                    "label": "Book title",
                    "initial": "",
                    "validator": _title_validator,
                },
                {
                    "key": "total",
                    "label": "Total pages",
                    "initial": "",
                    "validator": _pages_validator,
                },
            ],
            submit_label="Add Book",
        ).run()
        if not values:
            return
        ok, message = tw.add_book(values["title"], values["total"])
        if ok:
            self.refresh()
            self.app.set_status(message)
        else:
            self.app.set_status(message, error=True)

    def update_progress_dialog(self):
        task = self.list.selected_item()
        if not task:
            self.app.set_status("No book selected.", error=True)
            return
        fields = tw.book_fields(task)
        total = fields["total"]

        def _progress_validator(text):
            try:
                value = int(text)
            except ValueError:
                return "Enter a whole number."
            if value < 0:
                return "Progress cannot be negative."
            if total and value > total:
                return f"Cannot exceed total pages ({total})."
            return None

        values = FormDialog(
            self.app,
            "Update Reading Progress",
            [
                {
                    "key": "done",
                    "label": f"Current page for '{fields['title']}' (total {total})",
                    "initial": str(fields["done"]),
                    "validator": _progress_validator,
                }
            ],
            submit_label="Update",
        ).run()
        if not values:
            return
        ok, message = tw.update_book_progress(task, values["done"])
        if ok:
            self.refresh()
            self.app.set_status(message)
        else:
            self.app.set_status(message, error=True)

    def refresh_and_status(self):
        self.refresh()
        self.app.set_status("Books refreshed.")

    def draw(self, ui, rect):
        left_w = max(34, int(rect.w * 0.55))
        if left_w > rect.w - 24:
            left_w = max(24, rect.w // 2)
        right_w = max(1, rect.w - left_w)
        list_rect = Rect(rect.x, rect.y, left_w, rect.h)
        detail_rect = Rect(rect.x + left_w, rect.y, right_w, rect.h)

        header = " Progress   %  Pace Next  Title" if list_rect.w >= 48 else None
        self.list.draw(
            ui,
            list_rect,
            f"Active Books ({len(self.list.items)})",
            lambda task, selected, width: book_row(task, width),
            self.app,
            on_activate=lambda _task: self.update_progress_dialog(),
            header=header,
            active=True,
        )

        ui.box(detail_rect, "Book Details", active=False)
        inner = detail_rect.inner(1)
        task = self.list.selected_item()
        buttons_top = detail_rect.bottom - 4
        if task:
            details = book_details(task, inner.w)
            available = max(0, buttons_top - inner.y)
            for idx, line in enumerate(details[:available]):
                ui.put(inner.x, inner.y + idx, line, 0, inner.w)
        else:
            ui.put(
                inner.x,
                inner.y,
                "Select a book to view progress.",
                ui.attr_muted,
                inner.w,
            )
        buttons = [
            ("Add Book", self.add_book_dialog, "a", "accent"),
            ("Update Progress", self.update_progress_dialog, "p"),
            ("Refresh", self.refresh_and_status, "r"),
        ]
        ui.button_row(inner.x, buttons_top, inner.w, buttons)

    def handle_key(self, key):
        if self.list.handle_key(key):
            return True
        if key in ("a", "A"):
            self.add_book_dialog()
            return True
        if key in ("p", "P", "\n", "\r"):
            self.update_progress_dialog()
            return True
        if key in ("r", "R"):
            self.refresh_and_status()
            return True
        return False
