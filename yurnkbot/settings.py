from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    slack_bot_token: str = "xoxb-yourbottoken"
    slack_app_token: str = "xapp-yourapptoken"
    db_uri: str = "sqlite3:///data/resources.db"
    expiry_poll_interval: float = 10
    init: bool = False


@lru_cache
def get_settings():
    return Settings()
