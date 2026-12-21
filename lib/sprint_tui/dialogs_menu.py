import curses

from .dialogs_core import DialogBase
from .ui import Rect

class MenuDialog(DialogBase):
    def __init__(self, app, title, options, subtitle=None):
        self.options = []
        for option in options:
            if isinstance(option, tuple):
                label, value = option[0], option[1]
            else:
                label, value = str(option), option
            self.options.append((str(label), value))
        self.subtitle = subtitle
        self.selected = 0
        self.scroll = 0
        longest = max([len(label) for label, _ in self.options] + [len(title), 24])
        rows, cols = app.ui.size()
        width = min(max(40, longest + 8), cols - 2)
        max_h = rows - 2
        height = min(len(self.options) + (5 if subtitle else 4), max_h)
        super().__init__(app, title, width=width, height=height)

    def draw(self):
        inner = self.rect.inner(1)
        y_offset = 0
        if self.subtitle:
            self.ui.put(
                inner.x,
                inner.y,
                self.subtitle[: inner.w],
                self.ui.attr_muted,
                inner.w,
            )
            y_offset = 1
        hint_y = inner.bottom - 1
        rows_available = max(1, inner.h - y_offset - 1)
        if self.selected < self.scroll:
            self.scroll = self.selected
        if self.selected >= self.scroll + rows_available:
            self.scroll = self.selected - rows_available + 1
        self.scroll = max(0, min(self.scroll, max(0, len(self.options) - rows_available)))
        for idx in range(rows_available):
            opt_idx = self.scroll + idx
            if opt_idx >= len(self.options):
                break
            label = self.options[opt_idx][0]
            y = inner.y + y_offset + idx
            selected = opt_idx == self.selected
            text = (" > " if selected else "   ") + label
            text = text[: inner.w].ljust(inner.w)
            attr = self.ui.attr_selected if selected else 0
            self.ui.put(inner.x, y, text, attr, inner.w)

            def _click(event, index=opt_idx):
                self.selected = index
                self.close_with(self.options[index][1])

            self.ui.register_click(Rect(inner.x, y, inner.w, 1), _click)
        self.ui.put(inner.x, hint_y, "Enter/Click: Select | Esc: Cancel", self.ui.attr_muted, inner.w)

    def handle_key(self, key):
        if key in (curses.KEY_UP, "k"):
            self.selected = max(0, self.selected - 1)
        elif key in (curses.KEY_DOWN, "j"):
            self.selected = min(len(self.options) - 1, self.selected + 1)
        elif key == curses.KEY_HOME:
            self.selected = 0
        elif key == curses.KEY_END:
            self.selected = len(self.options) - 1
        elif key == curses.KEY_PPAGE:
            self.selected = max(0, self.selected - 5)
        elif key == curses.KEY_NPAGE:
            self.selected = min(len(self.options) - 1, self.selected + 5)
        elif key in ("\n", "\r"):
            if self.options:
                self.close_with(self.options[self.selected][1])
        elif key == "\x1b":
            self.close_with(None)
