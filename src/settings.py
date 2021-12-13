from functools import lru_cache

from pydantic import BaseSettings


class Settings(BaseSettings):
    slack_bot_token: str = "xoxb-yourbottoken"
    slack_app_token: str = "xapp-yourapptoken"
    messages_channel: str = "GUWCUPJEA"
    db_name: str = "resources.db"
    expiry_poll_interval: float = 10
    init: bool = False

    class Config:
        env_file = ".env"


@lru_cache
def get_settings():
    return Settings()
