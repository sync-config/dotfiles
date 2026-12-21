from .books import BooksView
from .daily import DailyView
from .dashboard import DashboardView
from .docs import DocsView
from .help import HelpView
from .planning import PlanningView
from .refine import RefineView
from .retro import RetroView
from .review import ReviewView


def build_views(app):
    views = [
        DashboardView(app),
        PlanningView(app),
        DailyView(app),
        ReviewView(app),
        RetroView(app),
        RefineView(app),
        BooksView(app),
        DocsView(app),
        HelpView(app),
    ]
    return {view.key: view for view in views}
