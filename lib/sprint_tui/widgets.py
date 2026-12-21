import curses

from .ui import Rect, ClickEvent


class SelectableList:
    def __init__(self, empty_text="No items."):
        self.items = []
        self.selected = 0
        self.scroll = 0
        self.page_size = 10
        self.empty_text = empty_text

    def set_items(self, items, preserve_uuid=None):
        self.items = list(items)
        if not self.items:
            self.selected = 0
            self.scroll = 0
            return
        if preserve_uuid:
            for idx, item in enumerate(self.items):
                if isinstance(item, dict) and item.get("uuid") == preserve_uuid:
                    self.selected = idx
                    return
        self.selected = max(0, min(self.selected, len(self.items) - 1))

    def selected_item(self):
        if not self.items:
            return None
        if self.selected < 0:
            self.selected = 0
        if self.selected >= len(self.items):
            self.selected = len(self.items) - 1
        return self.items[self.selected]

    def index_of(self, predicate):
        for idx, item in enumerate(self.items):
            if predicate(item):
                return idx
        return None

    def select_index(self, idx):
        if not self.items:
            self.selected = 0
            return
        self.selected = max(0, min(idx, len(self.items) - 1))

    def move(self, delta):
        if not self.items:
            return
        self.selected = max(0, min(self.selected + delta, len(self.items) - 1))

    def page_move(self, direction):
        if not self.items:
            return
        step = max(1, self.page_size - 1)
        self.move(direction * step)

    def handle_key(self, key):
        if key in (curses.KEY_UP, "k"):
            self.move(-1)
            return True
        if key in (curses.KEY_DOWN, "j"):
            self.move(1)
            return True
        if key == curses.KEY_HOME:
            self.select_index(0)
            return True
        if key == curses.KEY_END:
            self.select_index(len(self.items) - 1)
            return True
        if key == curses.KEY_PPAGE:
            self.page_move(-1)
            return True
        if key == curses.KEY_NPAGE:
            self.page_move(1)
            return True
        return False

    def draw(
        self,
        ui,
        rect,
        title,
        render_row,
        app,
        on_select=None,
        on_activate=None,
        header=None,
        active=True,
        selected_override=None,
    ):
        ui.box(rect, title, active=active)
        inner = rect.inner(1)
        if inner.w <= 0 or inner.h <= 1:
            return
        row_y = inner.y
        available = inner.h
        if header:
            ui.put(inner.x, row_y, header, ui.attr_muted, inner.w)
            row_y += 1
            available -= 1
        if available <= 0:
            return
        if not self.items:
            lines = []
            from .formatting import wrap_lines

            lines = wrap_lines(self.empty_text, inner.w)
            for idx, line in enumerate(lines[:available]):
                ui.put(inner.x, row_y + idx, line, ui.attr_muted, inner.w)
            return

        self.page_size = available
        if self.selected < self.scroll:
            self.scroll = self.selected
        if self.selected >= self.scroll + available:
            self.scroll = self.selected - available + 1
        self.scroll = max(0, min(self.scroll, max(0, len(self.items) - available)))

        for row_offset in range(available):
            idx = self.scroll + row_offset
            if idx >= len(self.items):
                break
            item = self.items[idx]
            y = row_y + row_offset
            selected = idx == self.selected
            text = render_row(item, selected, inner.w)
            text = str(text)[: inner.w].ljust(inner.w)
            attr = ui.attr_selected if selected else 0
            ui.put(inner.x, y, text, attr, inner.w)

            def _click(event, row_index=idx):
                self.selected = row_index
                if on_select:
                    on_select(self.items[row_index])
                if event.double and on_activate:
                    on_activate(self.items[row_index])

            ui.register_click(Rect(inner.x, y, inner.w, 1), _click)


def draw_lines_panel(ui, rect, title, lines, active=False, attr=0, scroll=0, cursor_line=None):
    ui.box(rect, title, active=active)
    inner = rect.inner(1)
    if inner.w <= 0 or inner.h <= 0:
        return 0
    if cursor_line is not None:
        if cursor_line < scroll:
            scroll = cursor_line
        elif cursor_line >= scroll + inner.h:
            scroll = cursor_line - inner.h + 1
    for idx in range(inner.h):
        line_idx = scroll + idx
        if line_idx >= len(lines):
            break
        line = str(lines[line_idx])[: inner.w]
        if line_idx == cursor_line:
            ui.put(inner.x, inner.y + idx, line.ljust(inner.w), ui.attr_selected, inner.w)
        else:
            ui.put(inner.x, inner.y + idx, line, attr, inner.w)
    return scroll
