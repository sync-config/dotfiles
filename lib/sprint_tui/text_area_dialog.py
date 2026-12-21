import curses

from .dialogs_core import DialogBase
from .ui import Rect

class TextAreaDialog(DialogBase):
    def __init__(self, app, title, label, initial="", width=76, height=20):
        lines = str(initial).splitlines()
        if not lines:
            lines = [""]
        self.lines = lines
        self.cur_line = len(self.lines) - 1
        self.cur_col = len(self.lines[-1])
        self.label = label
        self.scroll = 0
        self.text_rows = 0
        self.hint = "Ctrl+S or Save: Save | Enter: New line | Esc: Cancel"
        rows, cols = app.ui.size()
        super().__init__(
            app,
            title,
            width=min(width, cols - 2),
            height=min(height, rows - 2),
        )

    def _text_rect(self):
        return Rect(
            self.rect.x + 2,
            self.rect.y + 2,
            self.rect.w - 4,
            self.rect.h - 6,
        )

    def draw(self):
        inner = self.rect.inner(1)
        self.ui.put(inner.x, self.rect.y + 1, self.label, self.ui.attr_accent, inner.w)
        text_rect = self._text_rect()
        self.ui.box(text_rect, dialog=False, active=True)
        tinner = text_rect.inner(1)
        self.text_rows = max(1, tinner.h)
        if self.cur_line < self.scroll:
            self.scroll = self.cur_line
        if self.cur_line >= self.scroll + self.text_rows:
            self.scroll = self.cur_line - self.text_rows + 1
        self.scroll = max(0, self.scroll)
        self._cursor_pos = None
        for offset in range(self.text_rows):
            line_idx = self.scroll + offset
            if line_idx >= len(self.lines):
                break
            line = self.lines[line_idx]
            if line_idx == self.cur_line:
                view_start = max(0, self.cur_col - tinner.w + 1)
                visible = line[view_start : view_start + tinner.w]
                self.ui.put(tinner.x, tinner.y + offset, visible, 0, tinner.w)
                col = min(tinner.w - 1, self.cur_col - view_start)
                self._cursor_pos = (tinner.x + col, tinner.y + offset)
            else:
                self.ui.put(
                    tinner.x,
                    tinner.y + offset,
                    line[: tinner.w],
                    0,
                    tinner.w,
                )
        hint_y = text_rect.bottom + 1
        self.ui.put(inner.x, hint_y, self.hint, self.ui.attr_muted, inner.w)
        button_y = self.rect.bottom - 2
        self.add_button(inner.x, button_y, "Save", "__save__", key_hint="Ctrl+S")
        self.add_button(inner.x + 18, button_y, "Cancel", None, key_hint="Esc")

    def _save(self):
        self.close_with("\n".join(self.lines))

    def _activate_button(self, value):
        if value == "__save__":
            self._save()
        else:
            self.close_with(None)

    def handle_key(self, key):
        if key == "\x13":
            self._save()
            return
        if isinstance(key, str):
            if key == "\x1b":
                self.close_with(None)
                return
            if key in ("\n", "\r"):
                left = self.lines[self.cur_line][: self.cur_col]
                right = self.lines[self.cur_line][self.cur_col :]
                self.lines[self.cur_line] = left
                self.lines.insert(self.cur_line + 1, right)
                self.cur_line += 1
                self.cur_col = 0
                return
            if key in ("\x7f", "\b"):
                if self.cur_col > 0:
                    line = self.lines[self.cur_line]
                    self.lines[self.cur_line] = (
                        line[: self.cur_col - 1] + line[self.cur_col :]
                    )
                    self.cur_col -= 1
                elif self.cur_line > 0:
                    prev = self.lines[self.cur_line - 1]
                    current = self.lines.pop(self.cur_line)
                    self.cur_line -= 1
                    self.cur_col = len(prev)
                    self.lines[self.cur_line] = prev + current
                return
            if len(key) == 1 and ord(key) >= 32:
                line = self.lines[self.cur_line]
                self.lines[self.cur_line] = (
                    line[: self.cur_col] + key + line[self.cur_col :]
                )
                self.cur_col += 1
                return
        if key == curses.KEY_BACKSPACE:
            self.handle_key("\x7f")
        elif key == curses.KEY_DC:
            line = self.lines[self.cur_line]
            if self.cur_col < len(line):
                self.lines[self.cur_line] = line[: self.cur_col] + line[self.cur_col + 1 :]
            elif self.cur_line < len(self.lines) - 1:
                self.lines[self.cur_line] = line + self.lines.pop(self.cur_line + 1)
        elif key == curses.KEY_LEFT:
            if self.cur_col > 0:
                self.cur_col -= 1
            elif self.cur_line > 0:
                self.cur_line -= 1
                self.cur_col = len(self.lines[self.cur_line])
        elif key == curses.KEY_RIGHT:
            line = self.lines[self.cur_line]
            if self.cur_col < len(line):
                self.cur_col += 1
            elif self.cur_line < len(self.lines) - 1:
                self.cur_line += 1
                self.cur_col = 0
        elif key == curses.KEY_UP:
            if self.cur_line > 0:
                self.cur_line -= 1
                self.cur_col = min(self.cur_col, len(self.lines[self.cur_line]))
        elif key == curses.KEY_DOWN:
            if self.cur_line < len(self.lines) - 1:
                self.cur_line += 1
                self.cur_col = min(self.cur_col, len(self.lines[self.cur_line]))
        elif key == curses.KEY_HOME:
            self.cur_col = 0
        elif key == curses.KEY_END:
            self.cur_col = len(self.lines[self.cur_line])
        elif key == curses.KEY_PPAGE:
            self.cur_line = max(0, self.cur_line - max(1, self.text_rows - 1))
            self.cur_col = min(self.cur_col, len(self.lines[self.cur_line]))
        elif key == curses.KEY_NPAGE:
            self.cur_line = min(
                len(self.lines) - 1,
                self.cur_line + max(1, self.text_rows - 1),
            )
            self.cur_col = min(self.cur_col, len(self.lines[self.cur_line]))

    def cursor(self):
        return getattr(self, "_cursor_pos", None)
