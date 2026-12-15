from slack_bolt import App

from .settings import get_settings

_settings = get_settings()

app = App(token=_settings.slack_bot_token)
