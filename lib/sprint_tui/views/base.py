class View:
    key = ""
    title = ""

    def __init__(self, app):
        self.app = app

    def on_enter(self):
        self.refresh()

    def refresh(self):
        pass

    def draw(self, ui, rect):
        pass

    def handle_key(self, key):
        return False
