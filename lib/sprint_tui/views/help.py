import curses

from .base import View


HELP_LINES = [
    "SPRINTOS TUI - Help",
    "",
    "Navigation",
    "  - Click any item in the left Windows list to switch windows.",
    "  - Click a task row to select it; double-click a task to open its action menu.",
    "  - Click buttons at the bottom of a window to run actions.",
    "  - Up/Down or j/k moves inside lists; Home/End jump; PgUp/PgDn page.",
    "  - Enter activates the primary action; F5 refreshes; Tab switches window.",
    "  - q closes the TUI cleanly and restores the terminal.",
    "  - Esc closes dialogs, returns from Help to Dashboard, or quits elsewhere.",
    "  - ? or F1 opens this Help; use Esc or Back to Dashboard to return.",
    "",
    "Windows and capabilities",
    "  Dashboard    : Target/Committed/Velocity/Health cards, Backlog (all pending",
    "                 tasks with ID/Pri/Pts/Project/Due), active tasks with details,",
    "                 and a Weekly Velocity chart. Click a chart bar to set that",
    "                 week's velocity as target; Avg4/Peak/Target are shown too.",
    "                 Use 1/2 or click to choose the active list; double-click a task",
    "                 to open actions. Buttons cover Complete, Doc, Actions, Defer,",
    "                 Remove, Set Target, Refresh, Help, and Quit.",
    "  Planning     : Ready backlog (-sprint -routine pending). Select a task and click",
    "                 Add to Sprint, or double-click it. Set weekly capacity target.",
    "  Daily Scrum  : Scrum ceremonies today, habits/routines, top priorities.",
    "                 Run Daily Scrum completes the pending Sprint Daily task;",
    "                 Complete / Defer work on the selected task in the active pane.",
    "                 Click a pane or press 1/2/3 to make it active; Tab changes window.",
    "  Review       : Delivered velocity and completed sprint tasks since Saturday.",
    "                 Open documents/actions for completed tasks.",
    "  Retrospective: Click the Went Well / Needs Improvement / Action Plan windows",
    "                 (or press 1/2/3) to edit. Save Retro appends to the markdown log.",
    "  Refinement   : Pending tasks missing Story Points. Set Points, Set Depends,",
    "                 Add to Sprint, and task actions with clicks or keys.",
    "  Books        : Active reading books (+sprint_book). Add Book, Update Progress,",
    "                 and inspect pace/next pages.",
    "  Docs         : All pending tasks with document preview; Open / Create Doc",
    "                 creates the markdown template and launches $EDITOR.",
    "",
    "Keyboard shortcuts are shown on buttons like [Label [key]].",
    "Mouse and keyboard can be mixed freely.",
]


class HelpView(View):
    key = "help"
    title = "Help"

    def __init__(self, app):
        super().__init__(app)
        self.scroll = 0

    def refresh(self):
        self.scroll = 0

    def back_to_dashboard(self):
        self.app.switch_view("dashboard")

    def draw(self, ui, rect):
        ui.box(rect, "Help - SprintOS TUI", active=True)
        inner = rect.inner(1)
        if inner.w <= 0 or inner.h <= 0:
            return
        visible_h = max(1, inner.h - 1)
        max_scroll = max(0, len(HELP_LINES) - visible_h)
        self.scroll = max(0, min(self.scroll, max_scroll))
        for idx in range(visible_h):
            line_idx = self.scroll + idx
            if line_idx >= len(HELP_LINES):
                break
            line = HELP_LINES[line_idx]
            attr = ui.attr_accent if line.endswith("capabilities") or line.startswith("Navigation") else 0
            ui.put(inner.x, inner.y + idx, line[: inner.w], attr, inner.w)
        if max_scroll > 0:
            indicator = f" {self.scroll + 1}-{min(len(HELP_LINES), self.scroll + visible_h)}/{len(HELP_LINES)} "
            ui.put(rect.right - len(indicator) - 1, rect.y, indicator, ui.attr_muted, len(indicator))
        ui.button(
            inner.x,
            rect.bottom - 2,
            "Back to Dashboard",
            self.back_to_dashboard,
            key_hint="Esc",
            style="accent",
        )

    def handle_key(self, key):
        rows = max(1, self.app.content_rect.h - 4)
        if key in ("k",):
            self.scroll = max(0, self.scroll - 1)
            return True
        if key in ("j",):
            self.scroll += 1
            return True
        if key == curses.KEY_UP:
            self.scroll = max(0, self.scroll - 1)
            return True
        if key == curses.KEY_DOWN:
            self.scroll += 1
            return True
        if key == curses.KEY_PPAGE:
            self.scroll = max(0, self.scroll - rows)
            return True
        if key == curses.KEY_NPAGE:
            self.scroll += rows
            return True
        if key == curses.KEY_HOME:
            self.scroll = 0
            return True
        if key == curses.KEY_END:
            self.scroll = len(HELP_LINES)
            return True
        return False
