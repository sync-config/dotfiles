import curses
import locale
import subprocess
import sys

from . import config
from .ui import ClickEvent, Rect, UI
from .views import build_views


class App:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.ui = UI(stdscr)
        try:
            curses.raw()
        except curses.error:
            pass
        try:
            curses.set_escdelay(25)
        except (AttributeError, ValueError):
            pass
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        stdscr.keypad(True)
        self.mouse_mask = (
            curses.BUTTON1_CLICKED
            | curses.BUTTON1_DOUBLE_CLICKED
            | curses.BUTTON1_PRESSED
            | curses.BUTTON1_RELEASED
        )
        try:
            curses.mousemask(self.mouse_mask)
            curses.mouseinterval(150)
        except curses.error:
            pass
        self.views = build_views(self)
        self.view_order = [key for key in self.views if key != "help"]
        self.current_key = "dashboard"
        self.status = ""
        self.status_error = False
        self.running = True
        self.cols = 0
        self.rows = 0
        self.layout()
        self.views[self.current_key].on_enter()

    def layout(self):
        rows, cols = self.ui.size()
        self.rows = rows
        self.cols = cols
        header_h = 1
        footer_h = 2
        sidebar_w = 22 if cols >= 76 else 18
        main_h = max(1, rows - header_h - footer_h)
        self.header_rect = Rect(0, 0, cols, 1)
        self.sidebar_rect = Rect(0, 1, sidebar_w, main_h)
        self.content_rect = Rect(sidebar_w, 1, max(1, cols - sidebar_w), main_h)
        self.footer_hint_rect = Rect(0, max(0, rows - 2), cols, 1)
        self.footer_status_rect = Rect(0, max(0, rows - 1), cols, 1)

    def current_view(self):
        return self.views[self.current_key]

    def set_status(self, message, error=False):
        self.status = str(message or "").replace("\n", " ")
        self.status_error = bool(error)

    def switch_view(self, key):
        if key == "quit":
            self.running = False
            return
        if key not in self.views:
            return
        self.current_key = key
        self.status = ""
        self.status_error = False
        self.views[key].on_enter()

    def cycle_view(self, delta):
        if not self.view_order:
            return
        try:
            idx = self.view_order.index(self.current_key)
        except ValueError:
            idx = 0
        idx = (idx + delta) % len(self.view_order)
        self.switch_view(self.view_order[idx])

    def read_key(self):
        try:
            return self.stdscr.get_wch()
        except curses.error:
            return None
        except KeyboardInterrupt:
            self.running = False
            return None

    def read_click(self):
        try:
            _, mx, my, _, bstate = curses.getmouse()
        except curses.error:
            return None
        if bstate & curses.BUTTON1_DOUBLE_CLICKED:
            return ClickEvent(mx, my, True, bstate)
        if bstate & curses.BUTTON1_CLICKED:
            return ClickEvent(mx, my, False, bstate)
        return None

    def dispatch_mouse(self, event):
        for rect, callback in reversed(self.ui.regions):
            if rect.contains(event.x, event.y):
                callback(event)
                return True
        return False

    def draw_header(self):
        rect = self.header_rect
        self.ui.fill_line(rect.x, rect.y, rect.w, "", self.ui.attr_header)
        title = " SPRINTOS | Sprint TUI"
        view_title = self.current_view().title
        target = config.get_target()
        right = f" {view_title} | Target: {target} pts "
        self.ui.put(0, 0, title, self.ui.attr_header, rect.w)
        x = max(len(title) + 1, rect.w - len(right) - 1)
        self.ui.put(x, 0, right, self.ui.attr_header, rect.w - x)

    def draw_sidebar(self):
        rect = self.sidebar_rect
        self.ui.box(rect, "Windows", active=True)
        inner = rect.inner(1)
        if inner.w <= 0 or inner.h <= 0:
            return
        entries = [(key, self.views[key].title) for key in self.view_order]
        active_key = self.current_key if self.current_key in self.view_order else "dashboard"
        if len(entries) > inner.h:
            current_idx = self.view_order.index(active_key)
            start = max(0, min(current_idx - inner.h // 2, len(entries) - inner.h))
            entries = entries[start : start + inner.h]
        for idx, (key, label) in enumerate(entries):
            y = inner.y + idx
            selected = key == active_key
            text = f" {label} "
            text = text[: inner.w].ljust(inner.w)
            attr = self.ui.attr_selected if selected else 0
            self.ui.put(inner.x, y, text, attr, inner.w)

            def _click(_event, view_key=key):
                self.switch_view(view_key)

            self.ui.register_click(Rect(inner.x, y, inner.w, 1), _click)

    def draw_footer(self):
        rows, cols = self.ui.size()
        if rows < 2:
            return
        hints = (
            " Click: select/activate | Double-click task: actions | "
            "Up/Down: move | Enter: action | F5: refresh | Tab: next window | "
            "q/Esc: quit"
        )
        self.ui.fill_line(0, rows - 2, cols, hints, self.ui.attr_header)
        status = self.status or "Ready."
        attr = self.ui.attr_error if self.status_error else self.ui.attr_muted
        self.ui.fill_line(0, rows - 1, cols, " " + status, attr)

    def draw(self):
        rows, cols = self.ui.size()
        if (rows, cols) != (self.rows, self.cols):
            self.layout()
        self.stdscr.erase()
        self.ui.begin_frame()
        self.ui.clear_rect(Rect(0, 0, cols, rows))
        self.draw_header()
        if rows < 12 or cols < 50:
            self.ui.put(
                max(0, (cols - 34) // 2),
                max(0, rows // 2),
                "Terminal too small. Enlarge window.",
                self.ui.attr_warning,
            )
        else:
            self.draw_sidebar()
            self.current_view().draw(self.ui, self.content_rect)
        self.draw_footer()
        self.ui.refresh()

    def run_external(self, cmd):
        try:
            curses.def_prog_mode()
            curses.endwin()
        except curses.error:
            pass
        try:
            code = subprocess.call(cmd)
        except FileNotFoundError:
            code = 127
        finally:
            try:
                curses.reset_prog_mode()
            except curses.error:
                pass
            try:
                curses.mousemask(self.mouse_mask)
                curses.mouseinterval(150)
            except curses.error:
                pass
            self.stdscr.keypad(True)
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            self.stdscr.clear()
            try:
                self.stdscr.refresh()
            except curses.error:
                pass
        return code

    def run(self):
        while self.running:
            self.draw()
            key = self.read_key()
            if key is None:
                continue
            if key == curses.KEY_RESIZE:
                self.layout()
                continue
            if key == curses.KEY_MOUSE:
                event = self.read_click()
                if event:
                    self.dispatch_mouse(event)
                continue
            if isinstance(key, str) and key in ("q", "Q", "\x03"):
                self.running = False
                continue
            if key == "\x1b":
                if self.current_key == "help":
                    self.switch_view("dashboard")
                else:
                    self.running = False
                continue
            if key == curses.KEY_F5:
                self.current_view().refresh()
                self.set_status("Refreshed.")
                continue
            if isinstance(key, str) and key == "?":
                if self.current_key != "help":
                    self.switch_view("help")
                continue
            if key == curses.KEY_F1:
                if self.current_key != "help":
                    self.switch_view("help")
                continue
            if key == "\t":
                if not self.current_view().handle_key(key):
                    self.cycle_view(1)
                continue
            self.current_view().handle_key(key)

    def shutdown(self):
        try:
            curses.mousemask(0)
        except curses.error:
            pass
        try:
            curses.curs_set(1)
        except curses.error:
            pass


def main():
    locale.setlocale(locale.LC_ALL, "")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Error: 'sprint tui' requires an interactive terminal.", file=sys.stderr)
        return 1
    try:
        curses.wrapper(_run_app)
    except KeyboardInterrupt:
        pass
    return 0


def _run_app(stdscr):
    app = App(stdscr)
    try:
        app.run()
    finally:
        app.shutdown()

