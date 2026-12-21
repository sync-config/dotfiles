import curses

from .formatting import wrap_lines
from .ui import Rect


class DialogBase:
    def __init__(self, app, title, width=60, height=10):
        self.app = app
        self.ui = app.ui
        self.title = title
        self.req_width = width
        self.req_height = height
        self.result = None
        self.done = False
        self._layout()

    def _layout(self):
        rows, cols = self.ui.size()
        self.w = max(20, min(self.req_width, cols - 2))
        self.h = max(5, min(self.req_height, rows - 2))
        self.x = max(0, (cols - self.w) // 2)
        self.y = max(0, (rows - self.h) // 2)
        self.rect = Rect(self.x, self.y, self.w, self.h)

    def draw(self):
        raise NotImplementedError

    def handle_key(self, key):
        raise NotImplementedError

    def cursor(self):
        return None

    def run(self):
        saved_regions = self.ui.regions
        try:
            while not self.done:
                rows, cols = self.ui.size()
                if (rows, cols) != (self.app.rows, self.app.cols):
                    self.app.layout()
                self._layout()
                self.ui.regions = []
                self.ui.box(self.rect, self.title, active=True, dialog=True)
                self.draw()
                self.ui.refresh(cursor=self.cursor())
                key = self.app.read_key()
                if key is None:
                    continue
                if key == "\x03":
                    key = "\x1b"
                if key == curses.KEY_RESIZE:
                    self.app.layout()
                    continue
                if key == curses.KEY_MOUSE:
                    event = self.app.read_click()
                    if event:
                        for rect, callback in reversed(self.ui.regions):
                            if rect.contains(event.x, event.y):
                                callback(event)
                                break
                    continue
                self.handle_key(key)
        finally:
            self.ui.regions = saved_regions
        return self.result

    def close_with(self, value):
        self.result = value
        self.done = True

    def add_button(self, x, y, label, value, key_hint=None):
        def _click(_event):
            self._activate_button(value)

        return self.ui.button(x, y, label, _click, key_hint=key_hint)

    def _activate_button(self, value):
        self.close_with(value)


def _line_key(editor, key):
    """Mutate editor object {text, cursor} for single-line editing.

    Returns one of: 'submit', 'cancel', 'tab', None.
    """
    if isinstance(key, str):
        if key in ("\n", "\r"):
            return "submit"
        if key == "\x1b":
            return "cancel"
        if key == "\t":
            return "tab"
        if key in ("\x7f", "\b"):
            if editor["cursor"] > 0:
                pos = editor["cursor"]
                editor["text"] = editor["text"][: pos - 1] + editor["text"][pos:]
                editor["cursor"] -= 1
            return None
        if len(key) == 1 and ord(key) >= 32:
            pos = editor["cursor"]
            editor["text"] = editor["text"][:pos] + key + editor["text"][pos:]
            editor["cursor"] += 1
            return None
        return None
    if key in (curses.KEY_BACKSPACE, curses.KEY_DC):
        pos = editor["cursor"]
        if key == curses.KEY_BACKSPACE:
            if pos > 0:
                editor["text"] = editor["text"][: pos - 1] + editor["text"][pos:]
                editor["cursor"] -= 1
        else:
            if pos < len(editor["text"]):
                editor["text"] = editor["text"][:pos] + editor["text"][pos + 1:]
        return None
    if key == curses.KEY_LEFT:
        editor["cursor"] = max(0, editor["cursor"] - 1)
        return None
    if key == curses.KEY_RIGHT:
        editor["cursor"] = min(len(editor["text"]), editor["cursor"] + 1)
        return None
    if key == curses.KEY_HOME:
        editor["cursor"] = 0
        return None
    if key == curses.KEY_END:
        editor["cursor"] = len(editor["text"])
        return None
    return None


def _draw_field(ui, rect, editor, active=True, extra_attr=0):
    ui.box(rect, dialog=False, active=active)
    inner = rect.inner(1)
    if inner.w <= 0 or inner.h <= 0:
        return (inner.x, inner.y)
    text = editor["text"]
    cursor = editor["cursor"]
    start = 0
    if cursor >= inner.w:
        start = cursor - inner.w + 1
    visible = text[start : start + inner.w]
    attr = ui.attr_button if active else 0
    if active:
        visible = visible.ljust(inner.w)
    ui.put(inner.x, inner.y, visible, attr, inner.w)
    cursor_x = inner.x + max(0, min(inner.w - 1, cursor - start))
    return (cursor_x, inner.y)


class InfoDialog(DialogBase):
    def __init__(self, app, title, message, width=64):
        self.message_lines = wrap_lines(message, max(20, min(width, app.ui.size()[1] - 2) - 4))
        height = len(self.message_lines) + 6
        super().__init__(app, title, width=width, height=height)

    def draw(self):
        inner = self.rect.inner(1)
        for idx, line in enumerate(self.message_lines[: inner.h - 2]):
            self.ui.put(inner.x, inner.y + idx, line, 0, inner.w)
        button_y = self.rect.bottom - 2
        self.add_button(inner.x, button_y, "OK", True, key_hint="Enter")

    def handle_key(self, key):
        if key in ("\n", "\r", "\x1b", "q"):
            self.close_with(True)


class InputDialog(DialogBase):
    def __init__(
        self,
        app,
        title,
        label,
        initial="",
        validator=None,
        hint="Enter: OK | Esc: Cancel",
        width=62,
    ):
        self.label = label
        self.validator = validator
        self.hint = hint
        self.error = ""
        self.editor = {"text": str(initial), "cursor": len(str(initial))}
        super().__init__(app, title, width=width, height=9)

    def draw(self):
        inner = self.rect.inner(1)
        self.ui.put(inner.x, inner.y, self.label, self.ui.attr_accent, inner.w)
        field_rect = Rect(inner.x, inner.y + 2, inner.w, 3)
        self._field_pos = _draw_field(self.ui, field_rect, self.editor, active=True)

        def _focus(_event):
            pass

        self.ui.register_click(field_rect, _focus)
        if self.error:
            self.ui.put(inner.x, inner.y + 5, self.error, self.ui.attr_error, inner.w)
        elif self.hint:
            self.ui.put(inner.x, inner.y + 5, self.hint, self.ui.attr_muted, inner.w)
        button_y = self.rect.bottom - 2
        self.add_button(inner.x, button_y, "OK", "__submit__", key_hint="Enter")
        self.add_button(inner.x + 14, button_y, "Cancel", None, key_hint="Esc")

    def _submit(self):
        text = self.editor["text"].strip()
        if self.validator:
            error = self.validator(text)
            if error:
                self.error = error
                return
        self.close_with(text)

    def _activate_button(self, value):
        if value == "__submit__":
            self._submit()
        else:
            self.close_with(None)

    def handle_key(self, key):
        if key == "\x13":
            self._submit()
            return
        action = _line_key(self.editor, key)
        if action == "submit":
            self._submit()
        elif action == "cancel":
            self.close_with(None)
        else:
            self.error = ""

    def cursor(self):
        return getattr(self, "_field_pos", None)


class FormDialog(DialogBase):
    def __init__(self, app, title, fields, submit_label="Save", hint="", width=64):
        self.fields = []
        for field in fields:
            self.fields.append(
                {
                    "key": field["key"],
                    "label": field["label"],
                    "validator": field.get("validator"),
                    "editor": {
                        "text": str(field.get("initial", "")),
                        "cursor": len(str(field.get("initial", ""))),
                    },
                }
            )
        self.active = 0
        self.submit_label = submit_label
        self.hint = hint
        self.error = ""
        height = len(self.fields) * 4 + 5
        super().__init__(app, title, width=width, height=height)

    def draw(self):
        inner = self.rect.inner(1)
        self._field_pos = None
        y = inner.y
        for idx, field in enumerate(self.fields):
            ui = self.ui
            ui.put(inner.x, y, field["label"], ui.attr_accent, inner.w)
            field_rect = Rect(inner.x, y + 1, inner.w, 3)
            active = idx == self.active
            pos = _draw_field(ui, field_rect, field["editor"], active=active)
            if active:
                self._field_pos = pos

            def _click(_event, field_index=idx):
                self.active = field_index
                self.error = ""

            ui.register_click(field_rect, _click)
            y += 4
        if self.error:
            self.ui.put(inner.x, y, self.error, self.ui.attr_error, inner.w)
        elif self.hint:
            self.ui.put(inner.x, y, self.hint, self.ui.attr_muted, inner.w)
        button_y = self.rect.bottom - 2
        self.add_button(inner.x, button_y, self.submit_label, "__submit__", key_hint="Ctrl+S")
        self.add_button(inner.x + 16, button_y, "Cancel", None, key_hint="Esc")

    def _submit(self):
        values = {}
        for field in self.fields:
            text = field["editor"]["text"].strip()
            if field["validator"]:
                error = field["validator"](text)
                if error:
                    self.error = f"{field['label']}: {error}"
                    return
            values[field["key"]] = text
        self.close_with(values)

    def _activate_button(self, value):
        if value == "__submit__":
            self._submit()
        else:
            self.close_with(None)

    def handle_key(self, key):
        if key == "\x13":
            self._submit()
            return
        field = self.fields[self.active]
        action = _line_key(field["editor"], key)
        if action == "submit":
            if self.active < len(self.fields) - 1:
                self.active += 1
            else:
                self._submit()
        elif action == "tab":
            self.active = (self.active + 1) % len(self.fields)
        elif action == "cancel":
            self.close_with(None)
        elif key == curses.KEY_UP:
            self.active = max(0, self.active - 1)
        elif key == curses.KEY_DOWN:
            self.active = min(len(self.fields) - 1, self.active + 1)
        else:
            self.error = ""

    def cursor(self):
        return getattr(self, "_field_pos", None)
