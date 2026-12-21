import curses


class Rect:
    def __init__(self, x, y, w, h):
        self.x = int(x)
        self.y = int(y)
        self.w = int(w)
        self.h = int(h)

    def contains(self, x, y):
        return (
            self.x <= x < self.x + self.w
            and self.y <= y < self.y + self.h
        )

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def inner(self, pad=1):
        return Rect(
            self.x + pad,
            self.y + pad,
            max(0, self.w - 2 * pad),
            max(0, self.h - 2 * pad),
        )


class ClickEvent:
    def __init__(self, x, y, double=False, bstate=0):
        self.x = x
        self.y = y
        self.double = double
        self.bstate = bstate


class UI:
    PAIRS = {
        "normal": 1,
        "header": 2,
        "accent": 3,
        "selected": 4,
        "button": 5,
        "success": 6,
        "error": 7,
        "warning": 8,
        "muted": 9,
        "dialog": 10,
    }

    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.regions = []
        self.colors = curses.has_colors()
        self.color_count = 0
        if self.colors:
            try:
                curses.start_color()
                self.color_count = getattr(curses, "COLORS", 0)
                if self.color_count >= 256:
                    spec = {
                        "normal": (252, 235),
                        "header": (255, 238),
                        "accent": (250, 235),
                        "selected": (235, 250),
                        "button": (255, 240),
                        "success": (78, 235),
                        "error": (203, 235),
                        "warning": (220, 235),
                        "muted": (243, 235),
                        "dialog": (250, 235),
                    }
                else:
                    spec = {
                        "normal": (curses.COLOR_WHITE, curses.COLOR_BLACK),
                        "header": (curses.COLOR_WHITE, curses.COLOR_BLACK),
                        "accent": (curses.COLOR_WHITE, curses.COLOR_BLACK),
                        "selected": (curses.COLOR_BLACK, curses.COLOR_WHITE),
                        "button": (curses.COLOR_BLACK, curses.COLOR_WHITE),
                        "success": (curses.COLOR_GREEN, curses.COLOR_BLACK),
                        "error": (curses.COLOR_RED, curses.COLOR_BLACK),
                        "warning": (curses.COLOR_YELLOW, curses.COLOR_BLACK),
                        "muted": (curses.COLOR_WHITE, curses.COLOR_BLACK),
                        "dialog": (curses.COLOR_WHITE, curses.COLOR_BLACK),
                    }
                for name, (fg, bg) in spec.items():
                    curses.init_pair(self.PAIRS[name], fg, bg)
            except curses.error:
                self.colors = False
        self.attr_normal = self._pair("normal", curses.A_NORMAL)
        self.attr_bold = curses.A_BOLD
        self.attr_reverse = curses.A_REVERSE
        self.attr_dim = curses.A_DIM
        self.attr_header = self._pair("header", curses.A_REVERSE | curses.A_BOLD)
        if self.colors and self.color_count < 256:
            self.attr_header |= curses.A_BOLD
        self.attr_accent = self._pair("accent", curses.A_BOLD)
        self.attr_selected = self._pair("selected", curses.A_REVERSE | curses.A_BOLD)
        self.attr_button = self._pair("button", curses.A_REVERSE | curses.A_BOLD)
        self.attr_success = self._pair("success", curses.A_BOLD)
        self.attr_error = self._pair("error", curses.A_BOLD)
        self.attr_warning = self._pair("warning", curses.A_BOLD)
        self.attr_muted = self._pair("muted", curses.A_DIM)
        if self.colors and self.color_count < 256:
            self.attr_muted |= curses.A_DIM
        self.attr_dialog = self._pair("dialog", curses.A_BOLD)
        if self.colors:
            try:
                self.stdscr.bkgd(" ", self.attr_normal)
            except curses.error:
                pass

    def _pair(self, name, fallback):
        if not self.colors:
            return fallback
        return curses.color_pair(self.PAIRS[name])

    def size(self):
        return self.stdscr.getmaxyx()

    def begin_frame(self):
        self.regions = []

    def refresh(self, cursor=None):
        if cursor is not None:
            x, y = cursor
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            try:
                self.stdscr.move(y, x)
            except curses.error:
                pass
        else:
            try:
                curses.curs_set(0)
            except curses.error:
                pass
        try:
            self.stdscr.refresh()
        except curses.error:
            pass

    def put(self, x, y, text, attr=0, maxw=None):
        rows, cols = self.size()
        if y < 0 or y >= rows or x < 0 or x >= cols:
            return
        if maxw is None:
            maxw = cols - x
        maxw = min(maxw, cols - x)
        if maxw <= 0:
            return
        if attr == 0:
            attr = self.attr_normal
        try:
            self.stdscr.addnstr(int(y), int(x), str(text), int(maxw), attr)
        except curses.error:
            pass

    def fill_line(self, x, y, width, text="", attr=0):
        rows, cols = self.size()
        if y < 0 or y >= rows or width <= 0:
            return
        width = min(width, cols - x)
        if width <= 0:
            return
        body = str(text)
        if len(body) > width:
            body = body[:width]
        padded = body + " " * max(0, width - len(body))
        self.put(x, y, padded, attr, maxw=width)

    def clear_rect(self, rect, attr=0):
        for row in range(rect.y, rect.bottom):
            self.fill_line(rect.x, row, rect.w, " " * rect.w, attr)

    def box(self, rect, title="", active=False, dialog=False):
        if rect.w < 2 or rect.h < 2:
            return
        border_attr = self.attr_dialog if dialog else (
            self.attr_accent if active else self.attr_muted
        )
        self.clear_rect(rect)
        top = "+" + "-" * (rect.w - 2) + "+"
        self.put(rect.x, rect.y, top, border_attr, rect.w)
        bottom = "+" + "-" * (rect.w - 2) + "+"
        self.put(rect.x, rect.bottom - 1, bottom, border_attr, rect.w)
        for row in range(rect.y + 1, rect.bottom - 1):
            self.put(rect.x, row, "|", border_attr)
            self.put(rect.right - 1, row, "|", border_attr)
        if title and rect.w > 6:
            label = f" {title} "
            label = label[: rect.w - 4]
            self.put(rect.x + 2, rect.y, label, border_attr | curses.A_BOLD)

    def register_click(self, rect, callback):
        self.regions.append((rect, callback))

    def button_width(self, label, key_hint=None):
        text = f" {label} "
        if key_hint:
            text += f"[{key_hint}] "
        return len(text) + 2

    def button(self, x, y, label, callback, key_hint=None, style="normal"):
        attr = self.attr_button
        if style == "accent":
            attr = self.attr_accent | curses.A_BOLD
        text = f" {label} "
        if key_hint:
            text += f"[{key_hint}] "
        display = f"[{text}]"
        self.put(x, y, display, attr, len(display))
        rect = Rect(x, y, len(display), 1)

        def _click(_event):
            callback()

        self.register_click(rect, _click)
        return x + len(display) + 1

    def button_row(self, x, y, width, buttons, gap=1):
        cursor_x = x
        cursor_y = y
        for item in buttons:
            if len(item) == 3:
                label, callback, key_hint = item
                style = "normal"
            else:
                label, callback, key_hint, style = item
            needed = self.button_width(label, key_hint)
            if cursor_x > x and cursor_x + needed > x + width:
                cursor_x = x
                cursor_y += 1
            cursor_x = self.button(
                cursor_x,
                cursor_y,
                label,
                callback,
                key_hint=key_hint,
                style=style,
            )
        return cursor_y + 1
