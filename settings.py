from functools import lru_cache

from pydantic import BaseSettings


class Settings(BaseSettings):
    slack_bot_token: str = "xoxb-yourtokenhere"
    slack_app_token: str = "yourapptoken"
    messages_channel: str = "GUWCUPJEA"
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    class Config:
        env_file = ".env"


@lru_cache
def get_settings():
    return Settings()
