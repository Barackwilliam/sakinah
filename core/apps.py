from django.apps import AppConfig
class CoreConfig(AppConfig):
    name = "core"
    def ready(self):
        from . import live_signals  # noqa: F401  live updates when messages and calls are saved
        from . import team_alert
        team_alert.connect()        # info@ hears about every new ticket at once
