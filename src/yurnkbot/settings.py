from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    slack_bot_token: str = "xoxb-yourbottoken"
    slack_app_token: str = "xapp-yourapptoken"
    db_uri: str = "/app/data/resources.db"
    expiry_poll_interval: float = 10
    init: bool = False
    # Exit if Socket Mode stays disconnected this long, so Docker restarts us
    watchdog_timeout: float = 120
    watchdog_interval: float = 5


@lru_cache
def get_settings():
    return Settings()
